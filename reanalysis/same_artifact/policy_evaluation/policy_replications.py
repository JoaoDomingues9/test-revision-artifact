"""The RQ4 policy on the replication samples, with the decision rule of policy_replay.py UNCHANGED
(offline, no model, no test run).

The policy was designed while studying the 23 rebuilt acceptances. Here it judges candidates
that played no part in its design: the controlled-comparison samples of the two replications
(29 Ungated (matched) candidates of the study's generator, 15 Self-tested candidates of
gemma4:latest), chosen by a seeded shuffle before any model call (independent_control.py).
The decision functions (three, classify) are executed from policy_replay.py's source, and the
evidence per check is assembled exactly as there, from the stored results:

  O2      complete suite, differential; passes on the pristine module by construction;
          reach = executes a changed line beyond import (independent_results.json).
  O0      the candidate's own generated test, on the rebuilt and on the original module
          (independent_results.json).
  O0orig  tests written from the ORIGINAL by the study's model (the original arm of the
          replication's controlled comparison, control_original_results.json): kept tests
          pass on the original by construction; outcome and reach on the patched module.
  P       tests written from the PATCHED code (control_patched_results.json): kept tests pass
          on the patched module by construction; outcome on the original; reach on patched.

Tiers as in policy_replay.py. A check that passes on one version and fails on the other
rejects (a rejection prevails); otherwise a check that passes on both and reaches the change
accepts; otherwise refer. Also reported: the suite tier on every importable rebuilt candidate
of each replication (no sample).

Reach of suite acceptances in toolz, jsonschema, mistune, and sqlparse comes from
reach_fix_results.json (coverage fix, covfix.py).

Usage: python policy_replications.py   -> policy_replications_results.json (next to this script)
"""
import json
from pathlib import Path

OUT_HERE = Path(__file__).resolve().parent
SA_DIR = OUT_HERE.parent
src = (SA_DIR / 'policy_replay.py').read_text(encoding='utf-8')
ns = {}
exec(src[src.index('def three'):src.index('TIERS = ')], ns)          # three(), checks(), classify()
three, classify = ns['three'], ns['classify']
TIERS = {"O0 only (pipeline's own test)": ['O0'], 'O2 only': ['O2'], 'O2 + O0orig': ['O2', 'O0orig'],
         'O2 + O0orig + O0 + P': ['O2', 'O0orig', 'O0', 'P']}


def decide(chk, names):
    cl = [chk[n] for n in names if n in chk]
    if any(x['class'] == 'change' for x in cl):
        return 'reject'
    if any(x['class'] == 'support' and x['reaches'] for x in cl):
        return 'accept'
    return 'refer'


# Reach in repositories whose coverage configuration makes the stored reach unreliable
# (covfix.py): recomputed by reach_fix.py for every suite acceptance there; it replaces the
# stored reach of the suite, of the generated test, and of the original-derived tests.
FIX = {(r['set'], r['k']): r for r in json.load(open(OUT_HERE / 'reach_fix_results.json'))}

out = {}
for name, d in (('study_generator', SA_DIR / 'independent'), ('gemma4_latest', SA_DIR / 'independent' / 'gemma')):
    res = {r['i']: r for f in sorted(d.glob('independent_results*.json')) for r in json.load(open(f))['rows']}
    sel = json.load(open(d / 'selection.json'))['selected']
    O = {r['k']: r for r in json.load(open(d / 'control_original_results.json'))['rows']}
    P = {r['k']: r for r in json.load(open(d / 'control_patched_results.json'))['rows']}
    rows = []
    for s in sel:
        k = s['k']
        r = res[k]
        assert r['o2'] == s['o2'] and r.get('module_imports')
        ev = {'O2': ('pass', three(r.get('o2')), bool(r.get('o2_reaches')))}
        if r.get('has_test'):
            ev['O0'] = (three(r.get('o0_on_pristine')), three(r.get('o0')), bool(r.get('o0_reaches')))
        o = O.get(k)
        if o and o.get('kept'):
            ev['O0orig'] = ('pass', three(o.get('verdict_kept_other')), bool(o.get('kept_reach_patched')))
        p = P.get(k)
        if p and p.get('kept'):
            ev['P'] = (three(p.get('verdict_kept_other')), 'pass', bool(p.get('kept_reach_patched')))
        fx = FIX.get((name, k))
        if fx:
            for n, key in (('O2', 'suite_reached'), ('O0', 'o0_reached'), ('O0orig', 'char_reached')):
                if n in ev and key in fx:
                    ev[n] = (ev[n][0], ev[n][1], bool(fx[key]))
        chk = {n: {'pristine': a, 'patched': b, 'reaches': c, 'class': classify(a, b)} for n, (a, b, c) in ev.items()}
        row = {'k': k, 'repo': s['repo'], 'names': s['names'], 'suite': s['o2'], 'checks': chk}
        for tier, names in TIERS.items():
            row[tier] = decide(chk, names)
        rows.append(row)
    summ = {}
    for tier in TIERS:
        summ[tier] = {}
        for grp in ('fail', 'pass'):
            g = [x for x in rows if x['suite'] == grp]
            summ[tier]['suite_' + {'fail': 'rejects', 'pass': 'accepts'}[grp]] = {
                dd: sum(x[tier] == dd for x in g) for dd in ('accept', 'reject', 'refer')}
        summ[tier]['accepted_k'] = [x['k'] for x in rows if x[tier] == 'accept']
    # suite tier on every importable rebuilt candidate (no sample)
    pop = [r for r in res.values() if r.get('artifact') == 'built' and r.get('module_imports') and r.get('o2') in ('pass', 'fail')]
    whole = {'candidates': len(pop),
             'suite_rejects': sum(r['o2'] == 'fail' for r in pop),
             'suite_accepts_reaching': sum(r['o2'] == 'pass' and bool(r.get('o2_reaches')) for r in pop),
             'suite_accepts_not_reaching': sum(r['o2'] == 'pass' and not r.get('o2_reaches') for r in pop)}
    out[name] = {'sample': len(rows), 'summary': summ, 'whole_population_suite_tier': whole, 'rows': rows}
    print(f'== {name}: {len(rows)} sampled ({sum(x["suite"] == "fail" for x in rows)} suite rejections)')
    for tier in TIERS:
        print(f'  {tier:30s}', summ[tier]['suite_rejects'], summ[tier]['suite_accepts'], 'accepted', summ[tier]['accepted_k'])
    print('  whole population, suite tier:', whole)
    print('  per candidate (suite accepts):')
    for x in rows:
        if x['suite'] == 'pass':
            print('   ', x['k'], x['repo'], x['names'], {n: (c['pristine'][0] + c['patched'][0] + ('r' if c['reaches'] else '-'))
                                                       for n, c in x['checks'].items()},
                  '->', x['O2 only'], x['O2 + O0orig'], x['O2 + O0orig + O0 + P'])
json.dump(out, open(OUT_HERE / 'policy_replications_results.json', 'w'), indent=1)
print('-> policy_replications_results.json')
