"""Same-artifact replay of the 58 accepted candidates (offline, no LLM, no pipeline).

For each stored candidate ONE artifact is built: the pristine module with the candidate's
definitions substituted (the AST reconstruction of the paper's complete-suite replay,
revision/o2_scale/o2_scale.py, main variant). Every check then runs on that artifact:

  O2  complete repository suite, differential verdict vs the pristine module, under
      coverage restricted to the module file -> does the suite execute a changed line?
  O0  the stored generated test, importing the PRODUCTION module (repo-context shim
      without the stored span), under the same coverage -> does the test execute a
      changed line of the production code? Also run against the pristine module.
  O3  single-point AST mutants placed on changed lines of the artifact; each mutant is
      judged by the generated test and by the complete suite (same mutants for both).

Usage: python same_artifact.py [repo,...]  (writes same_artifact_results.json here)
Needs pytest, coverage, and the repositories' test dependencies (requirements.txt here).
Clones are taken from the pinned work dirs under MAS_PROJECT_ROOT when present, otherwise from
the manifest URL at the pinned commit; they are created under SA_WORK (default ./work).
"""
import ast, difflib, json, os, re, shutil, subprocess, sys, tempfile, textwrap, time, csv
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUPP = HERE.parents[1]                       # supplementary/
PROJ = Path(os.environ.get('MAS_PROJECT_ROOT', HERE.parents[4]))   # holds .full_mas_work/.dataset_work clones
WORK = Path(os.environ.get('SA_WORK', HERE / 'work'))
WORK.mkdir(exist_ok=True)
PY = sys.executable
BS = chr(92)
FLAKY = {'mistune': ['-k', 'not near_linear']}
MUT_CAP = 30

recs = json.load(open(SUPP / 'reanalysis/accepted_patches.json', encoding='utf-8'))
REJ = {(r['repo'], r['aggregate_id']) for r in json.load(open(HERE.parent / 'rejected_records.json'))}
manifest = {r['name']: r for r in csv.DictReader(open(SUPP / 'manifest.csv', encoding='utf-8'))}
ONLY = set(sys.argv[1].split(',')) if len(sys.argv) > 1 else set()


def norm(a):
    a = a.replace(BS + BS, BS)
    a = re.sub(r'^.*?(\.full_mas_work|\.dataset_work)' + re.escape(BS) + r'[^' + re.escape(BS) + r']+' + re.escape(BS), '', a)
    return a.replace('<ROOT>' + BS, '').replace(BS, '/')


def parse_agg(agg):
    tool, rest = agg.split('_', 1)
    path, line = rest.rsplit('_', 1)
    path = path.replace(BS, '/')
    m = re.search(r'\.(full_mas|dataset)_work/[^/]+/(.*)$', path)
    if m:
        path = m.group(2)
    return tool, path, int(line)


# ---- reconstruction: copied from revision/o2_scale/o2_scale.py (main variant) ----------
def parse_patch(code):
    try:
        return ast.parse(textwrap.dedent(code)), 'direct'
    except SyntaxError:
        pass
    lines = code.splitlines()
    head, i = [], 0
    while i < len(lines) and (not lines[i].strip() or lines[i].startswith(('import ', 'from ', '#'))):
        head.append(lines[i]); i += 1
    rest = lines[i:]
    try:
        h = ast.parse('\n'.join(head))
        r = ast.parse(textwrap.dedent('\n'.join(rest)))
        h.body.extend(r.body)
        return h, 'split-imports'
    except SyntaxError:
        return None, 'unparseable'


