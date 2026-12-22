"""The 40 patches again, with a request for tests of the INTENDED behaviour (needs the model).

Protocol: intended_prompt_protocol.md (written before the run). Resumable: logged replies are reused.
Usage: CHARAC_GATEWAY=<ollama url> SA_WORK=<scratch> python intended_prompt.py original|patched
Writes intended_<ref>.json and intended_<ref>_llm_log.jsonl next to this script.
"""
import json, os, signal, subprocess, sys, threading, time, urllib.request
from pathlib import Path
REF = sys.argv[1]; assert REF in ('original', 'patched')
HERE = Path(__file__).resolve().parent
ROOT = next(p for p in (HERE.parent / 'reanalysis/same_artifact', HERE.parents[1] / 'ICST2027/supplementary/reanalysis/same_artifact') if p.exists())
OUT, LOG = HERE / f'intended_{REF}.json', HERE / f'intended_{REF}_llm_log.jsonl'
src = (ROOT / 'revision_changes/revision_transitions.py').read_text(encoding='utf-8')
G = {'__file__': str(ROOT / 'revision_changes/revision_transitions.py'), '__name__': 'lib'}
sys.argv = sys.argv[:1]
exec(compile(src[:src.index("SUITE_REJ = [")], 'lib', 'exec'), G)
L = G['G']                                                   # namespace of charac.py
_rp = L['run_pytest']
L['run_pytest'] = lambda cwd, pp, args, tag, cov_file=None, timeout=900: _rp(cwd, pp, args, tag, cov_file=cov_file, timeout=min(timeout, 90))
ast, BAD = G['ast'], G['BAD']

SYSTEM = ('You write pytest unit tests for Python code. A unit test checks that code behaves as '
          'intended, so that a fault in the code makes a test fail.')
PROMPT = """Module `{dotted}` (file `{rel}`) contains the definitions below.

Write one pytest test file that checks that they behave as INTENDED, so that a fault in the
code would make a test fail. The code may contain faults. Requirements:
- import the code under test from `{dotted}`; never copy, redefine, or mock it;
- use only pytest and the standard library;
- cover typical inputs, edge cases, and error behaviour (exceptions and their types);
- assert concrete expected values that follow from the intended behaviour.
Return only the test file, in a single ```python block.

```python
{code}
```"""
FIX = """Running your test file against the module gave these failures:

{fails}

A failure can mean that the test is wrong or that the code is wrong. Correct the tests that are
wrong. Keep, unchanged, any test that is right and fails because the code is wrong.
Return the complete test file in a single ```python block."""

def watchdog():
    while True:
        t = [l.split() for l in subprocess.run(['ps', '-axo', 'pid=,ppid=,rss='], capture_output=True, text=True).stdout.splitlines()]
        kids, todo = set(), {str(os.getpid())}
        while todo:
            todo = {p for p, pp, _ in t if pp in todo} - kids; kids |= todo
        for p, _, rss in t:
            if p in kids and int(rss) > 2_000_000: print('KILLED', p, rss, flush=True); os.kill(int(p), signal.SIGKILL)
        time.sleep(1)
threading.Thread(target=watchdog, daemon=True).start()

def chat(messages):
    body = json.dumps({'model': L['MODEL'], 'messages': messages, 'stream': False, 'options': L['OPTIONS']}).encode()
    for i in range(4):
        try:
            req = urllib.request.Request(os.environ['CHARAC_GATEWAY'].rstrip('/') + '/api/chat', data=body, headers={'Content-Type': 'application/json'})
            with urllib.request.urlopen(req, timeout=600) as r: d = json.loads(r.read())
            return d['message']['content'], d.get('eval_count'), d.get('done_reason')
        except Exception as ex:  # noqa: BLE001
            print('retry', ex, ex.read()[:300] if hasattr(ex, 'read') else '', flush=True); time.sleep(20 * (i + 1))
    raise RuntimeError('model unavailable')

cases = []
for r in L['SA']['rows']:
    if r.get('artifact') == 'built' and r.get('module_imports') and r['o2'] == 'fail':
        cases.append(('A', r['k'], r['repo'], r['rel'], r['line'], r['dotted'], L['O2ROWS'][r['k']]['replaced_top'], L['recs'][r['k']]['refactored_code']))
