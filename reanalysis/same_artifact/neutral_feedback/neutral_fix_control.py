"""Prompt sensitivity of the controlled comparison: feedback WITHOUT the correctness statement.

Same procedure as provenance_control.py / crossed_control.py with READ = FB (the reference
version), study's model, run 1 (seed 7), the 10 rebuilt modules that import and that the suite
rejects. Attempt 1 is reused from run 1 (same system message, prompt, and seed). The only change
is the feedback message for attempts 2-3: charac.py's FIX says the tests ran "against the
unmodified module" and that "The code is correct by definition: characterisation tests must
match what it does now"; here the message only reports the failures and asks for a revised file.
The system message (what a characterisation test is) and the filtering are unchanged.

Usage: CHARAC_GATEWAY=<ollama url> SA_WORK=<dir> python neutral_fix_control.py original|patched
Writes neutral_<ref>_results.json and neutral_<ref>_llm_log.jsonl next to this script.
"""
import os, sys
from pathlib import Path

READ = FB = sys.argv[1]
assert READ in ('original', 'patched'), 'argument: original or patched'
OUT_HERE = Path(__file__).resolve().parent
SA_DIR = OUT_HERE.parent
__file__ = str(SA_DIR / 'crossed_control.py')      # the library resolves its paths from __file__
src_text = (SA_DIR / 'charac.py').read_text(encoding='utf-8')
lib = src_text[:src_text.index('rows = []\nclones = {}')]
argv = sys.argv; sys.argv = [argv[0]]
exec(compile(lib, 'charac_lib', 'exec'))   # chat, extract, run_tests, original_source, SYSTEM/PROMPT/FIX, ...
sys.argv = argv
HERE = SA_DIR
FIX = """Running your test file against the module gave these failures:

{fails}

Return the complete revised test file in a single ```python block."""
STUDY_MODEL = MODEL
MODEL = STUDY_MODEL
THINK = None
REUSE = True
ALL_IMPORTABLE = False
OUTDIR = OUT_HERE
TAG = f'neutral_{READ}'
LOG = OUTDIR / f'{TAG}_llm_log.jsonl'
OTHER = 'patched' if FB == 'original' else 'original'


def chat(messages):                        # charac.chat, plus the optional reasoning switch
    body = {'model': MODEL, 'messages': messages, 'stream': False, 'options': OPTIONS}
    if THINK is not None:
        body['think'] = THINK == '1'
    req = urllib.request.Request(GATEWAY.rstrip('/') + '/api/chat', data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json'})
    err = None
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=1800) as r:
                d = json.loads(r.read())
                return d['message']['content'], {'eval_count': d.get('eval_count'),
                                                 'done_reason': d.get('done_reason')}
        except Exception as ex:  # noqa: BLE001
            err = ex
            time.sleep(20 * (i + 1))
    raise RuntimeError(f'LLM unavailable: {err}')


first = {}
if REUSE:
    for f in sorted(HERE.glob(f'control_{READ}_llm_log*.jsonl')):
        for line in open(f, encoding='utf-8'):
            e = json.loads(line)
            if e['attempt'] == 1:
                first[e['k']] = e['reply']


def clone(repo):
    dst = WORK / f'clone_{repo}'
    if not dst.exists():
        local = PROJ / ('.full_mas_work' if manifest[repo]['group'] == 'pilot' else '.dataset_work') / repo
        subprocess.run(['git', 'clone', '--quiet', '--no-hardlinks', str(local) if local.exists()
                        else manifest[repo]['url'], str(dst)], check=True)
        subprocess.run(['git', '-C', str(dst), 'checkout', '--quiet', manifest[repo]['pinned_sha']], check=True)
    subprocess.run(['git', '-C', str(dst), 'checkout', '--', '.'], check=True, capture_output=True)
    return dst


def summary(o):
    return {'collected': len(o), 'passed': sum(v == 'passed' for v in o.values()),
            'failed': sum(v in BAD for v in o.values())}


def gate(o):
    """'fail', 'pass', or 'none' (no usable test), as in control_tables.py."""
    if not o:
        return 'none'
    if any(v in BAD for v in o.values()):
        return 'fail'
    return 'pass' if any(v == 'passed' for v in o.values()) else 'none'


def separating(oo, op):
    return {'orig_side': sorted(t for t, v in oo.items() if v == 'passed' and (op.get(t) in BAD or t not in op)),
            'patch_side': sorted(t for t, v in op.items() if v == 'passed' and (oo.get(t) in BAD or t not in oo))}


