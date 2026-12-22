"""Positive controls for the proposed acceptance policy (offline, no model, no pipeline).

The retrospective evaluation (policy_replay.py) shows what the policy blocks among the
pipeline's acceptances, not what it costs on valid refactorings. Here the policy judges
refactorings that preserve behaviour by construction, made by a refactoring engine (rope) on
the same targets as the 23 rebuilt candidates: the function that the candidate edited (the
one holding the smell line, or else the longest function among the definitions it replaces).

Two refactorings per target, when the engine can apply them:
  rename   Rename Variable: one local variable of the function, renamed by rope. Verified
           formally: mapping the new name back must give the original syntax tree, and the
           function must not use locals(), vars(), eval, exec, globals, or frame inspection.
  extract  Extract Method: the largest block of consecutive statements in the function that
           contains no return, yield, await, break, continue, global, or nonlocal and that rope
           accepts, moved into a new function or method that the original calls. Not verified
           formally; every resulting diff is listed in positive_controls_results.json and any
           policy rejection is inspected (adjudication in the supplement).

Each control is normalised by the syntax-tree round trip used for the candidates and judged
like them on its module, against the round-tripped original: the complete suite
(differential; reach = it executes a changed line beyond import) and the kept
characterisation tests of that candidate (charac_counts.json; the last file, with the tests
that failed on the original deselected; reach as for the suite). The policy of
policy_replay.py then decides: a check that passes on one version and fails on the other
rejects; otherwise a check that passes on both and reaches the change accepts; otherwise refer.

Usage: SA_WORK=<dir> python positive_controls.py      -> positive_controls_results.json
"""
import os, sys
from pathlib import Path

os.environ.setdefault('CHARAC_GATEWAY', 'unused')       # the charac library reads it; no model call here
HERE = Path(__file__).resolve().parent
src_text = (HERE / 'charac.py').read_text(encoding='utf-8')
lib = src_text[:src_text.index('rows = []\nclones = {}')]
argv = sys.argv; sys.argv = [argv[0]]
exec(compile(lib, 'charac_lib', 'exec'))   # run_pytest, run_tests, build_candidate, changed_line_set, ...
sys.argv = argv
HERE = Path(__file__).resolve().parent

from rope.base.project import Project
from rope.base import libutils
from rope.refactor.rename import Rename
from rope.refactor.extract import ExtractMethod

SUITE_TIMEOUT = int(os.environ.get('PC_TIMEOUT', 180))
DRY = os.environ.get('PC_DRY') == '1'     # only build the controls
CH = {r['k']: r for r in json.load(open(HERE / 'charac_counts.json'))}
INTROSPECTION = {'locals', 'vars', 'eval', 'exec', 'globals', '_getframe', 'currentframe', 'getframeinfo'}
FLOW = (ast.Return, ast.Yield, ast.YieldFrom, ast.Await, ast.Break, ast.Continue, ast.Global, ast.Nonlocal)


def clone(repo):
    dst = WORK / f'clone_{repo}'
    if not dst.exists():
        local = PROJ / ('.full_mas_work' if manifest[repo]['group'] == 'pilot' else '.dataset_work') / repo
        subprocess.run(['git', 'clone', '--quiet', '--no-hardlinks', str(local) if local.exists()
                        else manifest[repo]['url'], str(dst)], check=True, capture_output=True)
        subprocess.run(['git', '-C', str(dst), 'checkout', '--quiet', manifest[repo]['pinned_sha']], check=True,
                       capture_output=True)
    subprocess.run(['git', '-C', str(dst), 'checkout', '--', '.'], check=True, capture_output=True)
    return dst


def functions(tree):
    """(qualname, node) for every function, methods as Class.method."""
    out = []
    def walk(body, prefix):
        for n in body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append((prefix + n.name, n))
                walk(n.body, prefix + n.name + '.')
            elif isinstance(n, ast.ClassDef):
                walk(n.body, prefix + n.name + '.')
    walk(tree.body, '')
    return out


