"""Positive controls closer to the edits LLMs make, and reach per changed function (offline, no model).

Extends ../positive_controls.py, whose functions
(target selection, rope wrappers, Rename Variable, Extract Method) are executed from its source
unchanged. Same targets (the function each of the 23 rebuilt candidates edited), same
normalisation (syntax-tree round trip), same checks (complete suite, differential; the kept
characterisation tests of that candidate, from the characterisation run, with the tests that
failed on the original deselected), same decision rule. Four further refactoring kinds, each
behaviour-preserving by construction under the guards listed:

  helper     Extract Function to MODULE level (rope ExtractMethod, global_=True): the block that
             Extract Method would take becomes a module-level helper that the target calls
             (helper extraction). Guards: no zero-argument super(), __class__, or name-mangled
             __private names in the block; rope must accept it. Every diff is read.
  methobj    Replace Function with Method Object (rope MethodObject): the body moves into
             __call__ of a new module-level class that the target instantiates and calls
             (reorganisation). Guards: as for helper, for the whole function; not __new__ or an
             implicit class method; not decorated with staticmethod/classmethod. Every diff is read.
  decorator  Decorator syntax to explicit call (AST): `@d1 @d2 def f` becomes `def f` followed by
             `f = d1(d2(f))` in the same body. Python's reference defines the decorated form as
             this application (the only difference is that the undecorated function is briefly
             bound to the name). Guards: the target has decorators; none mentions the target's own
             name; each decorator expression is a name, an attribute of a name, or a call whose
             arguments are constants or names (moving its evaluation after the def has no effect).
  param      Introduce Parameter (interface change, AST): the first int, float, or string literal
             of the body (not a docstring, f-string part, or operand of `is`) becomes a new
             keyword-only parameter `_introduced_default` whose default is that literal. Every call
             that was valid binds it to the same value. Guards: the name is unused in the module;
             the function does not introspect itself (locals, vars, frames, ...).

Reach per changed function: for every control (and for both reach variants), the changed lines
beyond import are mapped to the innermost function holding them in the control module. The
policy as published accepts when a check that passes on both versions executes ONE changed line
beyond import; the stricter variant accepts only when the checks that pass on both versions
together execute at least one such line in EACH changed function. Rejections are unaffected.

Coverage: the replay library's coverage readers are replaced by covfix.py (lines of the target
file only; see there why).

Usage: SA_WORK=<dir> [PC_TIMEOUT=120] python positive_controls_v2.py   -> positive_controls_v2_results.json
"""
import os, sys
from pathlib import Path

OUT_HERE = Path(__file__).resolve().parent
SA_DIR = OUT_HERE.parent
os.environ.setdefault('CHARAC_GATEWAY', 'unused')
os.environ.setdefault('PC_TIMEOUT', '120')
pc_src = (SA_DIR / 'positive_controls.py').read_text(encoding='utf-8')
LIB = pc_src[:pc_src.index('rows = []\ntargets_seen = {}')]
G = {'__file__': str(SA_DIR / 'positive_controls.py'), '__name__': 'positive_controls_lib'}
argv = sys.argv; sys.argv = [argv[0]]
exec(compile(LIB, str(SA_DIR / 'positive_controls.py'), 'exec'), G)
sys.argv = argv
sys.path.insert(0, str(OUT_HERE))
import covfix                                   # coverage lines from the target file only
covfix.apply(G)
globals().update({k: v for k, v in G.items() if not k.startswith('__')})
from rope.refactor.method_object import MethodObject

NEW_PARAM = '_introduced_default'
MODULE_LEVEL = '<module or class level>'      # not a function: no per-function reach required
IMPLICIT_CLASS = {'__new__', '__init_subclass__', '__class_getitem__'}


def unsafe_to_move(nodes):
    """Constructs whose meaning changes when code leaves its class: super(), __class__, mangling."""
    for s in nodes:
        for x in ast.walk(s):
            if isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id == 'super' and not x.args:
                return 'zero-argument super()'
            if isinstance(x, ast.Name) and x.id == '__class__':
                return '__class__'
            name = x.attr if isinstance(x, ast.Attribute) else x.id if isinstance(x, ast.Name) else None
            if name and name.startswith('__') and not name.endswith('__'):
                return 'name-mangled ' + name
    return None