rows = []
for sa in SA['rows']:
    if sa.get('artifact') != 'built' or not sa['module_imports']:
        continue
    if not ALL_IMPORTABLE and sa['o2'] != 'fail':
        continue
    k, repo, rel, dotted = sa['k'], sa['repo'], sa['rel'], sa['dotted']
    names = O2ROWS[k]['replaced_top']
    dst = clone(repo)
    pp = [str(dst), str(dst / 'src')]
    mfile = dst / rel
    src = mfile.read_text(encoding='utf-8')
    base_rt = ast.unparse(ast.parse(src))
    cand = build_candidate(src, parse_patch(recs[k]['refactored_code'])[0], sa['line'])
    changed = changed_line_set(base_rt, cand)
    assert sorted(changed) == sa['changed_set'], 'artifact differs from the same-artifact replay'
    versions = {'original': base_rt, 'patched': cand}

    def on(version, fn):
        mfile.write_text(versions[version], encoding='utf-8')
        try:
            return fn()
        finally:
            subprocess.run(['git', '-C', str(dst), 'checkout', '--', rel], check=True, capture_output=True)

    def both(code, tag):
        return {v: on(v, lambda v=v: run_tests(code, pp, f'{tag}_{v}'))['outcomes'] for v in ('original', 'patched')}

    code = original_source(versions[READ], names, [])
    row = {'k': k, 'repo': repo, 'read': READ, 'fb': FB, 'model': MODEL, 'targets': names,
           'suite': sa['o2'], 'code_sha': hashlib.sha256(code.encode()).hexdigest()[:12]}
    messages = [{'role': 'system', 'content': SYSTEM},
                {'role': 'user', 'content': PROMPT.format(dotted=dotted, rel=rel, code=code)}]
    files = []
    for a in range(1, ATTEMPTS + 1):
        row['attempts'] = a
        meta = {}
        if a == 1 and REUSE:
            reply = first[k]
        else:
            try:
                reply, meta = chat(messages)
            except RuntimeError as ex:
                row['llm_error'] = str(ex)[:200]
                break
        with open(LOG, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps({'k': k, 'read': READ, 'fb': FB, 'model': MODEL, 'attempt': a,
                                 'reused': a == 1 and REUSE, 'reply': reply, **meta}) + '\n')
        test_code = extract(reply)
        files.append(test_code)
        try:
            ast.parse(test_code)
        except SyntaxError as ex:
            row[f'a{a}'] = 'syntax error'
            messages += [{'role': 'assistant', 'content': reply},
                         {'role': 'user', 'content': FIX.format(fails=f'SyntaxError: {ex}')}]
            continue
        r = on(FB, lambda: run_tests(test_code, pp, f'x{READ[0]}{FB[0]}{k}_a{a}'))
        bad = {t: r['msgs'].get(t, '') for t, o in r['outcomes'].items() if o in BAD}
        row[f'a{a}'] = summary(r['outcomes'])
        if r['outcomes'] and not bad:
            break
        fails = '\n'.join(f'- {t}: {m}' for t, m in list(bad.items())[:15]) or 'no test was collected (import error)'
        messages += [{'role': 'assistant', 'content': reply}, {'role': 'user', 'content': FIX.format(fails=fails)}]
    if row.get('llm_error') or not files:
        rows.append(row); print(row, flush=True)
        continue

    for label, code_ in (('first', files[0]), ('last', files[-1])):
        try:
            ast.parse(code_)
        except SyntaxError:
            row[label] = {'parses': False, 'gate_patched': 'none', 'gate_original': 'none'}
            continue
        res = both(code_, f'x{READ[0]}{FB[0]}{k}_{label}')
        row[label] = {'parses': True, 'outcomes': res,
                      'summary': {v: summary(res[v]) for v in res},
                      'gate_patched': gate(res['patched']), 'gate_original': gate(res['original']),
                      'separating': separating(res['original'], res['patched'])}
    last = row['last']
    if last['parses']:
        kept = sorted(t for t, v in last['outcomes'][FB].items() if v == 'passed')
        oth = last['outcomes'][OTHER]
        kept_fail_other = [t for t in kept if oth.get(t) in BAD or t not in oth]
        row.update(kept=len(kept), kept_ids=kept, kept_failing_on_other=len(kept_fail_other),
                   verdict_kept_other=('none' if not kept else 'fail' if kept_fail_other else
                                       'pass' if any(oth.get(t) == 'passed' for t in kept) else 'none'))
    else:
        row.update(kept=0, verdict_kept_other='none')
    rows.append(row)
    print({kk: v for kk, v in row.items() if kk not in ('first', 'last', 'kept_ids')},
          '| first', row['first']['gate_patched'], '| last', last['gate_patched'],
          '| sep', {s: len(v) for s, v in last.get('separating', {}).items()}, flush=True)

OUT = OUTDIR / f'{TAG}_results.json'
json.dump({'condition': 'neutral feedback (no correctness statement)', 'model': MODEL, 'think': THINK, 'options': OPTIONS, 'attempts': ATTEMPTS, 'read': READ, 'fb': FB,
           'reuse_first': REUSE, 'system': SYSTEM, 'prompt': PROMPT, 'fix': FIX, 'rows': rows},
          open(OUT, 'w'), indent=1)
print('->', OUT)
