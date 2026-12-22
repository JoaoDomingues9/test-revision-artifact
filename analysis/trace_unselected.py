"""First and last test files of the 30 unselected faulty patches, run on both versions (offline).

No model call: every file is rebuilt from the logged replies of the ICST replications (run 1).
Sequential; 90 s per pytest run; a watchdog kills any child of this process above 2 GB.
The first file precedes any feedback, so this separates generation from revision, as
revision_transitions.py did for the ten accepted patches. Output: trace_unselected.json

Usage: SA_WORK=<scratch dir> python trace_unselected.py
"""
import json, os, signal, subprocess, sys, threading, time
from pathlib import Path
H = Path(__file__).resolve().parent
ROOT = next(p for p in (H.parent / 'reanalysis/same_artifact', H.parents[1] / 'ICST2027/supplementary/reanalysis/same_artifact') if p.exists())
OUT = Path(__file__).with_name('trace_unselected.json')
os.environ.setdefault('CHARAC_GATEWAY', 'http://unused')
src = (ROOT / 'revision_changes/revision_transitions.py').read_text(encoding='utf-8')
src = src[:src.index("SUITE_REJ = [")]                       # library part only
G = {'__file__': str(ROOT / 'revision_changes/revision_transitions.py'), '__name__': 'lib'}
exec(compile(src, 'revision_transitions_lib', 'exec'), G)
_rp = G['run_pytest']
def capped(cwd, pp, args, tag, cov_file=None, timeout=900):
    return _rp(cwd, pp, args, tag, cov_file=cov_file, timeout=min(timeout, 90))
G['G']['run_pytest'] = capped                                # run_tests looks it up in this namespace
KILLED = []
def watchdog():
    while True:
        t = [l.split() for l in subprocess.run(['ps', '-axo', 'pid=,ppid=,rss='], capture_output=True, text=True).stdout.splitlines()]
        kids, todo = set(), {str(os.getpid())}
        while todo:
            todo = {p for p, pp, _ in t if pp in todo} - kids; kids |= todo
        for p, _, rss in t:
            if p in kids and int(rss) > 2_000_000:
                KILLED.append((p, rss)); os.kill(int(p), signal.SIGKILL)
        time.sleep(1)
threading.Thread(target=watchdog, daemon=True).start()

done = json.load(open(OUT))['rows'] if OUT.exists() else []
have = {(r['set'], r['ref'], r['k']) for r in done}
for name, d, cf in (('study', ROOT / 'independent', 'ungated_candidates.json'), ('gemma', ROOT / 'independent/gemma', 'candidates.json')):
    cands = json.load(open(d / cf, encoding='utf-8'))
    sel = [s for s in json.load(open(d / 'selection.json'))['selected'] if s['o2'] == 'fail']
    for ref in ('patched', 'original'):
        logged = {r['k']: r for r in json.load(open(d / f'control_{ref}_results.json'))['rows']}
        replies = {}
        for line in open(d / f'control_{ref}_llm_log.jsonl', encoding='utf-8'):
            e = json.loads(line); replies.setdefault(e['k'], {})[e['attempt']] = e['reply']
        for s in sel:
            k = s['k']
            if (name, ref, k) in have: continue
            dst = G['clone'](s['repo']); pp = [str(dst), str(dst / 'src')]; f = dst / s['rel']
            text = f.read_text(encoding='utf-8')
            ver = {'original': G['ast'].unparse(G['ast'].parse(text)),
                   'patched': G['build_candidate'](text, G['parse_patch'](cands[k]['refactored_code'])[0], s['line'])}
            att = sorted(replies[k]); row = {'set': name, 'ref': ref, 'k': k, 'repo': s['repo'], 'names': s['names'], 'attempts': len(att)}
            for label, a in (('first', att[0]), ('last', att[-1])):
                code = G['extract'](replies[k][a]); res = {'source': G['test_sources'](code), 'file': code}
                try: G['ast'].parse(code); res['parses'] = True
                except SyntaxError: res['parses'] = False
                if res['parses']:
                    for v in ver:
                        f.write_text(ver[v], encoding='utf-8')
                        try: r = G['run_tests'](code, pp, f'tu{name}{ref[0]}{k}{label[0]}_{v}')
                        finally: subprocess.run(['git', '-C', str(dst), 'checkout', '--', s['rel']], check=True, capture_output=True)
                        res[v] = {'outcomes': r['outcomes'], 'msgs': {t: (m or '')[:300] for t, m in r['msgs'].items()}, 'status': r.get('status')}
                row[label] = res
            row['logged_verdict_patched'] = logged[k].get('verdict_unfiltered_patched')
            done.append(row); json.dump({'rows': done, 'killed': KILLED}, open(OUT, 'w'), indent=1)
            c = lambda l, v: (lambda o: f"{sum(x == 'passed' for x in o.values())}/{len(o)}")(row[l].get(v, {}).get('outcomes', {}))
            print(name, ref, k, s['repo'], 'first o/p', c('first', 'original'), c('first', 'patched'), '| last o/p', c('last', 'original'), c('last', 'patched'), '| logged', row['logged_verdict_patched'], flush=True)
print('done', len(done), 'killed', KILLED)