def target_function(src, line, replaced):
    """The function the candidate edited: innermost one holding the smell line inside the
    replaced definitions, else the longest function among them."""
    fs = [(q, n) for q, n in functions(ast.parse(src)) if q.split('.')[0] in replaced]
    holding = [(q, n) for q, n in fs if n.lineno <= line <= n.end_lineno]
    if holding:
        return min(holding, key=lambda x: x[1].end_lineno - x[1].lineno)[0]
    return max(fs, key=lambda x: x[1].end_lineno - x[1].lineno)[0] if fs else None


def find(tree, qual):
    return next((n for q, n in functions(tree) if q == qual), None)


def offset(src, lineno, col):
    lines = src.splitlines(keepends=True)
    # ast columns are UTF-8 byte offsets; rope offsets are character offsets
    return sum(len(l) for l in lines[:lineno - 1]) + len(lines[lineno - 1].encode('utf-8')[:col].decode('utf-8'))


def rope_apply(src, make):
    d = Path(tempfile.mkdtemp(prefix='rope_', dir=WORK))
    try:
        f = d / 'mod.py'
        f.write_text(src, encoding='utf-8')
        proj = Project(str(d), ropefolder=None)
        try:
            proj.do(make(proj, libutils.path_to_resource(proj, str(f))))
        finally:
            proj.close()
        return f.read_text(encoding='utf-8')
    finally:
        shutil.rmtree(d, ignore_errors=True)


def introspects(fn):
    for n in ast.walk(fn):
        if isinstance(n, ast.Name) and n.id in INTROSPECTION or isinstance(n, ast.Attribute) and n.attr in INTROSPECTION:
            return True
    return False


def own_nodes(fn):
    """Nodes of fn outside nested functions, classes, lambdas, and comprehensions."""
    stack = list(fn.body)
    while stack:
        n = stack.pop()
        yield n
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda,
                          ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            continue
        stack.extend(ast.iter_child_nodes(n))


class Back(ast.NodeTransformer):
    def __init__(self, new, old):
        self.new, self.old = new, old

    def visit_Name(self, n):
        if n.id == self.new:
            n.id = self.old
        return n


def control_rename(base, qual):
    tree = ast.parse(base)
    fn = find(tree, qual)
    if introspects(fn):
        return None, 'function uses introspection'
    params = {a.arg for a in ast.walk(fn.args) if isinstance(a, ast.arg)}
    stores = [n for n in own_nodes(fn) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)
              and n.id not in params]
    for n in sorted(stores, key=lambda n: (n.lineno, n.col_offset)):
        new = f'{n.id}_value'
        if re.search(r'\b' + re.escape(new) + r'\b', base):
            continue
        try:
            out = rope_apply(base, lambda p, r: Rename(p, r, offset(base, n.lineno, n.col_offset)).get_changes(new))
            t2 = ast.parse(out)
        except Exception as ex:  # noqa: BLE001  (rope refuses: try the next variable)
            if os.environ.get('PC_DEBUG'): print('  rope rename refused', n.id, repr(ex)[:200])
            continue
        f2 = find(t2, qual)
        if f2 is None:
            continue
        renamed = new in {x.id for x in ast.walk(f2) if isinstance(x, ast.Name)}
        back = ast.dump(Back(new, n.id).visit(f2))
        if back != ast.dump(fn) or not renamed:
            if os.environ.get('PC_DEBUG'): print('  not a pure renaming', n.id)
            continue                                   # not a pure alpha-renaming of this function
        # the rest of the module must be untouched
        t2b = ast.parse(out)
        for x in ast.walk(t2b):
            if isinstance(x, ast.Name) and x.id == new:
                x.id = n.id
        if ast.dump(t2b) != ast.dump(ast.parse(base)):
            continue
        return out, f'{n.id} -> {new}'
    return None, 'no local variable rope could rename'