def build_candidate(pristine_src, patch_tree, line):
    mtree = ast.parse(pristine_src)
    defs = [n for n in patch_tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    by_name = {n.name: n for n in defs}
    replaced_top, replaced_method = [], []
    for idx, node in enumerate(mtree.body):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name in by_name:
            mtree.body[idx] = by_name[node.name]
            replaced_top.append(node.name)
    funcs = {n.name: n for n in defs if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
             and n.name not in replaced_top}
    if funcs:
        for node in ast.parse(pristine_src).body:
            if isinstance(node, ast.ClassDef) and node.lineno <= line <= (node.end_lineno or node.lineno):
                tgt = [n for n in mtree.body if isinstance(n, ast.ClassDef) and n.name == node.name]
                if not tgt:
                    continue
                cls = tgt[0]
                for j, m in enumerate(cls.body):
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name in funcs:
                        cls.body[j] = funcs[m.name]
                        replaced_method.append(f'{cls.name}.{m.name}')
    if not replaced_top and not replaced_method:
        return None

    def names_of(n):
        ts = n.targets if isinstance(n, ast.Assign) else [n.target]
        return {x.id for t in ts for x in ast.walk(t) if isinstance(x, ast.Name)}
    bound = set()
    for n in ast.parse(pristine_src).body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(n.name)
        elif isinstance(n, (ast.Assign, ast.AnnAssign)):
            bound |= names_of(n)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            bound |= {(a.asname or a.name).split('.')[0] for a in n.names}
    used = set(replaced_top) | {m.split('.')[-1] for m in replaced_method}
    cls = None
    if replaced_method and not replaced_top:
        cname = replaced_method[0].split('.')[0]
        cls = next(n for n in mtree.body if isinstance(n, ast.ClassDef) and n.name == cname)
        bound |= {m.name for m in cls.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))}
    to_top, to_cls = [], []
    for n in patch_tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if n.name in bound or n.name in used:
                continue
            (to_cls if cls is not None and not isinstance(n, ast.ClassDef) else to_top).append(n)
        elif isinstance(n, (ast.Assign, ast.AnnAssign)) and names_of(n) and not names_of(n) & bound:
            to_top.append(n)
    if to_cls:
        cls.body.extend(to_cls)
    if to_top:
        anchors = set(replaced_top) | {m.split('.')[0] for m in replaced_method}
        pos = min(i for i, n in enumerate(mtree.body)
                  if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name in anchors)
        mtree.body[pos:pos] = to_top
    have = {ast.unparse(n) for n in mtree.body if isinstance(n, (ast.Import, ast.ImportFrom))}
    new_imps = [n for n in patch_tree.body if isinstance(n, (ast.Import, ast.ImportFrom))
                and ast.unparse(n) not in have and not (isinstance(n, ast.ImportFrom) and n.module == '__future__')]
    if new_imps:
        last = max([k for k, n in enumerate(mtree.body) if isinstance(n, (ast.Import, ast.ImportFrom))], default=-1)
        pos = last + 1 if last >= 0 else (1 if mtree.body and isinstance(mtree.body[0], ast.Expr)
                                          and isinstance(getattr(mtree.body[0], 'value', None), ast.Constant) else 0)
        mtree.body[pos:pos] = new_imps
    return ast.unparse(ast.fix_missing_locations(mtree))
# -------------------------------------------------------------------------------------------


def changed_line_set(base_src, cand_src):
    """1-based lines of cand_src that differ from base_src (both unparsed: same formatting)."""
    sm = difflib.SequenceMatcher(a=base_src.splitlines(), b=cand_src.splitlines(), autojunk=False)
    out = set()
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ('replace', 'insert'):
            out.update(range(j1 + 1, j2 + 1))
    return out


def junit_outcomes(xml):
    outcomes, msgs = {}, {}
    if xml.exists():
        try:
            for tc in ET.parse(xml).iter('testcase'):
                tid = f"{tc.get('classname', '')}::{tc.get('name', '')}"
                o = 'passed'
                for ch in tc:
                    if ch.tag in ('failure', 'error'):
                        o = ch.tag
                        msgs[tid] = (ch.get('message') or '')[:200]
                    elif ch.tag == 'skipped':
                        o = 'skipped'
                outcomes[tid] = o
        except ET.ParseError:
            pass
    return outcomes, msgs


def _target_lines(files, cwd, cov_file):
    """Executed lines of cov_file only. A repository whose coverage configuration sets `source` or
    `source_pkgs` (toolz, jsonschema, mistune, sqlparse at the pinned commits) makes coverage ignore
    --include and report the whole package; lines of other files must not enter the union."""
    want = os.path.realpath(str(cov_file))
    out = set()
    for f, d in files.items():
        p = f if os.path.isabs(f) else os.path.join(str(cwd), f)
        if os.path.realpath(p) == want:
            out |= set(d['executed_lines'])
    return out


