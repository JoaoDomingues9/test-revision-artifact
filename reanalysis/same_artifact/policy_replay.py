"""Retrospective evaluation of the acceptance policy proposed in the paper (Sec. IV-D, RQ4), offline.

Policy: apply a candidate only if the file as it will be written changes and parses, and a
behavioural check executes on that file, reaches the changed code, and passes on both the
pristine and the patched code; a check that passes on one version and fails on the other has
observed a behaviour change, so the candidate is rejected; anything else is referred.

Everything is judged on ONE artifact per candidate, the rebuilt module of the same-artifact
replay (what a consistent applier would write); evidence collected on other artifacts (the QA
artifact, the applied file) is not combined with it. A candidate without a rebuilt module has
no artifact the policy can judge and is referred (unknown, never a pass). Per check:
  O2        complete suite, differential: passes on the pristine module by construction;
            reach = it executes a changed line beyond import.
  O0        the stored generated test, run on the rebuilt and on the original module.
  O0orig    characterisation run (charac_counts.json): kept tests pass on the original by
            construction; reach = a kept test executes a changed line beyond import.
  P         tests written from the patched code (controlled comparison, run 1, seed 7):
            kept tests pass on the patched module by construction, run on the original.
A check that fails on both versions, errors, collects nothing, or is missing gives no evidence.
Tiers add evidence: the pipeline's own test (O0); the suite (O2); O2 + O0orig; all four.

Usage: python policy_replay.py   -> policy_results.json (standard library only)
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SA = json.load(open(HERE / 'same_artifact_results.json'))['rows']
CH = {r['k']: r for r in json.load(open(HERE / 'charac_counts.json'))}
P = {}
for f in sorted(HERE.glob('control_patched_results*.json')):
    for r in json.load(open(f))['rows']:
        P[r['k']] = r
KNOWN_CHANGES = {5: 'get_format_args', 19: 'AbortThread'}     # Table V: suite-accepted behaviour changes


def three(v):
    return {'pass': 'pass', 'fail': 'fail'}.get(v, 'unknown')


def checks(r):
    """{check: (outcome on pristine, outcome on patched, reaches)} on the rebuilt module."""
    out = {}
    imp = r.get('module_imports')
    out['O2'] = ('pass', three(r.get('o2')), bool(r.get('o2_reaches')) if imp else False)
    if r.get('has_test'):
        out['O0'] = (three(r.get('o0_on_pristine')), three(r.get('o0')), bool(r.get('o0_reaches')) if imp else False)
    c = CH.get(r['k'])
    if c and c.get('kept'):
        out['O0orig'] = ('pass', three(c.get('verdict')), bool(imp and isinstance(c.get('reaching'), int) and c['reaching'] > 0))
    p = P.get(r['k'])
    if p and p.get('kept'):
        out['P'] = (three(p.get('verdict_kept_other')), 'pass', bool(p.get('kept_reach_patched')))
    return out


def classify(pristine, patched):
    if pristine == 'pass' and patched == 'pass':
        return 'support'
    if {pristine, patched} == {'pass', 'fail'}:
        return 'change'
    return 'none'


TIERS = {'O0 only (pipeline\'s own test)': ['O0'], 'O2 only': ['O2'], 'O2 + O0orig': ['O2', 'O0orig'],
         'O2 + O0orig + O0 + P': ['O2', 'O0orig', 'O0', 'P']}
rows, summary = [], {}
for r in SA:
    row = {'k': r['k'], 'repo': r['repo'], 'built': r.get('artifact') == 'built',
           'module_imports': r.get('module_imports'), 'suite': r.get('o2')}
    ch = checks(r) if row['built'] else {}
    row['checks'] = {n: {'pristine': a, 'patched': b, 'reaches': c, 'class': classify(a, b)} for n, (a, b, c) in ch.items()}
    for tier, names in TIERS.items():
        if not row['built']:
            d = 'refer'                                   # no artifact the policy can judge
        else:
            cl = [row['checks'][n] for n in names if n in row['checks']]
            if any(x['class'] == 'change' for x in cl):
                d = 'reject'
            elif any(x['class'] == 'support' and x['reaches'] for x in cl):
                d = 'accept'
            else:
                d = 'refer'
        row[tier] = d
    rows.append(row)

for tier in TIERS:
    cnt = {d: sum(r[tier] == d for r in rows) for d in ('accept', 'reject', 'refer')}
    acc = [r for r in rows if r[tier] == 'accept']
    summary[tier] = {**cnt,
                     'accepted_k': [r['k'] for r in acc],
                     'accepted_suite_rejects': [r['k'] for r in acc if r['suite'] == 'fail'],
                     'known_changes_rejected': [KNOWN_CHANGES[k] for k in KNOWN_CHANGES
                                                if next(x for x in rows if x['k'] == k)[tier] == 'reject'],
                     'suite_rejections_rejected': sum(r[tier] == 'reject' for r in rows if r['suite'] == 'fail'),
                     'built_referred': sum(r[tier] == 'refer' for r in rows if r['built'])}
    print(f"{tier:32s} accept {cnt['accept']:2d} reject {cnt['reject']:2d} refer {cnt['refer']:2d} | "
          f"accepted {summary[tier]['accepted_k']} (suite rejects {summary[tier]['accepted_suite_rejects']}) | "
          f"known changes rejected {summary[tier]['known_changes_rejected']} | "
          f"suite rejections rejected {summary[tier]['suite_rejections_rejected']}/18 | built referred {summary[tier]['built_referred']}")
json.dump({'tiers': TIERS, 'summary': summary, 'rows': rows}, open(HERE / 'policy_results.json', 'w'), indent=1)
print('-> policy_results.json')