def control_extract(base, qual):
    tree = ast.parse(base)
    fn = find(tree, qual)
    if introspects(fn):
        return None, 'function uses introspection'
    blocks = []
    def collect(body, depth):
        stmts = [s for s in body if not (isinstance(s, ast.Expr) and isinstance(getattr(s, 'value', None), ast.Constant)
                                         and isinstance(s.value.value, str))]
        for i in range(len(stmts)):
            for j in range(i + 1, len(stmts) + 1):
                sl = stmts[i:j]
                if depth == 0 and len(sl) == len(stmts):
                    continue                           # not the whole body: that would only wrap it
                if any(isinstance(x, FLOW) for s in sl for x in ast.walk(s)):
                    continue
                if any(isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) for s in sl for x in ast.walk(s)):
                    continue
                blocks.append((sl[-1].end_lineno - sl[0].lineno + 1, -depth, sl[0], sl[-1]))
        for s in body:
            for field in ('body', 'orelse', 'finalbody'):
                sub = getattr(s, field, None)
                if isinstance(sub, list) and sub and isinstance(sub[0], ast.stmt) and not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    collect(sub, depth + 1)
            for h in getattr(s, 'handlers', []) or []:
                collect(h.body, depth + 1)
    collect(fn.body, 0)
    name = '_extracted_' + qual.split('.')[-1].strip('_')
    if re.search(r'\b' + re.escape(name) + r'\b', base):
        return None, 'name clash'
    for size, _, a, b in sorted(blocks, key=lambda x: (-x[0], x[1]))[:40]:
        start = offset(base, a.lineno, a.col_offset)
        end = offset(base, b.end_lineno, b.end_col_offset)
        try:
            out = rope_apply(base, lambda p, r: ExtractMethod(p, r, start, end).get_changes(name))
            ast.parse(out)
        except Exception:  # noqa: BLE001  (rope refuses this block: try the next one)
            continue
        if out != base:
            return out, f'lines {a.lineno}-{b.end_lineno} ({size} lines) -> {name}'
    return None, 'no block rope could extract'