def run_pytest(cwd, pythonpath, args, tag, cov_file=None, timeout=900):
    xml = WORK / f'junit_{tag}.xml'
    if xml.exists():
        xml.unlink()
    env = {**os.environ, 'PYTHONPATH': os.pathsep.join(pythonpath), 'PYTHONDONTWRITEBYTECODE': '1'}
    pre = [PY, '-m']
    covdata = WORK / f'cov_{tag}'
    if cov_file is not None:
        if covdata.exists():
            covdata.unlink()
        pre = [PY, '-m', 'coverage', 'run', f'--data-file={covdata}', f'--include={cov_file}', '-m']
    cmd = pre + ['pytest', '-q', '--no-header', '-p', 'no:cacheprovider', '-o', 'addopts=',
                 '--continue-on-collection-errors', '-W', 'ignore::pytest.PytestCollectionWarning',
                 f'--junitxml={xml}', *args]
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding='utf-8', errors='replace',
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return {'status': 'timeout', 'outcomes': {}, 'msgs': {}, 'executed': set()}
    outcomes, msgs = junit_outcomes(xml)
    executed = set()
    if cov_file is not None and covdata.exists():
        j = WORK / f'cov_{tag}.json'
        subprocess.run([PY, '-m', 'coverage', 'json', f'--data-file={covdata}', '-o', str(j)],
                       cwd=cwd, capture_output=True, text=True)
        if j.exists():
            executed |= _target_lines(json.load(open(j))['files'], cwd, cov_file)
    tail = [l for l in (p.stdout + p.stderr).splitlines() if re.search(r'\d+ (passed|failed|error)', l)]
    return {'status': 'ran', 'rc': p.returncode, 'secs': round(time.time() - t0, 1), 'outcomes': outcomes,
            'msgs': msgs, 'executed': executed, 'summary': tail[-1] if tail else ''}



def import_only_lines(dotted, pp, cov_file, tag):
    """Lines of cov_file executed merely by importing the module (def/class headers, module code)."""
    covdata = WORK / f'cov_{tag}'
    if covdata.exists():
        covdata.unlink()
    env = {**os.environ, 'PYTHONPATH': os.pathsep.join(pp), 'PYTHONDONTWRITEBYTECODE': '1'}
    script = WORK / f'imp_{tag}.py'
    script.write_text(f'import {dotted}\n', encoding='utf-8')
    subprocess.run([PY, '-m', 'coverage', 'run', f'--data-file={covdata}', f'--include={cov_file}',
                    str(script)], cwd=pp[0], capture_output=True, text=True, env=env, timeout=120)
    j = WORK / f'cov_{tag}.json'
    subprocess.run([PY, '-m', 'coverage', 'json', f'--data-file={covdata}', '-o', str(j)],
                   cwd=pp[0], capture_output=True, text=True)
    ex = set()
    if j.exists():
        ex |= _target_lines(json.load(open(j))['files'], pp[0], cov_file)
    return ex


BAD = ('failure', 'error')


def diff(base, cand):
    new_bad = [t for t, o in cand['outcomes'].items() if o in BAD and base['outcomes'].get(t) not in BAD]
    lost = [t for t, o in base['outcomes'].items() if o == 'passed' and t not in cand['outcomes']]
    return new_bad, lost


SHIM = """\
import importlib as _sa_importlib
_sa_base = _sa_importlib.import_module({dotted!r})
for _sa_k in dir(_sa_base):
    if not _sa_k.startswith("__"):
        globals()[_sa_k] = getattr(_sa_base, _sa_k)
del _sa_base, _sa_k, _sa_importlib
"""


def gen_test(dotted, test_code, pypath, tag, cov_file):
    """Run the stored generated test against the module currently on disk (production)."""
    d = Path(tempfile.mkdtemp(prefix='sa_gen_', dir=WORK))
    try:
        (d / 'module_under_test.py').write_text(SHIM.format(dotted=dotted), encoding='utf-8')
        (d / 'test_module.py').write_text(test_code, encoding='utf-8')
        r = run_pytest(d, [str(d)] + pypath, ['test_module.py'], tag, cov_file=cov_file, timeout=120)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if r['status'] != 'ran':
        return 'timeout', r
    o = r['outcomes']
    if not o:
        return 'error', r                     # nothing collected: the test file does not import
    if any(v in BAD for v in o.values()):
        return 'fail', r
    if all(v == 'skipped' for v in o.values()):
        return 'skipped', r
    return 'pass', r


