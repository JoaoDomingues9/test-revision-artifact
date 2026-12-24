"""Every number of the ASTA paper, from stored results (offline, standard library, a few seconds).

A file ACCEPTS a patch when at least one test passes on the patched version and none fails there.
A CATCHING test passes on the original and fails on the patched version (Zhao et al.: effective).
A MISGUIDED test fails on the original and passes on the patched version (Zhao et al.).
Neither count depends on test names, so renamed tests cannot be miscounted.
"""
import csv, json, re
from collections import Counter, defaultdict
from math import comb
from pathlib import Path
H = Path(__file__).resolve().parent
SA = next(p for p in (H.parent / 'reanalysis/same_artifact', H.parents[1] / 'ICST2027/supplementary/reanalysis/same_artifact') if p.exists())
BAD = ('failure', 'error')
J = lambda p: json.load(open(p, encoding='utf-8'))
def key(t):
    c, n = t.split('::', 1); return '::'.join(c.split('.')[1:] + [re.sub(r'\[.*$', '', n)])
def by_test(f, v):
    o = {}
    for t, x in f.get(v, {}).get('outcomes', {}).items():
        k = key(t); o[k] = 'failed' if x in BAD or o.get(k) == 'failed' else 'passed' if x == 'passed' else o.get(k, 'other')
    return o
def measure(f):
    o, p = by_test(f, 'original'), by_test(f, 'patched')
    usable = f['parses'] and bool(o or p)
    return dict(usable=usable, accepts=bool(p) and 'failed' not in p.values() and 'passed' in p.values(),
                catching=sum(o[k] == 'passed' and p.get(k, 'failed') == 'failed' for k in o),
                misguided=sum(p[k] == 'passed' and o.get(k, 'failed') == 'failed' for k in p), tests=max(len(o), len(p)))
sar = {r['k']: r for r in J(SA / 'same_artifact_results.json')['rows']}
D = []
for r in J(SA / 'revision_changes/revision_transitions.json')['rows']:
    D.append(dict(set='A', run=r['seed'], ref=r['ref'], k=r['k'], repo=r['repo'], newfail=sar[r['k']]['o2_new_failures'], first=measure(r['first']), last=measure(r['last'])))
for r in J(H / 'trace_unselected.json')['rows']:
    b = SA / ('independent' if r['set'] == 'study' else 'independent/gemma') / 'independent_results.json'
    x = {q['i']: q for q in J(b)['rows']}[r['k']]
    D.append(dict(set={'study': 'B', 'gemma': 'C'}[r['set']], run=7, ref=r['ref'], k=r['k'], repo=r['repo'], names=r['names'], newfail=x['o2_new_failures'], first=measure(r['first']), last=measure(r['last'])))
def show(title, rows):
    print(f'\n{title}')
    for ref in ('original', 'patched'):
        g = [r for r in rows if r['ref'] == ref]
        f = lambda a, m: sum(bool(r[a][m]) for r in g); s = lambda a, m: sum(r[a][m] for r in g)
        print(f"  {ref:8} n={len(g):3} usable {f('first','usable')}->{f('last','usable')} | accepts {f('first','accepts')}->{f('last','accepts')} | files with a catching test {f('first','catching')}->{f('last','catching')} (tests {s('first','catching')}->{s('last','catching')}) | with a misguided test {f('first','misguided')}->{f('last','misguided')} (tests {s('first','misguided')}->{s('last','misguided')}) | tests {s('first','tests')}->{s('last','tests')}")
