"""Three-run summary of the crossed condition and of the second test writer (offline).

Run 1 (seed 7) comes from ../{crossed,second_tester}/,
runs 2-3 (seeds 101, 202) from crossed/ and second_tester/ next to this script
(repeat_control.py). The uncrossed diagonal of the 2x2 (read = revised against, study's model)
is the controlled comparison itself (control_*results*.json, control_repeats/). Counts, per
condition and run, on the 10 suite rejections: last files (before the final filtering) that pass
on the patched module; first files that pass there; last files holding a separating test on
the original's side (passes on the original, fails on the patched module) or on the patch's
side; kept tests (filtered on the version revised against) that fail on the other version.
Standard library only.

Usage: python repeat_tables.py   -> repeat_summary.json
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SA_DIR = HERE.parent
SEEDS = {7: 'run 1', 101: 'run 2', 202: 'run 3'}
SUITE_REJ = [r['k'] for r in json.load(open(SA_DIR / 'same_artifact_results.json'))['rows']
             if r.get('artifact') == 'built' and r.get('module_imports') and r['o2'] == 'fail']


def load(kind, tag, seed):
    if seed == 7:
        f = SA_DIR / kind / f'{tag}_results.json'
    else:
        f = HERE / kind / f'{tag}_s{seed}_results.json'
    return json.load(open(f)) if f.exists() else None


def summarise(res):
    rows = [x for x in res['rows'] if x['k'] in SUITE_REJ]
    ok = [x for x in rows if not x.get('llm_error')]
    g = lambda x, lab, key: x.get(lab, {}).get(key)
    return {'candidates': len(rows), 'llm_errors': len(rows) - len(ok),
            'first_pass_patched': sum(g(x, 'first', 'gate_patched') == 'pass' for x in ok),
            'last_pass_patched': sum(g(x, 'last', 'gate_patched') == 'pass' for x in ok),
            'last_none': sum(g(x, 'last', 'gate_patched') == 'none' for x in ok),
            'last_sep_orig_side': sum(bool(x.get('last', {}).get('separating', {}).get('orig_side')) for x in ok),
            'last_sep_patch_side': sum(bool(x.get('last', {}).get('separating', {}).get('patch_side')) for x in ok),
            'kept_fail_other': sum(x.get('verdict_kept_other') == 'fail' for x in ok),
            'pass_k': sorted(x['k'] for x in ok if g(x, 'last', 'gate_patched') == 'pass'),
            'pass_repos': sorted(x['repo'] for x in ok if g(x, 'last', 'gate_patched') == 'pass')}


def control_diag(ref, seed):
    """The controlled comparison (read = revised against = ref), study's model: last-file passes."""
    if seed == 7:
        files = sorted(SA_DIR.glob(f'control_{ref}_results_*.json'))
    else:
        files = sorted((SA_DIR / 'control_repeats').glob(f'control_{ref}_results_s{seed}_*.json'))
    rows = [r for f in files for r in json.load(open(f))['rows'] if r['k'] in SUITE_REJ]
    return {'candidates': len(rows),
            'last_pass_patched': sum(r.get('verdict_unfiltered_patched') == 'pass' for r in rows)}


out = {'suite_rejections': SUITE_REJ, 'conditions': {}}
CONDS = [('crossed', 'read-original_fb-patched'), ('crossed', 'read-patched_fb-original'),
         ('second_tester', 'read-original_fb-original_gemma4-31b'), ('second_tester', 'read-patched_fb-patched_gemma4-31b')]
for kind, tag in CONDS:
    per = {}
    for seed, run in SEEDS.items():
        r = load(kind, tag, seed)
        if r is not None:
            per[run] = summarise(r)
    tot = {k: sum(v[k] for v in per.values()) for k in ('candidates', 'llm_errors', 'first_pass_patched',
                                                        'last_pass_patched', 'last_none', 'last_sep_orig_side',
                                                        'last_sep_patch_side', 'kept_fail_other')}
    ks = sorted({k for v in per.values() for k in v['pass_k']})
    tot['candidates_passing_at_least_once'] = len(ks)
    out['conditions'][tag] = {'runs': per, 'total': tot}
    print(f'== {tag}')
    for run, v in per.items():
        print(f"   {run}: last P {v['last_pass_patched']}/{v['candidates'] - v['llm_errors']} (none {v['last_none']}) "
              f"first P {v['first_pass_patched']} | sep orig/patch {v['last_sep_orig_side']}/{v['last_sep_patch_side']} "
              f"| kept fail other {v['kept_fail_other']} | errors {v['llm_errors']} | {v['pass_repos']}")
    print(f"   total: last P {tot['last_pass_patched']}/{tot['candidates']} | first P {tot['first_pass_patched']} | "
          f"sep orig/patch {tot['last_sep_orig_side']}/{tot['last_sep_patch_side']} | kept fail other "
          f"{tot['kept_fail_other']} | candidates passing at least once {len(ks)}")
diag = {ref: {SEEDS[s]: control_diag(ref, s) for s in SEEDS} for ref in ('original', 'patched')}
out['controlled_comparison_diagonal'] = diag
print('controlled comparison (diagonal):', {ref: [v['last_pass_patched'] for v in d.values()] for ref, d in diag.items()})
json.dump(out, open(HERE / 'repeat_summary.json', 'w'), indent=1)
print('-> repeat_summary.json')