_BIN = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult, ast.FloorDiv: ast.Div, ast.Mod: ast.Mult}
_CMP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq}
_BOOL = {ast.And: ast.Or, ast.Or: ast.And}


def mutants_on_lines(src, lines, cap=MUT_CAP):
    """Same operators as evaluation/mutation_o3.py, restricted to nodes on changed lines."""
    tree = ast.parse(src)
    edits = []
    for node in ast.walk(tree):
        ln = getattr(node, 'lineno', 0)
        if ln not in lines:
            continue
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
            edits.append((node, 'op', _BIN[type(node.op)](), node.op))
        elif isinstance(node, ast.BoolOp) and type(node.op) in _BOOL:
            edits.append((node, 'op', _BOOL[type(node.op)](), node.op))
        elif isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in _CMP:
            edits.append((node, 'ops', [_CMP[type(node.ops[0])]()], node.ops))
        elif isinstance(node, ast.Constant):
            v = node.value
            if isinstance(v, bool):
                edits.append((node, 'value', not v, v))
            elif isinstance(v, (int, float)):
                edits.append((node, 'value', v + 1, v))
    out = []
    for node, attr, new, old in edits:
        setattr(node, attr, new)
        try:
            out.append(ast.unparse(tree))
        finally:
            setattr(node, attr, old)
    if len(out) > cap:
        step = len(out) / cap
        out = [out[int(i * step)] for i in range(cap)]
    return out