def control_helper(base, qual):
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
                    continue
                if any(isinstance(x, FLOW) for s in sl for x in ast.walk(s)):
                    continue
                if any(isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) for s in sl for x in ast.walk(s)):
                    continue
                if unsafe_to_move(sl):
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
    name = '_helper_' + qual.split('.')[-1].strip('_')
    if re.search(r'\b' + re.escape(name) + r'\b', base):
        return None, 'name clash'
    for size, _, a, b in sorted(blocks, key=lambda x: (-x[0], x[1]))[:40]:
        start = offset(base, a.lineno, a.col_offset)
        end = offset(base, b.end_lineno, b.end_col_offset)
        try:
            out = rope_apply(base, lambda p, r: ExtractMethod(p, r, start, end).get_changes(name, global_=True))
            ast.parse(out)
        except Exception:  # noqa: BLE001  (rope refuses this block: try the next one)
            continue
        if out != base:
            return out, f'lines {a.lineno}-{b.end_lineno} ({size} lines) -> module-level {name}'
    return None, 'no block rope could extract to module level'


def control_methobj(base, qual):
    tree = ast.parse(base)
    fn = find(tree, qual)
    short = qual.split('.')[-1]
    if introspects(fn):
        return None, 'function uses introspection'
    if short in IMPLICIT_CLASS:
        return None, 'implicit static or class method'
    if any(isinstance(d, ast.Name) and d.id in ('staticmethod', 'classmethod') for d in fn.decorator_list):
        return None, 'static or class method'
    why = unsafe_to_move(fn.body)
    if why:
        return None, why
    cls = '_' + ''.join(p[:1].upper() + p[1:] for p in short.strip('_').split('_')) + 'Object'
    if re.search(r'\b' + re.escape(cls) + r'\b', base):
        return None, 'name clash'
    lines = base.splitlines(keepends=True)
    line = lines[fn.lineno - 1]
    col = line.index('def ') + 4 if 'def ' in line else None
    if col is None:
        return None, 'no def line'
    try:
        out = rope_apply(base, lambda p, r: MethodObject(p, r, offset(base, fn.lineno, col)).get_changes(cls))
        ast.parse(out)
    except Exception as ex:  # noqa: BLE001
        return None, f'rope refused: {type(ex).__name__}'
    return (out, f'{qual} -> {cls}.__call__') if out != base else (None, 'no change')


def simple_decorator(d):
    if isinstance(d, ast.Name):
        return True
    if isinstance(d, ast.Attribute):
        return isinstance(d.value, ast.Name)
    if isinstance(d, ast.Call):
        args = list(d.args) + [k.value for k in d.keywords]
        return simple_decorator(d.func) and all(isinstance(a, (ast.Constant, ast.Name, ast.Attribute)) for a in args)
    return False


def parent_body(tree, fn):
    for n in ast.walk(tree):
        for field in ('body', 'orelse', 'finalbody'):
            b = getattr(n, field, None)
            if isinstance(b, list) and fn in b:
                return b
    return None


def control_decorator(base, qual):
    tree = ast.parse(base)
    fn = find(tree, qual)
    if not fn.decorator_list:
        return None, 'no decorator'
    for d in fn.decorator_list:
        if any(isinstance(x, ast.Name) and x.id == fn.name for x in ast.walk(d)):
            return None, 'decorator mentions the function'
        if not simple_decorator(d):
            return None, 'decorator expression with possible side effects'
    body = parent_body(tree, fn)
    expr = ast.Name(fn.name, ast.Load())
    for d in reversed(fn.decorator_list):
        expr = ast.Call(func=d, args=[expr], keywords=[])
    names = [ast.unparse(d) for d in fn.decorator_list]
    fn.decorator_list = []
    body.insert(body.index(fn) + 1, ast.Assign(targets=[ast.Name(fn.name, ast.Store())], value=expr, lineno=0))
    out = ast.unparse(ast.fix_missing_locations(tree))
    return out, f"@{', @'.join(names)} -> {fn.name} = {ast.unparse(expr)}"