R1 = [r for r in D if r['run'] == 7]
if __name__ == '__main__':
    show('ALL 40 patches, one run each (A run 1 + B + C)', R1)
    for s in 'ABC': show(f'set {s}, run 1', [r for r in R1 if r['set'] == s])
    show('set A, three runs', [r for r in D if r['set'] == 'A'])
    show('40 without voluptuous', [r for r in R1 if r['repo'] != 'voluptuous'])
    show('at most 5 new suite failures', [r for r in R1 if r['newfail'] <= 5])
    show('more than 5', [r for r in R1 if r['newfail'] > 5])
    P = {(r['set'], r['k']): {} for r in R1}
    for r in R1: P[r['set'], r['k']][r['ref']] = r
    acc = [q for q in P if P[q]['patched']['last']['accepts']]
    print('\naccepting repos', Counter(P[q]['patched']['repo'] for q in acc), '| repos in total', len({r['repo'] for r in R1}))
    n = sum(P[q]['patched']['last']['accepts'] > P[q]['original']['last']['accepts'] for q in P); m = sum(P[q]['patched']['last']['accepts'] < P[q]['original']['last']['accepts'] for q in P)
    sign = lambda a, b: min(1, 2 * sum(comb(a + b, i) for i in range(min(a, b) + 1)) / 2 ** (a + b))
    print('paired acceptance: only patch-based', n, 'only original-based', m, 'p', sign(n, m))
    print('patches with a behaviour difference shown by some catching test:', len({(r['set'], r['k']) for r in D if r['first']['catching'] or r['last']['catching']}), 'of', len(P))
    lost = [q for q in P if P[q]['patched']['first']['catching'] and not P[q]['patched']['last']['catching']]
    had = [q for q in P if P[q]['patched']['first']['catching']]
    print('patch-based files that had a catching test:', len(had), '| lost all of them:', len(lost), '| gained:', sum(not P[q]['patched']['first']['catching'] and P[q]['patched']['last']['catching'] > 0 for q in P), '| of the lost, now accept:', sum(P[q]['patched']['last']['accepts'] for q in lost))
    print('accept, and the first file held no catching test:', len(set(acc) - set(had)), '| of these, accepted from the start:', sum(P[q]['patched']['first']['accepts'] for q in set(acc) - set(had)))
    print('  repos of had/lost', len({P[q]['patched']['repo'] for q in had}), len({P[q]['patched']['repo'] for q in lost}), 'largest three first counts', sorted((P[q]['patched']['first']['catching'] for q in had), reverse=True))
    ho = [q for q in P if P[q]['original']['first']['catching']]
    print('original-based that had:', len(ho), 'lost all:', sum(not P[q]['original']['last']['catching'] for q in ho), [(q, P[q]['original']['last']['usable']) for q in ho if not P[q]['original']['last']['catching']])
    print('no difference shown:', [(q, P[q]['patched']['repo']) for q in P if q not in {(r['set'], r['k']) for r in D if r['first']['catching'] or r['last']['catching']}])
    # variations (stored summaries of the ICST runs)
    X = J(SA / 'crossed_repeats/repeat_summary.json')['conditions']; Y = J(SA / 'independent/crossed_replication/crossed_replication_summary.json')
    run1 = lambda c: X[c]['runs']['run 1']['last_pass_patched']
    print('\nread original, revise against patch (40):', run1('read-original_fb-patched') + sum(Y[g]['read-original_fb-patched'] for g in ('study', 'gemma')),
          '| read patch, revise against original (40):', run1('read-patched_fb-original') + sum(Y[g]['read-patched_fb-original'] for g in ('study', 'gemma')))
    for c in ('read-original_fb-original_gemma4-31b', 'read-patched_fb-patched_gemma4-31b'):
        print(c, 'first', sum(v['first_pass_patched'] for v in X[c]['runs'].values()), 'last', sum(v['last_pass_patched'] for v in X[c]['runs'].values()), 'of 30')
    m = lambda f: measure({'parses': f['parses'], **{v: {'outcomes': o} for v, o in f.get('outcomes', {}).items()}})
    print('read patch, revise against original, group A, runs 1-3:', [v['last_pass_patched'] for v in X['read-patched_fb-original']['runs'].values()])
    for ref in ('original', 'patched'):
        rej = {r['k'] for r in D if r['set'] == 'A'}
        ok = lambda r: r.get('verdict_unfiltered_patched') == 'pass' and r['unfiltered']['patched']['passed'] > 0
        print(ref, 'no failure messages', sum(ok(r) for f in SA.glob(f'nofeedback_{ref}_results*.json') for r in J(f)['rows'] if r['k'] in rej), 'of 30')
        N = [{'first': m(r['first']), 'last': m(r['last'])} for r in J(SA / f'neutral_feedback/neutral_{ref}_results.json')['rows']]
        print(ref, 'neutral message: accepts', sum(x['last']['accepts'] for x in N), 'of', len(N), '| files with a catching test', sum(x['first']['catching'] > 0 for x in N), '->', sum(x['last']['catching'] > 0 for x in N))
    pr = {P[q]['patched']['repo'] for q in acc}; print('projects with the difference', len(pr), 'sign p', sign(len(pr), 0))
    A = {(a['set'], a['k']): a['adjudication'] for a in J(SA / 'policy_evaluation/adjudication_results.json')}; S = J(SA / 'policy_evaluation/policy_replications_results.json')
    c = Counter(); [c.update([(A[n, r['k']][:9], (r['checks'].get('O0orig') or {}).get('class'))]) for g, n in zip(S, ('study', 'gemma')) for r in S[g]['rows'] if r['suite'] == 'pass']; print('RQ3', dict(c))

    V = [r for r in J(SA / 'policy_evaluation/positive_controls_v2_results.json')['rows'] if r.get('control') != 'not applicable' and not r['defective']]
    print('rule-based refactorings', len(V), 'of', len({(r['repo'], r['target']) for r in V}), 'functions | original-based tests failing on them', sum(r.get('char_on_original') == 'pass' and r.get('char_on_control') == 'fail' for r in V))
    # round by round (trace_rounds.py): the file that a case holds after 0, 1, and 2 revisions
    T = J(H / 'trace_rounds.json')['rows']; sec = {(r['set'], r['k'], r['ref']): r for r in T if r['part'] == 'rounds'}
    def rounds(q, ref):
        x = sec[(*q, ref)]; b, l = P[q][ref]['first'], P[q][ref]['last']
        return b, b if x['attempts'] == 1 else measure(x['second']) if x['attempts'] == 3 else l, l
    for ref in ('original', 'patched'):
        st = [rounds(q, ref) for q in P]
        print(ref, 'attempts', dict(sorted(Counter(sec[(*q, ref)]['attempts'] for q in P).items())), '| after 0, 1, 2 revisions: accepts', [sum(x[i]['accepts'] for x in st) for i in range(3)],
              'files with a catching test', [sum(x[i]['catching'] > 0 for x in st) for i in range(3)], 'with a misguided test', [sum(x[i]['misguided'] > 0 for x in st) for i in range(3)])
        if ref == 'patched':
            print('  lost all catching tests: at the first revision', sum(x[0]['catching'] > 0 and not x[1]['catching'] for x in st), 'at the second', sum(x[1]['catching'] > 0 and not x[2]['catching'] for x in st), '| regained at the second', sum(x[0]['catching'] > 0 and not x[1]['catching'] and x[2]['catching'] > 0 for x in st))
    held = {q: [x['catching'] for x in rounds(q, 'patched')] for q in P}
    print('catching tests in the patch-based files after 0, 1, 2 revisions:', [sum(v[i] for v in held.values()) for i in range(3)], '| of the', len(had), 'files that held one at first, none left after one revision:', sum(not held[q][1] for q in had),
          '| other files that gained one:', sum(v[1] > 0 and not v[0] for v in held.values()))
    print('acceptances', len(acc), ': lost the tests of the first file', sum(held[q][0] > 0 for q in acc), '| gained tests after one revision and lost them in the next', [(q, held[q]) for q in acc if held[q][1] and not held[q][0]],
          '| never held one', sum(not any(held[q]) for q in acc), ', of which accepted from the start', sum(P[q]['patched']['first']['accepts'] for q in acc if not any(held[q])))
    raw = {('A', r['k'], r['ref']): r for r in J(SA / 'revision_changes/revision_transitions.json')['rows'] if r['seed'] == 7}
    raw |= {({'study': 'B', 'gemma': 'C'}[r['set']], r['k'], r['ref']): r for r in J(H / 'trace_unselected.json')['rows']}
    print('original-based tests that fail on the original, first and last file:', [sum(v == 'failed' for q in P for v in by_test(raw[(*q, 'original')][x], 'original').values()) for x in ('first', 'last')])
    nei = [q for q in P if not P[q]['patched']['last']['accepts'] and not P[q]['patched']['last']['catching']]
    norun = lambda f: list(f.get('patched', {}).get('outcomes', {})) in ([], ['::test_charac'])      # no result on the patched version, or a file that pytest cannot load
    seen = [(raw[(*q, 'patched')]['last'], q) for q in nei if not norun(raw[(*q, 'patched')]['last'])]
    print('patch-based files that neither accept nor catch:', len(nei), '| cannot run on the patched version:', [q for q in nei if norun(raw[(*q, 'patched')]['last'])], '| with a failing test:', len(seen),
          '| failing tests there that pass on the original:', sum(v == 'failed' and by_test(f, 'original').get(k) == 'passed' for f, q in seen for k, v in by_test(f, 'patched').items()))
    # replies cut by the limit of 8,192 tokens: a code block that never closes, or a reply that stops in the middle of a sentence
    def last_replies(ref):
        out = {}
        for g, d in (('A', SA), ('B', SA / 'independent'), ('C', SA / 'independent/gemma')):
            for f in d.glob(f'control_{ref}_llm_log*.jsonl'):
                for line in open(f, encoding='utf-8'): e = json.loads(line); out.setdefault((g, e['k']), {})[e['attempt']] = e['reply']
        return {q: a[max(a)].rstrip() for q, a in out.items()}
    LR = {ref: last_replies(ref) for ref in ('original', 'patched')}
    cut = lambda q, ref: LR[ref][q].count('```') % 2 == 1 or not LR[ref][q].endswith(('```', '.', '!', ':', '?', ')'))
    for ref in ('original', 'patched'): print(ref, 'last reply cut by the limit, of 40:', [q for q in P if cut(q, ref)], '| first file held a catching test:', [q for q in P if cut(q, ref) and P[q][ref]['first']['catching']])
    print('original-based last files that cannot run:', [(q, 'cut' if cut(q, 'original') else 'not cut') for q in P if not P[q]['original']['last']['usable']])
    for ref in ('original', 'patched'):
        g = [{x: m(r[x]) for x in ('first', 'last')} for d in ('second_tester', 'crossed_repeats/second_tester') for f in (SA / d).glob(f'read-{ref}_fb-{ref}_*_results.json') for r in J(f)['rows'] if r['k'] in rej]
        print('second test writer,', ref, len(g), {c: [sum(bool(z[x][c]) for z in g) for x in ('first', 'last')] for c in ('accepts', 'catching')})
    # two checks for agents: which files hold a test that passes on the original and fails on the patch
    fl = lambda ref, a: {q for q in P if P[q][ref][a]['catching']}
    ff, ll, oo = fl('patched', 'first'), fl('patched', 'last'), fl('original', 'last')
    print('flags of 40: first original-based', len(fl('original', 'first')), 'last patch-based', len(ll), 'first patch-based', len(ff), 'last original-based', len(oo), '| of the', len(acc), 'accepted:', len(ff & set(acc)), len(oo & set(acc)), '| first but not original-based', len(ff - oo))
    AJ = {(r['group'], int(r['k'])): r['joao_domingues'] if r['joao_domingues'] == r['nuno_pombo'] else 'disputed' for r in csv.DictReader(open(H / 'judgements.csv', encoding='utf-8'))}
    print('judgements of the 14 patches that the suite accepts:', dict(Counter(AJ.values())))
    U = {(r['set'], r['k'], r['ref']): r for r in T if r['part'] == 'accepted'}
    print('warnings when both original-based files are kept: faulty', len(fl('original', 'first') | oo), 'of', len(P), {k: f"{sum(any(measure(U[(*q, 'original')][a])['catching'] for a in ('first', 'last')) for q in AJ if AJ[q] == k)} of {sum(v == k for v in AJ.values())}" for k in ('changes', 'keeps')},
          '| last reply cut among the 14:', [q for q in AJ if cut(q, 'original')])
    both_groups = Counter((x['repo'], x['rel'], x['line']) for g in ('independent', 'independent/gemma') for x in J(SA / g / 'selection.json')['selected'] if x['o2'] == 'fail')
    print('code that is in both groups B and C:', [k for k, n in both_groups.items() if n > 1])
    for kind in ('changes', 'keeps', 'disputed'):
        qs = [q for q in AJ if AJ[q] == kind]
        print('suite accepts,', kind, len(qs), {f'{a} {ref}': sum(measure(U[(*q, ref)][a])['catching'] > 0 for q in qs) for ref, a in (('patched', 'last'), ('patched', 'first'), ('original', 'first'), ('original', 'last'))}, 'accepts', {f'{a} {ref}': sum(measure(U[(*q, ref)][a])['accepts'] for q in qs) for ref, a in (('patched', 'last'), ('patched', 'first'), ('original', 'first'), ('original', 'last'))})
        if kind != 'keeps': print('  ', [(q, [ (a, ref, measure(U[(*q, ref)][a])['catching']) for ref, a in (('patched', 'first'), ('patched', 'last'), ('original', 'last'))]) for q in qs])
    # intended-behaviour prompt (intended_prompt.py), all 40 patches
    I = [dict(set=r['set'], run=7, ref=r['ref'], k=r['k'], repo=r['repo'], stop=r['stop'], attempts=r['attempts'], first=measure(r['first']), last=measure(r['last']))
         for ref in ('original', 'patched') if (H / f'intended_{ref}.json').exists() for r in J(H / f'intended_{ref}.json')['rows']]
    if not I: raise SystemExit
    show('INTENDED-BEHAVIOUR PROMPT, 40 patches (one patch-based case missing)', I)
    for s in 'ABC': show(f'  set {s}', [r for r in I if r['set'] == s])
    q = {(r['set'], r['k']): r for r in I if r['ref'] == 'patched'}
    both = Counter((P[x]['patched']['last']['accepts'], q[x]['last']['accepts']) for x in q); print('accepts (main prompt, intended prompt):', dict(both))
    print('main prompt on the same patches:', sum(P[x]['patched']['last']['accepts'] for x in q), 'of', len(q), '| stop reasons', Counter((r['ref'], r['stop']) for r in I))
    had = [x for x in q if q[x]['first']['catching']]; lost = [x for x in had if not q[x]['last']['catching']]
    print('patch-based that had a catching test', len(had), 'lost all', len(lost), 'of those accept', sum(q[x]['last']['accepts'] for x in lost), '| accepting repos', Counter(q[x]['repo'] for x in q if q[x]['last']['accepts']))
    it = {(r['set'], r['k'], r['ref']): r for r in I}; both = [x for x in P if x in q]
    print('no patch-based result (the model server failed on every try):', [x for x in P if x not in q])
    for name, get in (('main prompt', lambda x: P[x]['patched']), ('intended prompt', lambda x: q[x])):
        g = [get(x) for x in both]; h = [r for r in g if r['first']['catching']]
        print(f'  {name}, same {len(g)} patch-based files: accepts', sum(r['last']['accepts'] for r in g), '| held a catching test', len(h), 'lost all', sum(not r['last']['catching'] for r in h), '| hold one at the end', sum(r['last']['catching'] > 0 for r in g))
    ia = [x for x in q if q[x]['last']['accepts']]; io = [x for x in P if it[(*x, 'original')]['last']['accepts']]
    print('  accepted patch-based:', len(ia), 'never held a catching test:', sum(not q[x]['first']['catching'] for x in ia), '| accepted original-based:', io)
    shown = {(r['set'], r['k']) for r in D + I if r['first']['catching'] or r['last']['catching']}
    print('patches with a behaviour difference shown by a catching test, both prompts:', len(shown), 'of', len(P), '| not shown:', [x for x in P if x not in shown])
