"""Controlled comparison of the expectation source: tests written from the original vs the patched code.

For each of the 23 rebuilt candidates, the study's model writes tests under one procedure in two
conditions that differ only in the REFERENCE version: the original module or the rebuilt (patched)
module. In both conditions the model sees the module path and the reference version's source of the
top-level definitions that the candidate replaces (both versions normalised by ast.unparse, so
formatting and comments do not differ), never the other version. Prompt, system message, feedback,
model, settings, and budget are those of charac.py (SYSTEM, PROMPT, FIX; temperature 0.2, 8192
output tokens, seed 7, at most three attempts). Each attempt runs on the reference version; the next
attempt receives its failures. Tests of the last file that fail on the reference version are
deselected ("kept" = passing on the reference).

Both the unfiltered last file and the kept tests are then run on BOTH versions, so the effect of
filtering is reported separately. Coverage records whether kept tests execute a changed line of the
patched module beyond those run at import.

Repetitions: CONTROL_SEED=<seed> (other than 7) writes to control_repeats/; CONTROL_IMPORTABLE_ONLY=1
restricts the run to the candidates whose rebuilt module imports.

Usage: CHARAC_GATEWAY=<ollama url> python provenance_control.py original|patched [repo,...]
Writes control_<ref>_results[_<repos>].json and control_<ref>_llm_log[_<repos>].jsonl here.
"""
import os, sys
from pathlib import Path

REF = sys.argv[1]
assert REF in ('original', 'patched'), 'first argument: original or patched'
ONLY_REPOS = set(sys.argv[2].split(',')) if len(sys.argv) > 2 else set()
HERE = Path(__file__).resolve().parent
src_text = (HERE / 'charac.py').read_text(encoding='utf-8')
lib = src_text[:src_text.index('rows = []\nclones = {}')]
argv = sys.argv; sys.argv = [argv[0]]
exec(compile(lib, 'charac_lib', 'exec'))   # chat, extract, run_tests, original_source, SYSTEM/PROMPT/FIX, ...
sys.argv = argv
HERE = Path(__file__).resolve().parent
SEED = int(os.environ.get('CONTROL_SEED', OPTIONS['seed']))     # repetitions use other seeds
OPTIONS['seed'] = SEED
IMPORTABLE_ONLY = os.environ.get('CONTROL_IMPORTABLE_ONLY') == '1'
OUTDIR = HERE if SEED == 7 else HERE / 'control_repeats'
OUTDIR.mkdir(exist_ok=True)
SUFFIX = ('' if SEED == 7 else f'_s{SEED}') + ('' if not ONLY_REPOS else '_' + '_'.join(sorted(ONLY_REPOS)))
LOG = OUTDIR / f'control_{REF}_llm_log{SUFFIX}.jsonl'
OTHER = 'patched' if REF == 'original' else 'original'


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
    if sa.get('artifact') != 'built' or (ONLY_REPOS and sa['repo'] not in ONLY_REPOS):
        continue
    if IMPORTABLE_ONLY and not sa['module_imports']:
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
    row = {'k': k, 'repo': repo, 'ref': REF, 'targets': names, 'module_imports': sa['module_imports'],
           'suite': sa['o2'], 'code_sha': hashlib.sha256(code.encode()).hexdigest()[:12]}
    messages = [{'role': 'system', 'content': SYSTEM},
                {'role': 'user', 'content': PROMPT.format(dotted=dotted, rel=rel, code=code)}]
    test_code = None
    for a in range(1, ATTEMPTS + 1):
        row['attempts'] = a
        try:
            reply = chat(messages)
        except RuntimeError as ex:               # gateway unavailable: record and move on
            row['llm_error'] = str(ex)[:200]
            break
        with open(LOG, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps({'k': k, 'ref': REF, 'attempt': a, 'reply': reply}) + '\n')
        test_code = extract(reply)
        try:
            ast.parse(test_code)
        except SyntaxError as ex:
            messages += [{'role': 'assistant', 'content': reply},
                         {'role': 'user', 'content': FIX.format(fails=f'SyntaxError: {ex}')}]
            continue
        r = on(REF, lambda: run_tests(test_code, pp, f'pc{REF[0]}{k}_a{a}'))
        bad = {t: r['msgs'].get(t, '') for t, o in r['outcomes'].items() if o in BAD}
        row[f'a{a}'] = outcome(r)
        if r['outcomes'] and not bad:
            break
        fails = '\n'.join(f'- {t}: {m}' for t, m in list(bad.items())[:15]) or 'no test was collected (import error)'
        messages += [{'role': 'assistant', 'content': reply}, {'role': 'user', 'content': FIX.format(fails=fails)}]

    if row.get('llm_error'):
        rows.append(row); print({kk: v for kk, v in row.items()}, flush=True)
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
    # unfiltered last file on both versions
    raw = {v: on(v, lambda v=v: run_tests(test_code, pp, f'pc{REF[0]}{k}_raw_{v}')) for v in ('original', 'patched')}
    row['unfiltered'] = {v: outcome(raw[v]) for v in raw}
    rp = raw['patched']['outcomes']
    row['verdict_unfiltered_patched'] = 'pass' if rp and not any(o in BAD for o in rp.values()) else 'fail'
    # filtering on the reference version
    kept = sorted(t for t, o in raw[REF]['outcomes'].items() if o == 'passed')
    dropped = sorted(t for t, o in raw[REF]['outcomes'].items() if o in BAD)
    row.update(kept=len(kept), dropped=len(dropped), kept_ids=kept, dropped_ids=dropped)
    if not kept:
        row['verdict_kept_other'] = 'unavailable'
        rows.append(row); print({kk: v for kk, v in row.items() if not kk.endswith('_ids') and not kk.startswith('a')}, flush=True)
        continue
    deselect = [n for n in (junit_id_to_nodeid(t) for t in dropped) if n]
    oth = raw[OTHER]['outcomes']
    kept_fail_other = [t for t in kept if oth.get(t) in BAD or t not in oth]
    row['kept_failing_on_other'] = len(kept_fail_other)
    row['kept_failing_on_other_ids'] = kept_fail_other
    row['verdict_kept_other'] = 'fail' if kept_fail_other else 'pass'
    # set-level reach of the kept tests on the patched module
    if sa['module_imports']:
        def reach_run():
            imp = import_only_lines(dotted, pp, str(mfile), f'pc{REF[0]}{k}_imp')
            r = run_tests(test_code, pp, f'pc{REF[0]}{k}_cov', deselect=deselect, cov_file=str(mfile))
            return bool((changed - imp) & r['executed'])
        row['kept_reach_patched'] = on('patched', reach_run)
    rows.append(row)
    print({kk: v for kk, v in row.items() if not kk.endswith('_ids') and not kk.startswith('a')}, flush=True)

OUT = OUTDIR / f'control_{REF}_results{SUFFIX}.json'
json.dump({'model': MODEL, 'options': OPTIONS, 'attempts': ATTEMPTS, 'reference': REF, 'system': SYSTEM,
           'prompt': PROMPT, 'fix': FIX, 'rows': rows}, open(OUT, 'w'), indent=1)
print('->', OUT)
