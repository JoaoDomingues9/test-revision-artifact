"""Two offline replays of logged replies, on both versions of the code (no model call).

1. rounds: the SECOND test file of every run-1 case with three attempts, for the 40 faulty patches.
   With the stored first and last files, this gives the state of every case after each round.
2. accepted: first and last test files for the 14 patches that the project's suite accepts, to see
   how often the first patch-based file raises a false alarm.
Usage: SA_WORK=<scratch> python trace_rounds.py [part parts]   -> trace_rounds[.part].json
       python trace_rounds.py merge                            (joins the parts)
"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
if sys.argv[1:] == ['merge']:
    P = sorted(HERE.glob('trace_rounds.[0-9].json'))
    rows = sorted((r for p in P for r in json.load(open(p))['rows']), key=lambda r: (r['part'], r['set'], r['k'], r['ref']))
    json.dump({'rows': rows}, open(HERE / 'trace_rounds.json', 'w'), indent=1); [p.unlink() for p in P]
    print('merged', len(P), 'parts,', len(rows), 'rows'); sys.exit()
part, parts = map(int, sys.argv[1:3]) if len(sys.argv) > 2 else (0, 1)
sys.argv = sys.argv[:1]
s = (HERE / 'trace_unselected.py').read_text(encoding='utf-8')
exec(compile(s[:s.index('done = json.load(open(OUT))')], str(HERE / 'trace_unselected.py'), 'exec'))
OUT = HERE / (f'trace_rounds.{part}.json' if parts > 1 else 'trace_rounds.json')
L = G['G']; ast = G['ast']
def load(d):
    out = {}
    for ref in ('original', 'patched'):
        for f in d.glob(f'control_{ref}_llm_log*.jsonl'):
            for line in open(f, encoding='utf-8'):
                e = json.loads(line); out.setdefault((ref, e['k']), {})[e['attempt']] = e['reply']
    return out
jobs = []
la = load(ROOT)
for r in L['SA']['rows']:
    if r.get('artifact') == 'built' and r.get('module_imports') and r['o2'] == 'fail':
        for ref in ('original', 'patched'):
            jobs.append(('rounds', 'A', r['k'], ref, r['repo'], r['rel'], r['line'], L['recs'][r['k']]['refactored_code'], la[ref, r['k']]))
for g, d, cf in (('B', ROOT / 'independent', 'ungated_candidates.json'), ('C', ROOT / 'independent/gemma', 'candidates.json')):
    c = json.load(open(d / cf, encoding='utf-8')); lg = load(d)
    for x in json.load(open(d / 'selection.json'))['selected']:
        for ref in ('original', 'patched'):
            jobs.append(('rounds' if x['o2'] == 'fail' else 'accepted', g, x['k'], ref, x['repo'], x['rel'], x['line'], c[x['k']]['refactored_code'], lg[ref, x['k']]))
repos = sorted({j[4] for j in jobs}); rows = []
for what, g, k, ref, repo, rel, line, patch, rep in jobs:
    if repos.index(repo) % parts != part: continue           # a project stays in one process
    att = sorted(rep)
    want = [('second', att[1])] if what == 'rounds' and len(att) == 3 else [] if what == 'rounds' else [('first', att[0]), ('last', att[-1])]
    row = {'part': what, 'set': g, 'k': k, 'ref': ref, 'repo': repo, 'attempts': len(att)}
    if want:
        dst = G['clone'](repo); pp = [str(dst), str(dst / 'src')]; f = dst / rel; text = f.read_text(encoding='utf-8')
        ver = {'original': ast.unparse(ast.parse(text)), 'patched': G['build_candidate'](text, G['parse_patch'](patch)[0], line)}
    for label, a in want:
        code = G['extract'](rep[a]); res = {'file': code}
        try: ast.parse(code); res['parses'] = True
        except SyntaxError: res['parses'] = False
        if res['parses']:
            for v in ver:
                f.write_text(ver[v], encoding='utf-8')
                try: r = G['run_tests'](code, pp, f'tr{g}{ref[0]}{k}{label[0]}_{v}')
                finally: subprocess.run(['git', '-C', str(dst), 'checkout', '--', rel], check=True, capture_output=True)
                res[v] = {'outcomes': r['outcomes'], 'status': r.get('status')}
        row[label] = res
    rows.append(row); json.dump({'rows': rows, 'killed': KILLED}, open(OUT, 'w'), indent=1)
    print(what, g, k, ref, repo, len(att), flush=True)
print('DONE', len(rows), 'killed', KILLED)
