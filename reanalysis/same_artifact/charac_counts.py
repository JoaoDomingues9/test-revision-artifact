"""Per-candidate test counts for the characterisation tests (no model call).

Replays the final test file of every candidate (the last reply in charac_llm_log.jsonl) and
counts: tests collected on the original module, tests kept (passing there), tests that fail
on the rebuilt module, and kept tests that execute a changed line of the rebuilt module
beyond the lines run at import (coverage dynamic contexts, one context per test function).
The test identifiers behind each count (kept, deselected, failing, reaching) are recorded.
Checks that the verdicts match charac_results.json.

Usage: python charac_counts.py   (clones as in same_artifact.py; SA_WORK for scratch)
Writes charac_counts.json here.
"""
import os, sys
os.environ.setdefault('CHARAC_GATEWAY', 'unused')   # no model call is made
from pathlib import Path
HERE = Path(__file__).resolve().parent
src_text = (HERE / 'charac.py').read_text(encoding='utf-8')
lib = src_text[:src_text.index('rows = []\nclones = {}')]
argv = sys.argv; sys.argv = [argv[0]]
exec(compile(lib, 'charac_lib', 'exec'))   # same_artifact helpers, run_tests, extract, original_source
sys.argv = argv
HERE = Path(__file__).resolve().parent

log = [json.loads(l) for l in open(HERE / 'charac_llm_log.jsonl', encoding='utf-8')]
CH = {r['k']: r for r in json.load(open(HERE / 'charac_results.json'))['rows']}
RC = '[run]\ndynamic_context = test_function\n'


def clone(repo):
    dst = WORK / f'clone_{repo}'
    if not dst.exists():
        local = PROJ / ('.full_mas_work' if manifest[repo]['group'] == 'pilot' else '.dataset_work') / repo
        subprocess.run(['git', 'clone', '--quiet', '--no-hardlinks', str(local) if local.exists()
                        else manifest[repo]['url'], str(dst)], check=True)
        subprocess.run(['git', '-C', str(dst), 'checkout', '--quiet', manifest[repo]['pinned_sha']], check=True)
    subprocess.run(['git', '-C', str(dst), 'checkout', '--', '.'], check=True, capture_output=True)
    return dst


def run_with_contexts(test_code, pp, deselect, cov_file, tag):
    """Run the kept tests under coverage; return outcomes and {test function: executed lines}."""
    d = Path(tempfile.mkdtemp(prefix='cc_', dir=WORK))
    try:
        (d / 'test_charac.py').write_text(test_code, encoding='utf-8')
        (d / '.coveragerc').write_text(RC, encoding='utf-8')
        covdata, xml, js = WORK / f'cov_{tag}', WORK / f'junit_{tag}.xml', WORK / f'cov_{tag}.json'
        for f in (covdata, xml, js):
            if f.exists():
                f.unlink()
        env = {**os.environ, 'PYTHONPATH': os.pathsep.join([str(d)] + pp), 'PYTHONDONTWRITEBYTECODE': '1'}
        args = [x for t in deselect for x in ('--deselect', t)]
        subprocess.run([PY, '-m', 'coverage', 'run', f'--rcfile={d / ".coveragerc"}', f'--data-file={covdata}',
                        f'--include={cov_file}', '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '-o', 'addopts=',
                        f'--junitxml={xml}', 'test_charac.py', *args], cwd=d, env=env, capture_output=True,
                       text=True, timeout=600)
        outcomes, _ = junit_outcomes(xml)
        ctx = {}
        if covdata.exists():
            subprocess.run([PY, '-m', 'coverage', 'json', f'--rcfile={d / ".coveragerc"}', f'--data-file={covdata}',
                            '--show-contexts', '-o', str(js)], cwd=d, capture_output=True, text=True)
            if js.exists():
                for f, data in json.load(open(js))['files'].items():
                    for line, names in (data.get('contexts') or {}).items():
                        for n in names:
                            if n:
                                ctx.setdefault(n, set()).add(int(line))
        return outcomes, ctx
    finally:
        shutil.rmtree(d, ignore_errors=True)


def ctx_name(junit_id):
    cls, name = junit_id.split('::', 1)
    return cls + '.' + name.split('[')[0]


rows = []
for sa in SA['rows']:
    if sa.get('artifact') != 'built':
        continue
    k, repo, rel, dotted = sa['k'], sa['repo'], sa['rel'], sa['dotted']
    replies = [e for e in log if e['k'] == k]
    test_code = extract(replies[-1]['reply'])
    dst = clone(repo)
    pp = [str(dst), str(dst / 'src')]
    mfile = dst / rel
    src = mfile.read_text(encoding='utf-8')
    row = {'k': k, 'repo': repo, 'targets': CH[k]['targets'], 'attempts': len(replies),
           'module_imports': sa['module_imports']}
    try:
        ast.parse(test_code)
        parses = True
    except SyntaxError:
        parses = False
    r0 = run_tests(test_code, pp, f'cc{k}_pristine') if parses else {'outcomes': {}}
    kept = [t for t, o in r0['outcomes'].items() if o == 'passed']
    bad0 = [t for t, o in r0['outcomes'].items() if o in BAD]
    row.update(final_file_parses=parses, collected=len(r0['outcomes']), kept=len(kept), dropped=len(bad0),
               kept_ids=sorted(kept), dropped_ids=sorted(bad0))
    if not kept:
        row.update(verdict='unavailable')
    else:
        cand = build_candidate(src, parse_patch(recs[k]['refactored_code'])[0], sa['line'])
        changed = changed_line_set(ast.unparse(ast.parse(src)), cand)
        mfile.write_text(cand, encoding='utf-8')
        try:
            imp = import_only_lines(dotted, pp, str(mfile), f'cc{k}_imp') if sa['module_imports'] else set()
            deselect = [n for n in (junit_id_to_nodeid(t) for t in bad0) if n]
            out, ctx = run_with_contexts(test_code, pp, deselect, str(mfile), f'cc{k}_art')
        finally:
            subprocess.run(['git', '-C', str(dst), 'checkout', '--', rel], check=True, capture_output=True)
        body = changed - imp
        failing = [t for t in kept if out.get(t) in BAD or t not in out]
        reaching = [t for t in kept if body & ctx.get(ctx_name(t), set())] if sa['module_imports'] else None
        row.update(verdict='fail' if failing else 'pass', failing=len(failing),
                   reaching=None if reaching is None else len(reaching),
                   failing_and_reaching=None if reaching is None else len(set(failing) & set(reaching)),
                   failing_ids=sorted(failing), reaching_ids=None if reaching is None else sorted(reaching))
    row['matches_charac_results'] = (row['verdict'] == CH[k]['charac']
                                     and row['kept'] == CH[k]['kept_tests'])
    rows.append(row)
    print({k: v for k, v in row.items() if not k.endswith('_ids')}, flush=True)

json.dump(rows, open(HERE / 'charac_counts.json', 'w'), indent=1)
print('->', HERE / 'charac_counts.json')
