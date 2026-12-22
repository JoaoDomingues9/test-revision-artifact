"""Same-artifact replay of candidates that no acceptance process selected (offline, no model).

The candidates come from the Ungated (matched) run (ungated_candidates.json, written by
extract_candidates.py): one generation attempt per target, no QA, no feedback. Each one is
rebuilt into its module with exactly the reconstruction of ../same_artifact.py, and judged on
that one artifact by the complete suite (differential verdict against the pristine module,
coverage of changed lines beyond import) and by its own generated test, run on the rebuilt and
on the original module. No mutants. A suite run that exceeds IND_TIMEOUT seconds (default 120;
pristine suites take seconds) counts as a failure, as a timeout does in ../same_artifact.py.

Usage: SA_WORK=<dir> python independent_replay.py [repo,...]   -> independent_results[_<repos>].json
"""
import json, os, sys
from pathlib import Path

ONLY_REPOS = set(sys.argv[1].split(',')) if len(sys.argv) > 1 else set()
TIMEOUT = int(os.environ.get('IND_TIMEOUT', 120))
HERE = Path(__file__).resolve().parent
SA_DIR = HERE.parent
src_text = (SA_DIR / 'same_artifact.py').read_text(encoding='utf-8')
lib = src_text[:src_text.index('clones, pristine_suite = {}, {}')]
argv = sys.argv; sys.argv = [argv[0]]
exec(compile(lib.replace('HERE = Path(__file__).resolve().parent', f'HERE = Path({str(SA_DIR)!r})'),
             'same_artifact_lib', 'exec'))     # parse_patch, build_candidate, run_pytest, gen_test, diff, ...
