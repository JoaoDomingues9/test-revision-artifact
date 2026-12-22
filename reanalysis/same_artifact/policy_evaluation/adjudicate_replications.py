"""Adjudication of the suite-accepted candidates in the replication samples (offline, no model).

The suite's acceptance is not a correctness label. For each suite-accepted candidate of the two
replication samples, this records either an executable probe (a public call run in a fresh
interpreter on the original module and on the module rebuilt with the candidate, the
reconstruction of same_artifact.py) or, where the diff is small enough to argue preservation
directly, the argument. Probes already in ../independent/run_divergences.py
(k=20, 184, 220, 227; gemma k=7, 54) are rerun here with the same code.

Usage: SA_WORK=<dir> python adjudicate_replications.py   -> adjudication_results.json
"""
import ast, json, os, subprocess, sys
from pathlib import Path

OUT_HERE = Path(__file__).resolve().parent
SA_DIR = OUT_HERE.parent
src_text = (SA_DIR / 'same_artifact.py').read_text(encoding='utf-8')
lib = src_text[:src_text.index('clones, pristine_suite = {}, {}')]
argv = sys.argv; sys.argv = [argv[0]]
exec(compile(lib.replace('HERE = Path(__file__).resolve().parent', f'HERE = Path({str(SA_DIR)!r})'), 'lib', 'exec'))
sys.argv = argv

rd = (SA_DIR / 'independent' / 'run_divergences.py').read_text(encoding='utf-8')
ns = {}
exec(rd[rd.index('PROBES = {'):rd.index('for k, (call, probe) in PROBES.items():')].replace(
    "if DATA.name == 'gemma':", "if False:"), ns)
STUDY = dict(ns['PROBES'])
ns2 = {}
exec(rd[rd.index("if DATA.name == 'gemma':"):rd.index('for k, (call, probe) in PROBES.items():')].replace(
    "if DATA.name == 'gemma':", "if True:"), ns2)
GEMMA = dict(ns2['PROBES'])

# Probes added here (referrals and the policy's acceptances that change an interface)
STUDY[51] = ("get_spec(lambda x, y=1: x)",
             "from funcy._inspect import get_spec\nprint(get_spec(lambda x, y=1: x))")
STUDY[67] = ("_add_cases({'given': {}, 'cases': []}, [], filename='x') (perf script)",
             "import sys; sys.path.insert(0, 'perf')\nimport perftest\ntry:\n"
             "    print(perftest._add_cases({'given': {}, 'cases': []}, [], filename='x'))\n"
             "except Exception as e:\n    print(type(e).__name__)")
GEMMA[18] = STUDY[51]
# Behaviour preserved, argued from the diff (no probe can show preservation)
ARGUED = {
    ('study', 41): 'flask-httpauth example verify_password: adds an explicit `return None` where the function '
                   'fell off its end, and an unused `import os`',
    ('study', 149): 'more-itertools random_combination_with_replacement: generator variable `i` renamed `_`, '
                    'a duplicate import of the same `randrange`, docstring reworded (only __doc__ differs)',
    ('study', 199): 'toolz check_valid: unpacked but unused `sigspec` renamed `_`',
    ('gemma', 68): 'toolz check_varargs / _has_varargs: unused `num_pos_only` renamed `_`; '
                   '`elif any(checks): return None; return False` folded into one conditional expression',
    ('gemma', 36): 'jmespath perf script _parse_time: unused `best` removed; a module-level '
                   '`from time import time as clock` that no name lookup reaches (the parameter default '
                   'binds `_clock` at definition time)',
}

out = []
for tag, data, probes in (('study', SA_DIR / 'independent', STUDY), ('gemma', SA_DIR / 'independent' / 'gemma', GEMMA)):
    cands = json.load(open(next(f for f in (data / 'candidates.json', data / 'ungated_candidates.json') if f.exists()),
                           encoding='utf-8'))
    sel = {s['k']: s for s in json.load(open(data / 'selection.json'))['selected']}
    for k, s in sorted(sel.items()):
        if s['o2'] != 'pass':
            continue
        row = {'set': tag, 'k': k, 'repo': s['repo'], 'names': s['names']}
        if (tag, k) in ARGUED:
            row.update(adjudication='preserving (argued)', argument=ARGUED[(tag, k)])
            out.append(row); print(row, flush=True)
            continue
        call, probe = probes[k]
        dst = WORK / f"clone_{s['repo']}"
        if not dst.exists():
            local = PROJ / ('.full_mas_work' if manifest[s['repo']]['group'] == 'pilot' else '.dataset_work') / s['repo']
            subprocess.run(['git', 'clone', '--quiet', str(local) if local.exists() else manifest[s['repo']]['url'], str(dst)], check=True)
            subprocess.run(['git', '-C', str(dst), 'checkout', '--quiet', manifest[s['repo']]['pinned_sha']], check=True)
        pp = [str(dst), str(dst / 'src')]
        mfile = dst / s['rel']
        src = mfile.read_text(encoding='utf-8')
        versions = {'original': ast.unparse(ast.parse(src)),
                    'patched': build_candidate(src, parse_patch(cands[k]['refactored_code'])[0], s['line'])}
        res = {}
        for v, code in versions.items():
            mfile.write_text(code, encoding='utf-8')
            try:
                p = subprocess.run([PY, '-c', probe], cwd=dst, capture_output=True, text=True, timeout=60,
                                   env={**os.environ, 'PYTHONPATH': os.pathsep.join(pp)})
                res[v] = ((p.stdout or p.stderr).strip().splitlines() or [''])[-1][:200]
            finally:
                subprocess.run(['git', '-C', str(dst), 'checkout', '--', s['rel']], check=True)
        row.update(call=call, original=res['original'], patched=res['patched'],
                   adjudication='behaviour change' if res['original'] != res['patched'] else 'no difference observed')
        out.append(row); print(row, flush=True)
json.dump(out, open(OUT_HERE / 'adjudication_results.json', 'w'), indent=1)
print('-> adjudication_results.json')
