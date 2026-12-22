"""Summary of positive_controls_v2_results.json (offline, standard library only).

Recomputes both reach variants from the stored per-line reach, with the final rule of
positive_controls_v2.py (module- or class-level lines are not a function, so no per-function
reach is required for them), and prints per-kind counts for the published rule ('one line')
and the stricter one ('each function'), for the suite alone and for the suite with the
characterisation tests.

Usage: python summarize_controls.py   -> controls_summary.json
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODULE_LEVEL = '<module or class level>'
D = json.load(open(HERE / 'positive_controls_v2_results.json'))
rows = [r for r in D['rows'] if r.get('control') != 'not applicable']


def decide(r, names, per_function):
    checks = {'O2': ('pass', r['suite'] if r['suite'] in ('pass', 'fail') else 'unknown', set(r['suite_reached']))}
    if 'char_on_original' in r:
        checks['O0orig'] = (r['char_on_original'], r['char_on_control'], set(r.get('char_reached', [])))
    cl = []
    for n in names:
        if n in checks:
            a, b, reached = checks[n]
            cl.append(('support' if a == b == 'pass' else 'change' if {a, b} == {'pass', 'fail'} else 'none', reached))
    if any(c == 'change' for c, _ in cl):
        return 'reject'
    support = set().union(*[x for c, x in cl if c == 'support']) if any(c == 'support' for c, _ in cl) else set()
    if not support:
        return 'refer'
    if not per_function:
        return 'accept'
    fns = {f: set(v) for f, v in r['changed_functions'].items() if f != MODULE_LEVEL}
    return 'accept' if all(v & support for v in fns.values()) else 'refer'


for r in rows:
    r['p_suite'] = decide(r, ['O2'], False)
    r['p_policy'] = decide(r, ['O2', 'O0orig'], False)
    r['p_policy_each'] = decide(r, ['O2', 'O0orig'], True)
    assert r['p_suite'] == r['policy_O2'] and r['p_policy'] == r['policy_O2_O0orig']

KINDS = ['rename', 'extract', 'helper', 'methobj', 'decorator', 'param']
out = {}
for group, sel in [(k, [r for r in rows if r['kind'] == k and not r['defective']]) for k in KINDS] + [
        ('original two kinds', [r for r in rows if r['kind'] in ('rename', 'extract') and not r['defective']]),
        ('four new kinds', [r for r in rows if r['kind'] not in ('rename', 'extract') and not r['defective']]),
        ('all valid', [r for r in rows if not r['defective']]),
        ('defective', [r for r in rows if r['defective']])]:
    out[group] = {'controls': len(sel), 'functions': len({(r['repo'], r['target']) for r in sel}),
                  **{f'{p}_{d}': sum(r[p] == d for r in sel) for p in ('p_suite', 'p_policy', 'p_policy_each')
                     for d in ('accept', 'reject', 'refer')}}
    o = out[group]
    print(f"{group:20s} n={o['controls']:2d} fns={o['functions']:2d} | suite A/R/F {o['p_suite_accept']}/{o['p_suite_reject']}/{o['p_suite_refer']}"
          f" | policy {o['p_policy_accept']}/{o['p_policy_reject']}/{o['p_policy_refer']}"
          f" | each function {o['p_policy_each_accept']}/{o['p_policy_each_reject']}/{o['p_policy_each_refer']}")
valid = [r for r in rows if not r['defective']]
print('\nreferrals (policy):')
for r in valid:
    if r['p_policy'] == 'refer':
        why = ('no changed line beyond import' if not r['body_lines'] else
               'no check reaches a changed line' if r['suite'] == 'pass' and not r['suite_reached'] and not r.get('char_reached')
               else 'checks fail on both versions or reach only through a failing check')
        print('  ', r['k'], r['repo'], r['target'], r['kind'], '|', why, '| suite', r['suite'], len(r['suite_reached']),
              '| char', r.get('char_on_original'), r.get('char_on_control'), len(r.get('char_reached', [])))
print('\none line -> each function (accept -> refer):')
for r in valid:
    if r['p_policy'] != r['p_policy_each']:
        print('  ', r['k'], r['repo'], r['target'], r['kind'], {f: len(v) for f, v in r['changed_functions'].items()},
              'support', sorted(set(r['suite_reached']) | set(r.get('char_reached', []))))
print('\nfunctions with a valid control:', len({(r['repo'], r['target']) for r in valid}),
      '| repositories:', len({r['repo'] for r in valid}))
json.dump({'summary': out, 'rows': [{k: r[k] for k in ('k', 'repo', 'target', 'kind', 'defective', 'suite', 'p_suite',
                                                        'p_policy', 'p_policy_each')} for r in rows]},
          open(HERE / 'controls_summary.json', 'w'), indent=1)
print('-> controls_summary.json')