sys.argv = argv
HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get('IND_DATA', HERE))   # another candidate source: its own directory
cands = json.load(open(next(f for f in (DATA / 'candidates.json', DATA / 'ungated_candidates.json') if f.exists()), encoding='utf-8'))
clones, pristine_suite, results = {}, {}, []
for i, r in enumerate(cands):
    repo = r['repo']
    if ONLY_REPOS and repo not in ONLY_REPOS:
        continue
    row = {'i': i, 'repo': repo, 'agg': r['aggregate_id'], 'has_test': bool((r.get('test_code') or '').strip())}
    agg = r['aggregate_id']
    if '_' not in agg:                         # an aggregate of several findings in one function: use its findings
        locs = [parse_agg(c) for c in r['constituent_smell_ids']]
        agg = next(c for c, l in zip(r['constituent_smell_ids'], locs) if l[2] == min(x[2] for x in locs))
    tool, rel, line = parse_agg(agg)
    m = re.search(r'\.(probe|full_mas|dataset)_work/[^/]+/(.*)$', rel)   # absolute paths of the run machine
    rel = m.group(2) if m else rel
    row.update(rel=rel, line=line)
    if repo not in clones:
        src_base = PROJ / ('.full_mas_work' if manifest[repo]['group'] == 'pilot' else '.dataset_work') / repo
        dst = WORK / f'clone_{repo}'
        if not dst.exists():
            subprocess.run(['git', 'clone', '--quiet', '--no-hardlinks', str(src_base) if src_base.exists()
                            else manifest[repo]['url'], str(dst)], check=True, capture_output=True)
            subprocess.run(['git', '-C', str(dst), 'checkout', '--quiet', manifest[repo]['pinned_sha']], check=True,
                           capture_output=True)
        subprocess.run(['git', '-C', str(dst), 'checkout', '--', '.'], check=True, capture_output=True)
        head = subprocess.run(['git', '-C', str(dst), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
        assert head == manifest[repo]['pinned_sha'], (repo, head)
        clones[repo] = dst
        pp = [str(dst), str(dst / 'src')]
        pristine_suite[repo] = run_pytest(dst, pp, FLAKY.get(repo, []), f'{repo}_pristine', timeout=TIMEOUT * 5)
        print(f"[{repo}] pristine {pristine_suite[repo].get('summary')} ({pristine_suite[repo].get('secs')}s)", flush=True)
    dst = clones[repo]
    pp = [str(dst), str(dst / 'src')]
    mfile = dst / rel
    if not mfile.exists():
        row.update(artifact='unavailable', reason='target file not found'); results.append(row); continue
    src = mfile.read_text(encoding='utf-8')
    ptree, how = parse_patch(r['refactored_code'] or '')
    if ptree is None:
        row.update(artifact='unavailable', reason='patch cannot be parsed'); results.append(row); continue
    cand = build_candidate(src, ptree, line)
    if cand is None:
        row.update(artifact='unavailable', reason='no definition to replace'); results.append(row); continue
    base_rt = ast.unparse(ast.parse(src))
    changed = changed_line_set(base_rt, cand)
    row['changed_set'] = sorted(changed)
    if not changed:
        row.update(artifact='no-op'); results.append(row); continue
    row['artifact'] = 'built'
    dotted = re.sub(r'^src/', '', rel)[:-3].replace('/', '.')
    if dotted.endswith('.__init__'):
        dotted = dotted[:-9]
    row['dotted'] = dotted
    try:
        mfile.write_text(base_rt, encoding='utf-8')
        rt = run_pytest(dst, pp, FLAKY.get(repo, []), f'ind{i}_rt', timeout=TIMEOUT * 5)
        nb, lost = diff(pristine_suite[repo], rt)
        if nb or lost:
            row.update(o2='unavailable', reason='round trip changes outcome'); results.append(row)
            continue
        if row['has_test']:
            row['o0_on_pristine'], _ = gen_test(dotted, r['test_code'], pp, f'ind{i}_gen_pristine', None)
        mfile.write_text(cand, encoding='utf-8')
        imp = subprocess.run([PY, '-c', f'import {dotted}'], cwd=dst, capture_output=True, text=True,
                             env={**os.environ, 'PYTHONPATH': os.pathsep.join(pp)}, timeout=60)
        row['module_imports'] = imp.returncode == 0
        if not row['module_imports']:
            row['import_error'] = (imp.stderr.strip().splitlines() or [''])[-1][:200]
        imp_lines = import_only_lines(dotted, pp, str(mfile), f'ind{i}_imp') if row['module_imports'] else set()
        body_changed = changed - imp_lines
        row['changed_body_lines'] = len(body_changed)
        res = run_pytest(dst, pp, FLAKY.get(repo, []), f'ind{i}_suite', cov_file=str(mfile), timeout=TIMEOUT)
        row['suite_status'] = res['status']
        nb, lost = diff(pristine_suite[repo], res)
        row['o2'] = 'fail' if (nb or lost) else 'pass'
        row['o2_new_failures'], row['o2_lost'] = len(nb), len(lost)
        row['o2_first'] = [res['msgs'].get(t, '') for t in nb[:2]]
        row['o2_reaches'] = bool(body_changed & res['executed']) if row['module_imports'] else None
        if row['has_test']:
            v, g = gen_test(dotted, r['test_code'], pp, f'ind{i}_gen', str(mfile))
            row['o0'] = v
            row['o0_reaches'] = bool(body_changed & g['executed']) if row['module_imports'] else None
    finally:
        subprocess.run(['git', '-C', str(dst), 'checkout', '--', rel], check=True, capture_output=True)
    print(f"[{i:3d}] {repo:14s} {rel[-34:]:34s} chg={len(changed):3d} imp={row.get('module_imports')} "
          f"O2={row.get('o2')} ({row.get('suite_status')}) reach2={row.get('o2_reaches')} O0={row.get('o0')} "
          f"reach0={row.get('o0_reaches')} O0prist={row.get('o0_on_pristine')}", flush=True)
    results.append(row)

def _anon(x):
    """Strip local paths from stored messages (work directory, interpreter)."""
    if isinstance(x, str):
        return x.replace(str(WORK), '<WORK>').replace(sys.base_prefix, '<PYTHON>')
    if isinstance(x, list):
        return [_anon(v) for v in x]
    return x


for row in results:
    for key in ('o2_first', 'import_error'):
        if key in row:
            row[key] = _anon(row[key])
OUT = DATA / ('independent_results.json' if not ONLY_REPOS else f"independent_results_{'_'.join(sorted(ONLY_REPOS))}.json")
json.dump({'python': sys.version, 'timeout': TIMEOUT,
           'pristine': {k: {kk: (sorted(vv) if isinstance(vv, set) else vv) for kk, vv in v.items()
                            if kk not in ('outcomes', 'msgs', 'executed')} for k, v in pristine_suite.items()},
           'rows': results}, open(OUT, 'w'), indent=1)
print('->', OUT)