rows = []
targets_seen = {}
for sa in SA['rows']:
    if sa.get('artifact') != 'built':
        continue
    k, repo, rel, dotted = sa['k'], sa['repo'], sa['rel'], sa['dotted']
    dst = clone(repo)
    pp = [str(dst), str(dst / 'src')]
    mfile = dst / rel
    src = mfile.read_text(encoding='utf-8')
    base = ast.unparse(ast.parse(src))
    replaced = set(O2ROWS[k]['replaced_top'])
    qual = target_function(src, sa['line'], replaced)
    if qual is None:
        rows.append({'k': k, 'repo': repo, 'target': None, 'reason': 'no function among the replaced definitions'})
        print(k, repo, 'no function', flush=True)
        continue
    key = (repo, rel, qual)
    dup = targets_seen.get(key)
    targets_seen.setdefault(key, k)

    def on(text, fn):
        mfile.write_text(text, encoding='utf-8')
        try:
            return fn()
        finally:
            subprocess.run(['git', '-C', str(dst), 'checkout', '--', rel], check=True, capture_output=True)

    base_suite = None if DRY else on(base, lambda: run_pytest(dst, pp, FLAKY.get(repo, []), f'pc{k}_base', timeout=SUITE_TIMEOUT))
    c = CH.get(k) or {}
    char_file = None
    if c.get('kept') and not DRY:
        char_file = (HERE / 'charac_tests' / f'k{k}_{repo}_a{c["attempts"]}.py').read_text(encoding='utf-8')
        deselect = [n for n in (junit_id_to_nodeid(t) for t in c['dropped_ids']) if n]
        base_char = on(base, lambda: run_tests(char_file, pp, f'pc{k}_cbase', deselect=deselect))
    for kind, make in (('rename', control_rename), ('extract', control_extract)):
        row = {'k': k, 'repo': repo, 'rel': rel, 'target': qual, 'kind': kind, 'duplicate_of': dup}
        out, how = make(base, qual)
        row['how'] = how
        if out is None:
            row['control'] = 'not applicable'
            rows.append(row); print(k, repo, qual, kind, 'n/a:', how, flush=True)
            continue
        ctrl = ast.unparse(ast.parse(out))
        changed = changed_line_set(base, ctrl)
        row['changed_lines'] = len(changed)
        row['diff'] = ''.join(difflib.unified_diff(base.splitlines(True), ctrl.splitlines(True), 'original', kind, n=1))[:6000]
        if DRY:
            rows.append(row); print(k, repo, qual, kind, how, '| changed', len(changed), flush=True)
            continue

        def judge():
            imp = subprocess.run([PY, '-c', f'import {dotted}'], cwd=dst, capture_output=True, text=True,
                                 env={**os.environ, 'PYTHONPATH': os.pathsep.join(pp)}, timeout=60)
            res = {'imports': imp.returncode == 0}
            imp_lines = import_only_lines(dotted, pp, str(mfile), f'pc{k}{kind}_imp') if res['imports'] else set()
            body = changed - imp_lines
            s = run_pytest(dst, pp, FLAKY.get(repo, []), f'pc{k}{kind}_suite', cov_file=str(mfile), timeout=SUITE_TIMEOUT)
            nb, lost = diff(base_suite, s)
            res['suite'] = 'timeout' if s['status'] == 'timeout' else ('fail' if (nb or lost) else 'pass')
            res['suite_new_failures'] = nb[:5]
            res['suite_lost'] = lost[:5]
            res['suite_reaches'] = bool(body & s['executed'])
            if char_file:
                r = run_tests(char_file, pp, f'pc{k}{kind}_char', deselect=deselect, cov_file=str(mfile))
                res['char_outcomes'] = r['outcomes']
                res['char_reaches'] = bool(body & r['executed'])
            return res
        res = on(ctrl, judge)
        row.update({kk: v for kk, v in res.items() if kk != 'char_outcomes'})
        checks = {'O2': ('pass', res['suite'] if res['suite'] in ('pass', 'fail') else 'unknown', res['suite_reaches'])}
        if char_file:
            kept = c['kept_ids']
            ob, oc = base_char['outcomes'], res['char_outcomes']
            def verdict(o):
                if not o or any(t not in o for t in kept):
                    return 'fail' if o else 'unknown'
                return 'fail' if any(o[t] in BAD for t in kept) else ('pass' if any(o[t] == 'passed' for t in kept) else 'unknown')
            vb, vc = verdict(ob), verdict(oc)
            row['char_on_original'], row['char_on_control'] = vb, vc
            row['char_failing_on_control'] = [t for t in kept if oc.get(t) in BAD or t not in oc][:10]
            row['char_failing_on_original'] = [t for t in kept if ob.get(t) in BAD or t not in ob][:10]
            checks['O0orig'] = (vb, vc, res['char_reaches'])

        def decide(names):
            cl = []
            for n in names:
                if n not in checks:
                    continue
                a, b, reach = checks[n]
                cls = 'support' if a == b == 'pass' else 'change' if {a, b} == {'pass', 'fail'} else 'none'
                cl.append((cls, reach))
            if any(x == 'change' for x, _ in cl):
                return 'reject'
            if any(x == 'support' and r for x, r in cl):
                return 'accept'
            return 'refer'
        row['policy_O2'] = decide(['O2'])
        row['policy_O2_O0orig'] = decide(['O2', 'O0orig'])
        rows.append(row)
        print(k, repo, qual, kind, how, '| changed', len(changed), '| suite', res['suite'], 'reach', res['suite_reaches'],
              '| char', row.get('char_on_original'), '->', row.get('char_on_control'), 'reach', res.get('char_reaches'),
              '| policy', row['policy_O2'], row['policy_O2_O0orig'], flush=True)

summary = {}
uniq = [r for r in rows if r.get('control') != 'not applicable' and r.get('target') and not r.get('duplicate_of')]
for kind in ('rename', 'extract', 'all'):
    sel = [r for r in uniq if kind == 'all' or r['kind'] == kind]
    summary[kind] = {'controls': len(sel),
                     **{f'{p}_{d}': sum(r[p] == d for r in sel) for p in ('policy_O2', 'policy_O2_O0orig')
                        for d in ('accept', 'reject', 'refer')}}
print(json.dumps(summary, indent=1))
if DRY:
    sys.exit(0)
json.dump({'python': sys.version, 'rope': __import__('rope').VERSION, 'summary': summary, 'rows': rows},
          open(HERE / 'positive_controls_results.json', 'w'), indent=1)
print('-> positive_controls_results.json')