for g, d, f in (('B', ROOT / 'independent', 'ungated_candidates.json'), ('C', ROOT / 'independent/gemma', 'candidates.json')):
    c = json.load(open(d / f, encoding='utf-8'))
    cases += [(g, s['k'], s['repo'], s['rel'], s['line'], s['dotted'], s['names'], c[s['k']]['refactored_code'])
              for s in json.load(open(d / 'selection.json'))['selected'] if s['o2'] == 'fail']
assert len(cases) == 40
logged = {}
if LOG.exists():
    for l in open(LOG, encoding='utf-8'):
        e = json.loads(l); logged[e['set'], e['k'], e['attempt']] = e['reply']
rows = json.load(open(OUT))['rows'] if OUT.exists() else []
have = {(r['set'], r['k']) for r in rows}
norm = lambda c: ast.dump(ast.parse(c))
for g, k, repo, rel, line, dotted, names, patch in cases:
    if (g, k) in have or f'{g}{k}' in os.environ.get('IP_LATER', '').split(','): continue  # IP_LATER=C53: leave a case for a later run
    t0 = time.time(); dst = G['clone'](repo); pp = [str(dst), str(dst / 'src')]; f = dst / rel; text = f.read_text(encoding='utf-8')
    ver = {'original': ast.unparse(ast.parse(text)), 'patched': G['build_candidate'](text, G['parse_patch'](patch)[0], line)}
    def on(v, code, tag):
        f.write_text(ver[v], encoding='utf-8')
        try: return G['run_tests'](code, pp, f'ip{REF[0]}{g}{k}{tag}_{v}')
        finally: subprocess.run(['git', '-C', str(dst), 'checkout', '--', rel], check=True, capture_output=True)
    msgs = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': PROMPT.format(dotted=dotted, rel=rel, code=G['original_source'](ver[REF], names, []))}]
    files, stop = [], 'budget'
    for a in (1, 2, 3):
        if (g, k, a) in logged: reply = logged[g, k, a]
        else:
            reply, n, why = chat(msgs)
            with open(LOG, 'a', encoding='utf-8') as fh: fh.write(json.dumps({'set': g, 'k': k, 'ref': REF, 'attempt': a, 'tokens': n, 'done': why, 'reply': reply}) + '\n')
        code = G['extract'](reply); files.append(code)
        try: ast.parse(code)
        except SyntaxError as ex: fails = f'SyntaxError: {ex}'
        else:
            if a > 1:
                try:
                    if norm(files[-2]) == norm(code): stop = 'unchanged'; break
                except SyntaxError: pass
            r = on(REF, code, f'a{a}'); bad = {t: r['msgs'].get(t, '') for t, o in r['outcomes'].items() if o in BAD}
            if r['outcomes'] and not bad: stop = 'no failure'; break
            fails = '\n'.join(f'- {t}: {m}' for t, m in list(bad.items())[:15]) or 'no test was collected (import error)'
        msgs += [{'role': 'assistant', 'content': reply}, {'role': 'user', 'content': FIX.format(fails=fails)}]
    row = {'set': g, 'k': k, 'repo': repo, 'names': names, 'ref': REF, 'attempts': len(files), 'stop': stop}
    for label, code in (('first', files[0]), ('last', files[-1])):
        res = {'source': G['test_sources'](code), 'file': code}
        try: ast.parse(code); res['parses'] = True
        except SyntaxError: res['parses'] = False
        if res['parses']:
            for v in ver:
                r = on(v, code, label); res[v] = {'outcomes': r['outcomes'], 'msgs': {t: (m or '')[:300] for t, m in r['msgs'].items()}, 'status': r.get('status')}
        row[label] = res
    rows.append(row); json.dump({'rows': rows}, open(OUT, 'w'), indent=1)
    c = lambda l, v: (lambda o: f"{sum(x == 'passed' for x in o.values())}/{len(o)}")(row[l].get(v, {}).get('outcomes', {}))
    print(len(rows), g, k, repo, f'att {len(files)} {stop} | first o/p', c('first', 'original'), c('first', 'patched'), '| last o/p', c('last', 'original'), c('last', 'patched'), f'{time.time() - t0:.0f}s', flush=True)
print('DONE', len(rows))