def control_param(base, qual):
    tree = ast.parse(base)
    fn = find(tree, qual)
    if introspects(fn):
        return None, 'function uses introspection'
    if re.search(r'\b' + NEW_PARAM + r'\b', base):
        return None, 'name clash'
    banned = set()
    for n in ast.walk(fn):
        if isinstance(n, ast.JoinedStr):
            banned.update(id(x) for x in ast.walk(n))
        if isinstance(n, ast.Compare) and any(isinstance(o, (ast.Is, ast.IsNot)) for o in n.ops):
            banned.update(id(x) for x in [n.left] + n.comparators)
        if isinstance(n, ast.match_case):
            banned.update(id(x) for x in ast.walk(n.pattern))
    body = fn.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        banned.add(id(body[0].value))
    lits = [n for n in own_nodes(fn) if isinstance(n, ast.Constant) and id(n) not in banned
            and type(n.value) in (int, float, str) and not isinstance(n.value, bool)]
    if not lits:
        return None, 'no literal in the body'
    lit = min(lits, key=lambda n: (n.lineno, n.col_offset))

    class Swap(ast.NodeTransformer):
        def visit_Constant(self, n):
            return ast.copy_location(ast.Name(NEW_PARAM, ast.Load()), n) if n is lit else n
    value = lit.value
    Swap().visit(fn)
    fn.args.kwonlyargs.append(ast.arg(NEW_PARAM))
    fn.args.kw_defaults.append(ast.Constant(value))
    out = ast.unparse(ast.fix_missing_locations(tree))
    return out, f'literal {value!r} (line {lit.lineno}) -> keyword-only {NEW_PARAM}={value!r}'


def function_spans(src):
    """(start, end, qualname) of every function in src, innermost resolvable by span length."""
    return [(n.lineno, n.end_lineno, q) for q, n in functions(ast.parse(src))]


def owner(spans, line):
    hold = [s for s in spans if s[0] <= line <= s[1]]
    return min(hold, key=lambda s: s[1] - s[0])[2] if hold else None


# Controls that are NOT behaviour-preserving, identified by reading every diff of the dry run
# (PC_DRY=1), before any check ran. They are judged like the others and reported separately.
DEFECTIVE = {
    ('extract', 54): 'rope moved the body of Box.__new__, an implicit static method, into an instance method '
                     'and shifted its arguments (already reported in positive_controls.py)',
    ('helper', 56): 'rope copied @classmethod onto the module-level helper, which is then not callable',
    ('methobj', 17): 'rope dropped the keyword-only parameter maxlen from the method object',
    ('methobj', 75): 'rope dropped the keyword-only parameters msg, required, and discriminant',
}

KINDS = (('rename', control_rename), ('extract', control_extract), ('helper', control_helper),
         ('methobj', control_methobj), ('decorator', control_decorator), ('param', control_param))