clones, pristine_suite = {}, {}
results = []
for k, r in enumerate(recs):
    repo = r['repo']
    if (repo, r['aggregate_id']) in REJ:
        continue                                   # QA-rejected records: not acceptances
    if ONLY and repo not in ONLY:
        continue
    row = {'k': k, 'repo': repo, 'agg': r['aggregate_id'], 'has_test': bool((r.get('test_code') or '').strip())}
    tool, rel, line = parse_agg(r['aggregate_id'])
    row.update(rel=rel, line=line)
    if repo not in clones:
        src_base = PROJ / ('.full_mas_work' if manifest[repo]['group'] == 'pilot' else '.dataset_work') / repo
        dst = WORK / f'clone_{repo}'
        if not dst.exists():
            # local pinned work dir if present, otherwise the manifest URL at the pinned commit
            subprocess.run(['git', 'clone', '--quiet', '--no-hardlinks', str(src_base) if src_base.exists()
                            else manifest[repo]['url'], str(dst)], check=True, capture_output=True)
            subprocess.run(['git', '-C', str(dst), 'checkout', '--quiet', manifest[repo]['pinned_sha']], check=True,
                           capture_output=True)
        subprocess.run(['git', '-C', str(dst), 'checkout', '--', '.'], check=True, capture_output=True)
        head = subprocess.run(['git', '-C', str(dst), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
        assert head == manifest[repo]['pinned_sha'], (repo, head)
        clones[repo] = dst
        pp = [str(dst), str(dst / 'src')]
        pristine_suite[repo] = run_pytest(dst, pp, FLAKY.get(repo, []), f'{repo}_pristine')
        ps = pristine_suite[repo]
        print(f"[{repo}] pristine {ps.get('summary')} ({ps.get('secs')}s)", flush=True)
    dst = clones[repo]
    pp = [str(dst), str(dst / 'src')]
    mfile = dst / rel
    src = mfile.read_text(encoding='utf-8')
    ptree, how = parse_patch(r['refactored_code'])
    if ptree is None:
        row.update(artifact='unavailable', reason='patch cannot be parsed'); results.append(row); continue
    cand = build_candidate(src, ptree, line)
    if cand is None:
        row.update(artifact='unavailable', reason='no definition to replace'); results.append(row); continue
    base_rt = ast.unparse(ast.parse(src))
    changed = changed_line_set(base_rt, cand)
    row['changed_lines'] = len(changed)
    row['changed_set'] = sorted(changed)
    if not changed:
        row.update(artifact='no-op'); results.append(row); continue
    row['artifact'] = 'built'
    dotted = re.sub(r'^src/', '', rel)[:-3].replace('/', '.')
    if dotted.endswith('.__init__'):
        dotted = dotted[:-9]
    row['dotted'] = dotted
    # no-op guard: the unparsed pristine module must reproduce the pristine suite outcome
    mfile.write_text(base_rt, encoding='utf-8')
    rt = run_pytest(dst, pp, FLAKY.get(repo, []), f'{repo}_{k}_rt')
    nb, lost = diff(pristine_suite[repo], rt)
    if nb or lost:
        mfile.write_text(src, encoding='utf-8')
        row.update(o2='unavailable', reason='round trip changes outcome'); results.append(row); continue
    # generated test on the pristine module (does it encode the original contract?)
    if row['has_test']:
        v, _ = gen_test(dotted, r['test_code'], pp, f'{k}_gen_pristine', None)
        row['o0_on_pristine'] = v
    # the artifact
    mfile.write_text(cand, encoding='utf-8')
    try:
        ast.parse(cand)
        imp = subprocess.run([PY, '-c', f'import {dotted}'], cwd=dst, capture_output=True, text=True,
                             env={**os.environ, 'PYTHONPATH': os.pathsep.join(pp)}, timeout=60)
        row['module_imports'] = imp.returncode == 0
        imp_lines = import_only_lines(dotted, pp, str(mfile), f'{k}_imp') if row['module_imports'] else set()
        body_changed = changed - imp_lines
        row['changed_body_lines'] = len(body_changed)
        res = run_pytest(dst, pp, FLAKY.get(repo, []), f'{k}_suite', cov_file=str(mfile))
        nb, lost = diff(pristine_suite[repo], res)
        row['o2'] = 'fail' if (nb or lost) else 'pass'
        row['o2_new_failures'], row['o2_lost'] = len(nb), len(lost)
        row['o2_first'] = [res['msgs'].get(t, '') for t in nb[:2]]
        row['o2_reaches'] = bool(body_changed & res['executed']) if row['module_imports'] else None
        row['o2_reached_lines'] = sorted(body_changed & res['executed'])[:50]
        if row['has_test']:
            v, g = gen_test(dotted, r['test_code'], pp, f'{k}_gen', str(mfile))
            row['o0'] = v
            row['o0_reaches'] = bool(body_changed & g['executed']) if row['module_imports'] else None
            row['o0_reached_lines'] = sorted(body_changed & g['executed'])[:50]
        # same mutants for both oracles, only where both pass on the artifact
        if row.get('o0') == 'pass':
            muts = mutants_on_lines(cand, changed)
            row['n_mutants'] = len(muts)
            k0 = k2 = 0
            for mi, msrc in enumerate(muts):
                mfile.write_text(msrc, encoding='utf-8')
                v, _ = gen_test(dotted, r['test_code'], pp, f'{k}_m{mi}_gen', None)
                k0 += v != 'pass'
                if row['o2'] == 'pass':
                    mres = run_pytest(dst, pp, FLAKY.get(repo, []), f'{k}_m{mi}_suite')
                    nb, lost = diff(pristine_suite[repo], mres)
                    k2 += bool(nb or lost)
            row['o0_kills'] = k0
            row['o2_kills'] = k2 if row['o2'] == 'pass' else None
    finally:
        subprocess.run(['git', '-C', str(dst), 'checkout', '--', rel], check=True, capture_output=True)
    print(f"[{k:2d}] {repo:14s} {rel[-34:]:34s} chg={row['changed_lines']:3d} imp={row.get('module_imports')} "
          f"O2={row.get('o2')} reach2={row.get('o2_reaches')} O0={row.get('o0')} reach0={row.get('o0_reaches')} "
          f"O0prist={row.get('o0_on_pristine')} muts={row.get('n_mutants')} k0={row.get('o0_kills')} k2={row.get('o2_kills')}",
          flush=True)
    results.append(row)

OUT = HERE / ('same_artifact_results.json' if not ONLY else f"same_artifact_results_{'_'.join(sorted(ONLY))}.json")
json.dump({'python': sys.version, 'pristine': {k: {kk: (sorted(vv) if isinstance(vv, set) else vv)
           for kk, vv in v.items() if kk not in ('outcomes', 'msgs', 'executed')} for k, v in pristine_suite.items()},
           'rows': results}, open(OUT, 'w'), indent=1)
print('->', OUT)
