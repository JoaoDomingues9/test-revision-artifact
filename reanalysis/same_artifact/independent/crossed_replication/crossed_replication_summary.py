"""Summary of the crossed condition on the 30 unselected suite rejections (offline, stdlib only).

Per sample (study's generator: 20; gemma4:latest patches: 10) and pooled, run 1: last files
(before the final filtering) that pass on the patched module in the 2x2 of code read x version
revised against. The diagonal is the replication's controlled comparison (READ = FB), the
off-diagonal the crossed runs (crossed_replication.py). A file passes when it collects a test,
none fails, and at least one passes (all skipped = no usable test), as in independent_tables.py.
Per-candidate contrasts with exact sign tests: revision (read patched; revised against patched vs
original) and reading (revised against patched; read patched vs original).

Usage: python crossed_replication_summary.py   -> crossed_replication_summary.json
"""
import json
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
SA = HERE.parent


def diag_pass(r):
    u = (r.get('unfiltered') or {}).get('patched')
    return bool(u) and not r.get('llm_error') and u['failed'] == 0 and u['passed'] > 0


def sign_p(pos, neg):
    n = pos + neg
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(pos, neg) + 1)) / 2 ** n)


out, pooled = {}, {}
for samp, d in (('study', SA), ('gemma', SA / 'gemma')):
    ks = [s['k'] for s in json.load(open(d / 'selection.json'))['selected'] if s['o2'] == 'fail']
    cell = {}
    for ref in ('original', 'patched'):
        rows = {r['k']: r for r in json.load(open(d / f'control_{ref}_results.json'))['rows']}
        cell[(ref, ref)] = {k: diag_pass(rows[k]) for k in ks}
    for read, fb in (('original', 'patched'), ('patched', 'original')):
        rows = {r['k']: r for r in json.load(open(HERE / samp / f'read-{read}_fb-{fb}_results.json'))['rows']}
        cell[(read, fb)] = {k: rows[k].get('last', {}).get('gate_patched') == 'pass' for k in ks}
        cell[(read, fb, 'sep_orig')] = sum(bool(rows[k].get('last', {}).get('separating', {}).get('orig_side')) for k in ks)
        cell[(read, fb, 'kept_fail_other')] = sum(rows[k].get('verdict_kept_other') == 'fail' for k in ks)
    o = {'n': len(ks), **{f'read-{a}_fb-{b}': sum(cell[(a, b)].values()) for a in ('original', 'patched') for b in ('original', 'patched')},
         'crossed_sep_orig_side': {f'read-{a}_fb-{b}': cell[(a, b, 'sep_orig')] for a, b in (('original', 'patched'), ('patched', 'original'))},
         'crossed_kept_fail_other': {f'read-{a}_fb-{b}': cell[(a, b, 'kept_fail_other')] for a, b in (('original', 'patched'), ('patched', 'original'))}}
    for name, (x, y) in (('revision', (('patched', 'patched'), ('patched', 'original'))),
                         ('reading', (('patched', 'patched'), ('original', 'patched')))):
        pos = sum(cell[x][k] and not cell[y][k] for k in ks); neg = sum(cell[y][k] and not cell[x][k] for k in ks)
        o[name] = {'more': pos, 'fewer': neg, 'sign_p': round(sign_p(pos, neg), 4)}
        pooled.setdefault(name, [0, 0]); pooled[name][0] += pos; pooled[name][1] += neg
    out[samp] = o
    print(samp, json.dumps(o))
out['pooled'] = {name: {'more': p, 'fewer': n, 'sign_p': round(sign_p(p, n), 4)} for name, (p, n) in pooled.items()}
print('pooled', out['pooled'])
json.dump(out, open(HERE / 'crossed_replication_summary.json', 'w'), indent=1)
print('-> crossed_replication_summary.json')