ONLY_KINDS = set(os.environ.get('PC_KINDS', '').split(',')) - {''}
DRY = os.environ.get('PC_DRY') == '1'
rows, targets_seen = [], {}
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
        print(k, repo, 'no function', flush=True)
        continue
    key = (repo, rel, qual)
    if key in targets_seen:
        print(k, repo, qual, 'duplicate of', targets_seen[key], flush=True)
        continue
    targets_seen[key] = k

    def on(text, fn):
        mfile.write_text(text, encoding='utf-8')
        try:
            return fn()
        finally:
            subprocess.run(['git', '-C', str(dst), 'checkout', '--', rel], check=True, capture_output=True)

    made = []
    for kind, make in KINDS:
        if ONLY_KINDS and kind not in ONLY_KINDS:
            continue
        try:
            out, how = make(base, qual)
        except Exception as ex:  # noqa: BLE001  (a transformation that fails is not applicable)
            out, how = None, f'error: {type(ex).__name__}: {ex}'[:200]
        if out is None:
            rows.append({'k': k, 'repo': repo, 'target': qual, 'kind': kind, 'control': 'not applicable', 'how': how})
            print(k, repo, qual, kind, 'n/a:', how, flush=True)
            continue
        made.append((kind, ast.unparse(ast.parse(out)), how))
    if not made:
        continue
    if not DRY:
        base_suite = on(base, lambda: run_pytest(dst, pp, FLAKY.get(repo, []), f'v2pc{k}_base', timeout=SUITE_TIMEOUT))
    c = CH.get(k) or {}
    char_file = None
    if c.get('kept') and not DRY:
        char_file = (SA_DIR / 'charac_tests' / f'k{k}_{repo}_a{c["attempts"]}.py').read_text(encoding='utf-8')
        deselect = [n for n in (junit_id_to_nodeid(t) for t in c['dropped_ids']) if n]
        base_char = on(base, lambda: run_tests(char_file, pp, f'v2pc{k}_cbase', deselect=deselect))
    for kind, ctrl, how in made:
        changed = changed_line_set(base, ctrl)
        spans = function_spans(ctrl)
        row = {'k': k, 'repo': repo, 'rel': rel, 'target': qual, 'kind': kind, 'how': how,
               'defective': DEFECTIVE.get((kind, k)), 'changed_lines': len(changed),
               'diff': ''.join(difflib.unified_diff(base.splitlines(True), ctrl.splitlines(True), 'original', kind, n=1))[:8000]}
        if DRY:
            rows.append(row); print(k, repo, qual, kind, how, '| changed', len(changed), flush=True)
            continue

        def judge():
            imp = subprocess.run([PY, '-c', f'import {dotted}'], cwd=dst, capture_output=True, text=True,
                                 env={**os.environ, 'PYTHONPATH': os.pathsep.join(pp)}, timeout=60)
            res = {'imports': imp.returncode == 0}
            imp_lines = import_only_lines(dotted, pp, str(mfile), f'v2pc{k}{kind}_imp') if res['imports'] else set()
            body = changed - imp_lines
            res['body_lines'] = sorted(body)
            s = run_pytest(dst, pp, FLAKY.get(repo, []), f'v2pc{k}{kind}_suite', cov_file=str(mfile), timeout=SUITE_TIMEOUT)
            nb, lost = diff(base_suite, s)
            res['suite'] = 'timeout' if s['status'] == 'timeout' else ('fail' if (nb or lost) else 'pass')
            res['suite_new_failures'] = nb[:5]
            res['suite_lost'] = lost[:5]
            res['suite_reached'] = sorted(body & s['executed'])
            if char_file:
                r = run_tests(char_file, pp, f'v2pc{k}{kind}_char', deselect=deselect, cov_file=str(mfile))
                res['char_outcomes'] = r['outcomes']
                res['char_reached'] = sorted(body & r['executed'])
            return res
        res = on(ctrl, judge)
        row.update({kk: v for kk, v in res.items() if kk != 'char_outcomes'})
        checks = {'O2': ('pass', res['suite'] if res['suite'] in ('pass', 'fail') else 'unknown', set(res['suite_reached']))}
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
            checks['O0orig'] = (vb, vc, set(res['char_reached']))
        fn_body = {}
        for ln in res['body_lines']:
            fn_body.setdefault(owner(spans, ln) or MODULE_LEVEL, set()).add(ln)
        row['changed_functions'] = {f: sorted(v) for f, v in fn_body.items()}

        def decide(names, per_function=False):
            cl = []
            for n in names:
                if n not in checks:
                    continue
                a, b, reached = checks[n]
                cls = 'support' if a == b == 'pass' else 'change' if {a, b} == {'pass', 'fail'} else 'none'
                cl.append((cls, reached))
            if any(x == 'change' for x, _ in cl):
                return 'reject'
            support = set().union(*[r for x, r in cl if x == 'support']) if any(x == 'support' for x, _ in cl) else set()
            if not support:
                return 'refer'
            if not per_function:
                return 'accept'
            return 'accept' if all(v & support for f, v in fn_body.items() if f != MODULE_LEVEL) else 'refer'
        row['policy_O2'] = decide(['O2'])
        row['policy_O2_O0orig'] = decide(['O2', 'O0orig'])
        row['policy_O2_O0orig_each_function'] = decide(['O2', 'O0orig'], per_function=True)
        rows.append(row)
        print(k, repo, qual, kind, how[:70], '| suite', res['suite'], len(res['suite_reached']),
              '| char', row.get('char_on_original'), '->', row.get('char_on_control'), len(res.get('char_reached', [])),
              '| fns', len(fn_body), '| policy', row['policy_O2'], row['policy_O2_O0orig'],
              row['policy_O2_O0orig_each_function'], flush=True)

summary = {}
made_rows = [r for r in rows if r.get('control') != 'not applicable']
for kind in [k for k, _ in KINDS] + ['all', 'defective']:
    if kind == 'defective':
        sel = [r for r in made_rows if r.get('defective')]
    else:
        sel = [r for r in made_rows if (kind == 'all' or r['kind'] == kind) and not r.get('defective')]
    summary[kind] = {'controls': len(sel)}
    if not DRY:
        for p in ('policy_O2', 'policy_O2_O0orig', 'policy_O2_O0orig_each_function'):
            for d in ('accept', 'reject', 'refer'):
                summary[kind][f'{p}_{d}'] = sum(r[p] == d for r in sel)
print(json.dumps(summary, indent=1))
json.dump({'python': sys.version, 'rope': __import__('rope').VERSION, 'dry': DRY, 'summary': summary, 'rows': rows},
          open(OUT_HERE / ('positive_controls_v2_dry.json' if DRY else 'positive_controls_v2_results.json'), 'w'), indent=1)
print('->', 'positive_controls_v2' + ('_dry' if DRY else '_results') + '.json')
