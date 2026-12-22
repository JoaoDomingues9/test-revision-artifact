"""Summarise the replication on candidates that no acceptance process selected (offline).

Reads independent_results*.json (rebuild, complete suite, generated test), selection.json, and
the controlled-comparison results control_<ref>_results*.json written by independent_control.py.
Outcomes are three-valued (fail / pass / unknown = no usable test), as in ../control_tables.py.
Usage: python independent_tables.py   -> independent_summary.json, independent_per_candidate.md
"""
import collections, json, os
from pathlib import Path

HERE = Path(__file__).resolve().parent
HERE = Path(os.environ.get('IND_DATA', HERE))   # data directory of the candidate source
rows = [r for f in sorted(HERE.glob('independent_results*.json')) for r in json.load(open(f))['rows']]
out = {'candidates': len(rows), 'repositories': sorted({r['repo'] for r in rows})}
out['artifact'] = dict(collections.Counter(r.get('artifact') + (f": {r['reason']}" if r.get('reason') else '')
                                           for r in rows))
built = [r for r in rows if r.get('artifact') == 'built' and r.get('o2') in ('pass', 'fail')]
imp = [r for r in built if r.get('module_imports')]
out['built_judged'] = {'n': len(built), 'suite_rejects': sum(r['o2'] == 'fail' for r in built),
                       'module_imports': len(imp), 'importable_suite_rejects': sum(r['o2'] == 'fail' for r in imp),
                       'suite_timeouts': sum(r.get('suite_status') == 'timeout' for r in built)}
# the stored generated test on the same module (importable modules only)
g = [r for r in imp if r.get('o0')]
out['generated_test_on_importable'] = {
    'with_test': len(g),
    'suite_rejects_with_test': sum(r['o2'] == 'fail' for r in g),
    'suite_rejects_test_passes': sum(r['o2'] == 'fail' and r['o0'] == 'pass' for r in g),
    'of_which_reaches': sum(r['o2'] == 'fail' and r['o0'] == 'pass' and bool(r.get('o0_reaches')) for r in g),
    'of_which_fails_on_original': sum(r['o2'] == 'fail' and r['o0'] == 'pass' and r.get('o0_on_pristine') == 'fail' for r in g),
    'suite_accepts_with_test': sum(r['o2'] == 'pass' for r in g),
    'suite_accepts_test_passes': sum(r['o2'] == 'pass' and r['o0'] == 'pass' for r in g)}

sel = json.load(open(HERE / 'selection.json'))
out['selection'] = {'eligible': sel['eligible'], 'pool_after_exclusions': sel['pool_after_exclusions'],
                    'selected': len(sel['selected']), 'max_per_repo': sel['max_per_repo']}
res = {}
for ref in ('original', 'patched'):
    for f in sorted(HERE.glob(f'control_{ref}_results*.json')):
        for r in json.load(open(f))['rows']:
            res[(ref, r['k'])] = r


def last_on_patched(r):
    if r.get('llm_error'):
        return 'unknown'
    u = (r.get('unfiltered') or {}).get('patched')
    if not u:
        return 'unknown'
    if u['failed']:
        return 'fail'
    return 'pass' if u['passed'] else 'unknown'


def kept_on_other(r):
    """Kept tests on the other version; every test skipped there is unknown, not a pass."""
    v = r.get('verdict_kept_other')
    u = (r.get('unfiltered') or {}).get('patched' if r['ref'] == 'original' else 'original')
    if v == 'pass' and u is not None and u['passed'] == 0:
        return 'unknown'
    return {'fail': 'fail', 'pass': 'pass'}.get(v, 'unknown')


def three(vals):
    return {'fail': vals.count('fail'), 'pass': vals.count('pass'), 'unknown': vals.count('unknown')}


done = [s for s in sel['selected'] if ('original', s['k']) in res and ('patched', s['k']) in res]
out['compared'] = len(done)
out['llm_errors'] = sum(bool(res[(ref, s['k'])].get('llm_error')) for s in done for ref in ('original', 'patched'))
for verdict, name in (('fail', 'suite_rejects'), ('pass', 'suite_accepts')):
    ks = [s for s in done if s['o2'] == verdict]
    out[name] = {'n': len(ks), 'repositories': len({s['repo'] for s in ks}),
                 'original_last_file_on_patched': three([last_on_patched(res[('original', s['k'])]) for s in ks]),
                 'original_kept_on_patched': three([kept_on_other(res[('original', s['k'])]) for s in ks]),
                 'patched_last_file_on_patched': three([last_on_patched(res[('patched', s['k'])]) for s in ks]),
                 'patched_kept_on_original': three([kept_on_other(res[('patched', s['k'])]) for s in ks])}
    pairs = [(last_on_patched(res[('original', s['k'])]), last_on_patched(res[('patched', s['k'])])) for s in ks]
    out[name]['pairs_original_vs_patched_last_file'] = dict(collections.Counter(f'{a}/{b}' for a, b in pairs))
print(json.dumps(out, indent=1))
json.dump(out, open(HERE / 'independent_summary.json', 'w'), indent=1)

sym = {'fail': 'F', 'pass': 'P', 'unknown': 'U'}
lines = ['| k | Repository | Replaced | Suite | Suite reaches | From original: last file on patched | kept on patched | From patched code: last file on patched | kept on original |',
         '|---:|---|---|---|---|:-:|:-:|:-:|:-:|']
for s in sorted(done, key=lambda s: (s['o2'], s['repo'], s['k'])):
    o, p = res[('original', s['k'])], res[('patched', s['k'])]
    lines.append(f"| {s['k']} | {s['repo']} | `{', '.join(s['names'])[:40]}` | {'rejects' if s['o2'] == 'fail' else 'accepts'} | "
                 f"{s.get('o2_reaches')} | {sym[last_on_patched(o)]} | {sym[kept_on_other(o)]} | {sym[last_on_patched(p)]} | {sym[kept_on_other(p)]} |")
(HERE / 'independent_per_candidate.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
print('-> independent_summary.json, independent_per_candidate.md')
