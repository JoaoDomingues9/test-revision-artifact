"""Reach recomputed with the coverage fix (covfix.py) where the published replays are affected.

Affected repositories (their coverage configuration sets source/source_pkgs): toolz, jsonschema,
mistune, sqlparse. Among the 23 rebuilt acceptances, k=29 (toolz) and k=63, 64, 66 (sqlparse);
among the held-out samples, every suite acceptance in those repositories (k=184, 199 of the study's
generator; k=68 of gemma4:latest); suite rejections are rejected whatever the reach. For each, on the module rebuilt with the
candidate: lines run at import, and the changed lines beyond import that the complete suite,
the stored generated test (O0), and the kept characterisation tests execute; plus the verdicts.

Usage: SA_WORK=<dir> python reach_fix.py   -> reach_fix_results.json
"""
import os, sys
from pathlib import Path

OUT_HERE = Path(__file__).resolve().parent
SA_DIR = OUT_HERE.parent
os.environ.setdefault('CHARAC_GATEWAY', 'unused')
src_text = (SA_DIR / 'charac.py').read_text(encoding='utf-8')
lib = src_text[:src_text.index('rows = []\nclones = {}')]
G = {'__file__': str(SA_DIR / 'charac.py'), '__name__': 'charac_lib'}
argv = sys.argv; sys.argv = [argv[0]]
exec(compile(lib, str(SA_DIR / 'charac.py'), 'exec'), G)
sys.argv = argv
sys.path.insert(0, str(OUT_HERE))
import covfix
covfix.apply(G)
globals().update({k: v for k, v in G.items() if not k.startswith('__')})
TIMEOUT = 120


def clone(repo):
    dst = WORK / f'clone_{repo}'
    if not dst.exists():
        local = PROJ / ('.full_mas_work' if manifest[repo]['group'] == 'pilot' else '.dataset_work') / repo
        subprocess.run(['git', 'clone', '--quiet', '--no-hardlinks', str(local) if local.exists()
                        else manifest[repo]['url'], str(dst)], check=True, capture_output=True)
        subprocess.run(['git', '-C', str(dst), 'checkout', '--quiet', manifest[repo]['pinned_sha']], check=True,
                       capture_output=True)
    subprocess.run(['git', '-C', str(dst), 'checkout', '--', '.'], check=True, capture_output=True)
    return dst


SAROWS = {r['k']: r for r in SA['rows']}
CH = {c['k']: c for c in json.load(open(SA_DIR / 'charac_counts.json'))}
jobs = []
for k in (29, 63, 64, 66):
    sa = SAROWS[k]
    c = CH.get(k) or {}
    test = ((SA_DIR / 'charac_tests' / f"k{k}_{sa['repo']}_a{c['attempts']}.py").read_text(encoding='utf-8')
            if c.get('kept') else None)
    jobs.append(('accepted 23', k, sa['repo'], sa['rel'], sa['line'], sa['dotted'], recs[k]['refactored_code'],
                 recs[k].get('test_code'), test, c.get('dropped_ids', [])))
AFFECTED = {'toolz', 'jsonschema', 'mistune', 'sqlparse'}
for name, IND in (('study_generator', SA_DIR / 'independent'), ('gemma4_latest', SA_DIR / 'independent' / 'gemma')):
    cands = json.load(open(next(f for f in (IND / 'candidates.json', IND / 'ungated_candidates.json') if f.exists()),
                           encoding='utf-8'))
    sel = {s['k']: s for s in json.load(open(IND / 'selection.json'))['selected']}
    O = {x['k']: x for x in json.load(open(IND / 'control_original_results.json'))['rows']}
    log = [json.loads(l) for l in open(IND / 'control_original_llm_log.jsonl', encoding='utf-8')]
    for k, s in sorted(sel.items()):
        if s['repo'] not in AFFECTED or s['o2'] != 'pass':      # suite rejections are rejected whatever the reach
            continue
        o = O[k]
        reply = [e for e in log if e['k'] == k and e['attempt'] == o['attempts']][-1]['reply']
        jobs.append((name, k, s['repo'], s['rel'], s['line'], s['dotted'], cands[k]['refactored_code'],
                     cands[k].get('test_code'), extract(reply) if o.get('kept') else None, o['dropped_ids']))

rows = []
for tag, k, repo, rel, line, dotted, code, gen, test, dropped in jobs:
    dst = clone(repo)
    pp = [str(dst), str(dst / 'src')]
    mfile = dst / rel
    src = mfile.read_text(encoding='utf-8')
    base = ast.unparse(ast.parse(src))
    cand = build_candidate(src, parse_patch(code)[0], line)
    changed = changed_line_set(base, cand)
    deselect = [n for n in (junit_id_to_nodeid(t) for t in dropped) if n]

    def on(text, fn):
        mfile.write_text(text, encoding='utf-8')
        try:
            return fn()
        finally:
            subprocess.run(['git', '-C', str(dst), 'checkout', '--', rel], check=True, capture_output=True)
    base_suite = on(base, lambda: run_pytest(dst, pp, FLAKY.get(repo, []), f'rf{tag[:2]}{k}_base', timeout=TIMEOUT))

    def judge():
        imp = import_only_lines(dotted, pp, str(mfile), f'rf{tag[:2]}{k}_imp')
        body = changed - imp
        s = run_pytest(dst, pp, FLAKY.get(repo, []), f'rf{tag[:2]}{k}_suite', cov_file=str(mfile), timeout=TIMEOUT)
        nb, lost = diff(base_suite, s)
        res = {'body_lines': sorted(body), 'suite': 'fail' if (nb or lost) else 'pass',
               'suite_reached': sorted(body & s['executed'])}
        if gen and gen.strip():
            v, r = gen_test(dotted, gen, pp, f'rf{tag[:2]}{k}_gen', str(mfile))
            res.update(o0=v, o0_reached=sorted(body & r['executed']))
        if test:
            t = run_tests(test, pp, f'rf{tag[:2]}{k}_char', deselect=deselect, cov_file=str(mfile))
            o = t['outcomes']
            res.update(char=('fail' if any(x in BAD for x in o.values()) else 'pass' if o else 'none'),
                       char_reached=sorted(body & t['executed']))
        return res
    row = {'set': tag, 'k': k, 'repo': repo, **on(cand, judge)}
    rows.append(row)
    print(row, flush=True)
json.dump(rows, open(OUT_HERE / 'reach_fix_results.json', 'w'), indent=1)
print('-> reach_fix_results.json')
