"""Characterisation tests from the ORIGINAL code, judged on the same artifacts.

For every candidate that the same-artifact replay could build (same_artifact_results.json),
the study's model (qwen3-coder-next:q8_0, temperature 0.2, 8192 output tokens, seed 7) is
given ONLY the original source of the definitions that the candidate replaces and the module
path. It never sees the patch. It writes a pytest file that pins the current behaviour.
Budget as in the pipeline: up to three attempts, each later attempt receiving the failures
on the original module. Tests still failing on the original module after the last attempt
are deselected (characterisation keeps only what the original code satisfies).
The kept tests then run on the candidate's artifact (the rebuilt module), under coverage.

Usage: CHARAC_GATEWAY=<ollama url> python charac.py [repo,...]   -> charac_results.json
"""
import ast, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
src_text = (HERE / 'same_artifact.py').read_text(encoding='utf-8')
lib = src_text[:src_text.index('clones, pristine_suite = {}, {}')]
_argv = sys.argv
sys.argv = [sys.argv[0]]
exec(compile(lib, 'same_artifact_lib', 'exec'))            # parse_agg, build_candidate, run_pytest, ...
sys.argv = _argv

GATEWAY = os.environ['CHARAC_GATEWAY']          # base URL of an Ollama server serving MODEL
MODEL = 'qwen3-coder-next:q8_0'
OPTIONS = {'temperature': 0.2, 'num_predict': 8192, 'seed': 7}
ATTEMPTS = 3
SA = json.load(open(HERE / 'same_artifact_results.json'))
O2ROWS = {r['k']: r for r in json.load(open(HERE / 'replaced_definitions.json'))}
ONLY_C = set(sys.argv[1].split(',')) if len(sys.argv) > 1 else set()
LOG = HERE / 'charac_llm_log.jsonl'

SYSTEM = ('You write pytest characterisation tests for existing Python code. A characterisation '
          'test records what the code does now, so that any change in observable behaviour '
          'makes a test fail.')
PROMPT = """Module `{dotted}` (file `{rel}`) contains the definitions below.

Write one pytest test file that characterises their CURRENT observable behaviour, so that a
change to that behaviour would make a test fail. Requirements:
- import the code under test from `{dotted}`; never copy, redefine, or mock it;
- use only pytest and the standard library;
- cover typical inputs, edge cases, and error behaviour (exceptions and their types);
- assert concrete expected values that the current code produces.
Return only the test file, in a single ```python block.

```python
{code}
```"""
FIX = """Running your test file against the unmodified module gave these failures:

{fails}

The code is correct by definition: characterisation tests must match what it does now.
Return the complete corrected test file in a single ```python block."""


def chat(messages):
    body = json.dumps({'model': MODEL, 'messages': messages, 'stream': False, 'options': OPTIONS}).encode()
    req = urllib.request.Request(GATEWAY.rstrip('/') + '/api/chat', data=body,
                                 headers={'Content-Type': 'application/json'})
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                return json.loads(r.read())['message']['content']
        except Exception as ex:  # noqa: BLE001
            err = ex
            time.sleep(20 * (i + 1))
    raise RuntimeError(f'LLM unavailable: {err}')


def extract(text):
    m = re.findall(r'```(?:python)?\s*\n(.*?)```', text, re.S)
    return (max(m, key=len) if m else text).strip() + '\n'


def original_source(src, names, methods):
    tree = ast.parse(src)
    parts = []
    want = set(names) | {m.split('.')[0] for m in methods}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name in want:
            seg = ast.get_source_segment(src, n, padded=True)
            if n.decorator_list:
                start = n.decorator_list[0].lineno
                seg = '\n'.join(src.splitlines()[start - 1:n.end_lineno])
            parts.append(seg)
    return '\n\n\n'.join(parts)


def run_tests(test_code, pp, tag, deselect=(), cov_file=None):
    d = Path(tempfile.mkdtemp(prefix='ch_', dir=WORK))
    try:
        (d / 'test_charac.py').write_text(test_code, encoding='utf-8')
        args = ['test_charac.py'] + [x for t in deselect for x in ('--deselect', t)]
        r = run_pytest(d, [str(d)] + pp, args, tag, cov_file=cov_file, timeout=300)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return r


def junit_id_to_nodeid(tid):
    cls, name = tid.split('::', 1)
    parts = cls.split('.')
    mod = parts[0]
    rest = parts[1:]
    return '::'.join(['test_charac.py'] + rest + [name]) if mod == 'test_charac' else None


