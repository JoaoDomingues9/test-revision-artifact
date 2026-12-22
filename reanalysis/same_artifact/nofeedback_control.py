"""No-feedback condition for the controlled comparison (needs the model).

Same 15 rebuilt candidates whose module imports, same two reference versions, same model,
prompt, settings, budget (at most three attempts), and stopping rule (stop when every
collected test passes on the reference) as provenance_control.py, run 1 (seed 7). The only
change: attempts 2 and 3 do not receive the failures of the previous attempt. Each is a fresh
generation from the same prompt, with seeds 8 and 9, so that it can differ from attempt 1.

Attempt 1 is shared with the feedback condition by construction: it is the reply already
logged for run 1 (same prompt, same seed), read from control_<ref>_llm_log*.jsonl, not
regenerated. The two conditions therefore diverge only from attempt 2 on. The last file, the
filtering on the reference, and the runs on both versions are as in provenance_control.py.

Runs 2 and 3: CONTROL_SEED=101 or 202 reuses the first attempts logged for that run
(control_repeats/) and draws attempts 2 and 3 with seeds 102/103 or 203/204.

Usage: CHARAC_GATEWAY=<ollama url> SA_WORK=<dir> [CONTROL_SEED=101|202] python nofeedback_control.py original|patched
Writes nofeedback_<ref>_results[_s<seed>].json and nofeedback_<ref>_llm_log[_s<seed>].jsonl here.
"""
import os, sys
from pathlib import Path

REF = sys.argv[1]
assert REF in ('original', 'patched'), 'first argument: original or patched'
HERE = Path(__file__).resolve().parent
src_text = (HERE / 'charac.py').read_text(encoding='utf-8')
lib = src_text[:src_text.index('rows = []\nclones = {}')]
argv = sys.argv; sys.argv = [argv[0]]
exec(compile(lib, 'charac_lib', 'exec'))   # chat, extract, run_tests, original_source, SYSTEM/PROMPT/FIX, ...
sys.argv = argv
HERE = Path(__file__).resolve().parent
OTHER = 'patched' if REF == 'original' else 'original'
RUN_SEED = int(os.environ.get('CONTROL_SEED', 7))
SUFFIX = '' if RUN_SEED == 7 else f'_s{RUN_SEED}'
LOG = HERE / f'nofeedback_{REF}_llm_log{SUFFIX}.jsonl'
SEEDS = {1: RUN_SEED, 2: RUN_SEED + 1, 3: RUN_SEED + 2}

# attempt 1 of run 1, as logged by provenance_control.py
first = {}
LOGDIR, PATTERN = (HERE, f'control_{REF}_llm_log*.jsonl') if RUN_SEED == 7 else \
    (HERE / 'control_repeats', f'control_{REF}_llm_log_s{RUN_SEED}_*.jsonl')
for f in sorted(LOGDIR.glob(PATTERN)):
    for line in open(f, encoding='utf-8'):
        e = json.loads(line)
        if e['attempt'] == 1:
            first[e['k']] = e['reply']


def clone(repo):
    dst = WORK / f'clone_{repo}'
    if not dst.exists():
        local = PROJ / ('.full_mas_work' if manifest[repo]['group'] == 'pilot' else '.dataset_work') / repo
        subprocess.run(['git', 'clone', '--quiet', '--no-hardlinks', str(local) if local.exists()
                        else manifest[repo]['url'], str(dst)], check=True)
        subprocess.run(['git', '-C', str(dst), 'checkout', '--quiet', manifest[repo]['pinned_sha']], check=True)
    subprocess.run(['git', '-C', str(dst), 'checkout', '--', '.'], check=True, capture_output=True)
    return dst


def outcome(r):
    o = r['outcomes']
    return {'collected': len(o), 'passed': sum(v == 'passed' for v in o.values()),
            'failed': sum(v in BAD for v in o.values())}