rows = []
clones = {}
for sa in SA['rows']:
    if sa.get('artifact') != 'built':
        continue
    repo = sa['repo']
    if ONLY_C and repo not in ONLY_C:
        continue
    k = sa['k']
    rec = recs[k]
    o2r = O2ROWS[k]
    rel, line = sa['rel'], sa['line']
    if repo not in clones:
        dst = WORK / f'clone_{repo}'
        subprocess.run(['git', '-C', str(dst), 'checkout', '--', '.'], check=True, capture_output=True)
        clones[repo] = dst
    dst = clones[repo]
    pp = [str(dst), str(dst / 'src')]
    mfile = dst / rel
    src = mfile.read_text(encoding='utf-8')
    dotted = sa['dotted']
    code = original_source(src, o2r['replaced_top'], o2r['replaced_method'])
    row = {'k': k, 'repo': repo, 'rel': rel, 'dotted': dotted, 'targets': o2r['replaced_top'] + o2r['replaced_method'],
           'prompt_sha': hashlib.sha256(code.encode()).hexdigest()[:12]}
    messages = [{'role': 'system', 'content': SYSTEM},
                {'role': 'user', 'content': PROMPT.format(dotted=dotted, rel=rel, code=code)}]
    test_code, deselect, attempts = None, [], 0
    for a in range(1, ATTEMPTS + 1):
        attempts = a
        reply = chat(messages)
        with open(LOG, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps({'k': k, 'attempt': a, 'reply': reply}) + '\n')
        test_code = extract(reply)
        try:
            ast.parse(test_code)
        except SyntaxError as ex:
            fails = f'SyntaxError: {ex}'
            messages += [{'role': 'assistant', 'content': reply}, {'role': 'user', 'content': FIX.format(fails=fails)}]
            continue
        r = run_tests(test_code, pp, f'ch{k}_a{a}_pristine')
        bad = {t: r['msgs'].get(t, '') for t, o in r['outcomes'].items() if o in BAD}
        good = [t for t, o in r['outcomes'].items() if o == 'passed']
        row[f'a{a}'] = {'passed': len(good), 'failed': len(bad), 'collected': len(r['outcomes'])}
        if r['outcomes'] and not bad:
            break
        fails = '\n'.join(f'- {t}: {m}' for t, m in list(bad.items())[:15]) or 'no test was collected (import error)'
        messages += [{'role': 'assistant', 'content': reply}, {'role': 'user', 'content': FIX.format(fails=fails)}]
    row['attempts'] = attempts
    # final characterisation set: tests passing on the original module
    r0 = run_tests(test_code, pp, f'ch{k}_final_pristine') if test_code else {'outcomes': {}}
    bad0 = [t for t, o in r0['outcomes'].items() if o in BAD]
    deselect = [n for n in (junit_id_to_nodeid(t) for t in bad0) if n]
    kept = [t for t, o in r0['outcomes'].items() if o == 'passed']
    row['kept_tests'] = len(kept)
    row['dropped_tests'] = len(bad0)
    if not kept:
        row['charac'] = 'unavailable'
        rows.append(row); print(f'[{k:2d}] {repo:14s} charac unavailable (attempts={attempts})', flush=True)
        continue
    # judge the candidate's artifact with the kept tests
    cand = build_candidate(src, parse_patch(rec['refactored_code'])[0], line)
    base_rt = ast.unparse(ast.parse(src))
    changed = changed_line_set(base_rt, cand)
    mfile.write_text(cand, encoding='utf-8')
    try:
        imp_lines = import_only_lines(dotted, pp, str(mfile), f'ch{k}_imp') if sa.get('module_imports') else set()
        r1 = run_tests(test_code, pp, f'ch{k}_artifact', deselect=deselect, cov_file=str(mfile))
    finally:
        subprocess.run(['git', '-C', str(dst), 'checkout', '--', rel], check=True, capture_output=True)
    o = {t: v for t, v in r1['outcomes'].items() if t in set(kept)}
    lost = [t for t in kept if t not in r1['outcomes']]
    nbad = [t for t, v in o.items() if v in BAD]
    row['charac'] = 'fail' if (nbad or lost or not r1['outcomes']) else 'pass'
    row['charac_failing'] = len(nbad) + len(lost)
    row['charac_first'] = [r1['msgs'].get(t, '') for t in nbad[:2]]
    row['charac_reaches'] = bool((changed - imp_lines) & r1['executed']) if sa.get('module_imports') else None
    rows.append(row)
    print(f"[{k:2d}] {repo:14s} attempts={attempts} kept={len(kept)} dropped={len(bad0)} charac={row['charac']} "
          f"failing={row['charac_failing']} reach={row['charac_reaches']} | O0={sa.get('o0')} O2={sa.get('o2')}", flush=True)

OUT = HERE / ('charac_results.json' if not ONLY_C else f"charac_results_{'_'.join(sorted(ONLY_C))}.json")
json.dump({'model': MODEL, 'options': OPTIONS, 'attempts': ATTEMPTS, 'system': SYSTEM, 'prompt': PROMPT,
           'fix': FIX, 'rows': rows}, open(OUT, 'w'), indent=1)
print('->', OUT)