rows = []
for sa in SA['rows']:
    if sa.get('artifact') != 'built' or not sa['module_imports']:
        continue
    k, repo, rel, dotted = sa['k'], sa['repo'], sa['rel'], sa['dotted']
    names = O2ROWS[k]['replaced_top']
    dst = clone(repo)
    pp = [str(dst), str(dst / 'src')]
    mfile = dst / rel
    src = mfile.read_text(encoding='utf-8')
    base_rt = ast.unparse(ast.parse(src))
    cand = build_candidate(src, parse_patch(recs[k]['refactored_code'])[0], sa['line'])
    changed = changed_line_set(base_rt, cand)
    assert sorted(changed) == sa['changed_set'], 'artifact differs from the same-artifact replay'
    versions = {'original': base_rt, 'patched': cand}

    def on(version, fn):
        mfile.write_text(versions[version], encoding='utf-8')
        try:
            return fn()
        finally:
            subprocess.run(['git', '-C', str(dst), 'checkout', '--', rel], check=True, capture_output=True)

    code = original_source(versions[REF], names, [])
    row = {'k': k, 'repo': repo, 'ref': REF, 'condition': 'no-feedback', 'targets': names,
           'module_imports': sa['module_imports'], 'suite': sa['o2'],
           'code_sha': hashlib.sha256(code.encode()).hexdigest()[:12]}
    messages = [{'role': 'system', 'content': SYSTEM},
                {'role': 'user', 'content': PROMPT.format(dotted=dotted, rel=rel, code=code)}]
    test_code = None
    for a in range(1, ATTEMPTS + 1):
        row['attempts'] = a
        if a == 1:
            reply = first[k]                       # shared with the feedback condition
        else:
            OPTIONS['seed'] = SEEDS[a]
            try:
                reply = chat(messages)             # same prompt, no failure messages
            except RuntimeError as ex:
                row['llm_error'] = str(ex)[:200]
                break
        with open(LOG, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps({'k': k, 'ref': REF, 'attempt': a, 'seed': SEEDS[a], 'reused': a == 1,
                                 'reply': reply}) + '\n')
        test_code = extract(reply)
        try:
            ast.parse(test_code)
        except SyntaxError:
            continue
        r = on(REF, lambda: run_tests(test_code, pp, f'nf{REF[0]}{k}_a{a}'))
        row[f'a{a}'] = outcome(r)
        if r['outcomes'] and not any(o in BAD for o in r['outcomes'].values()):
            break
    OPTIONS['seed'] = SEEDS[1]
    if row.get('llm_error'):
        rows.append(row); print(row, flush=True)
        continue
    try:
        ast.parse(test_code)
        parses = True
    except SyntaxError:
        parses = False
    row['final_file_parses'] = parses
    if not parses:
        row.update(kept=0, verdict_unfiltered_patched='unavailable', verdict_kept_other='unavailable')
        rows.append(row); print({kk: v for kk, v in row.items() if not kk.startswith('a')}, flush=True)
        continue
    raw = {v: on(v, lambda v=v: run_tests(test_code, pp, f'nf{REF[0]}{k}_raw_{v}')) for v in ('original', 'patched')}
    row['unfiltered'] = {v: outcome(raw[v]) for v in raw}
    ro, rp = raw['original']['outcomes'], raw['patched']['outcomes']
    row['verdict_unfiltered_patched'] = 'pass' if rp and not any(o in BAD for o in rp.values()) else 'fail'
    row['separating'] = sorted(t for t in (ro if REF == 'original' else rp)
                               if (ro if REF == 'original' else rp)[t] == 'passed'
                               and ((rp if REF == 'original' else ro).get(t) in BAD
                                    or t not in (rp if REF == 'original' else ro)))
    kept = sorted(t for t, o in raw[REF]['outcomes'].items() if o == 'passed')
    dropped = sorted(t for t, o in raw[REF]['outcomes'].items() if o in BAD)
    row.update(kept=len(kept), dropped=len(dropped), kept_ids=kept, dropped_ids=dropped)
    if not kept:
        row['verdict_kept_other'] = 'unavailable'
    else:
        oth = raw[OTHER]['outcomes']
        kept_fail_other = [t for t in kept if oth.get(t) in BAD or t not in oth]
        row['kept_failing_on_other'] = len(kept_fail_other)
        row['verdict_kept_other'] = 'fail' if kept_fail_other else (
            'pass' if any(oth.get(t) == 'passed' for t in kept) else 'unavailable')
    rows.append(row)
    print({kk: v for kk, v in row.items() if not kk.endswith('_ids') and kk != 'separating'}, flush=True)

json.dump({'model': MODEL, 'options': OPTIONS, 'seeds': SEEDS, 'attempts': ATTEMPTS, 'reference': REF,
           'condition': 'no-feedback', 'system': SYSTEM, 'prompt': PROMPT, 'rows': rows},
          open(HERE / f'nofeedback_{REF}_results{SUFFIX}.json', 'w'), indent=1)
print('->', HERE / f'nofeedback_{REF}_results{SUFFIX}.json')
