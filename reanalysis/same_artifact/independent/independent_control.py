"""Controlled comparison on candidates that no acceptance process selected (needs the model).

Runs ../provenance_control.py UNCHANGED (its source is executed with three inputs replaced):
the candidate list (selected Ungated (matched) candidates instead of the 23 accepted ones),
the definitions shown to the model, and the output directory (this one). Model, settings,
seed 7, prompt, feedback, budget, normalisation, filtering, and the runs on both versions are
those of the comparison in the paper.

Selection (fixed before any model call): rebuilt candidates whose module imports, whose
round trip reproduces the pristine suite outcome, and whose complete-suite verdict is known;
targets that coincide with one of the 23 rebuilt accepted candidates (same file and replaced
definition) are excluded; then, in a seeded shuffle per repository (random.Random('7-<repo>')),
at most two suite rejections and one suite acceptance per repository (MAX_PER_REPO).
When a method is replaced, the model sees its whole class, as in charac.py.

Usage: python independent_control.py select                  -> selection.json (no model call)
       CHARAC_GATEWAY=<ollama url> SA_WORK=<dir> python independent_control.py original|patched [repo,...]
"""
import ast, csv, json, os, random, subprocess, sys, tempfile
from pathlib import Path
from textwrap import dedent

HERE = Path(__file__).resolve().parent
SA_DIR = HERE.parent
DATA = Path(os.environ.get('IND_DATA', HERE))   # another candidate source: its own directory
MAX_PER_REPO = {'fail': 2, 'pass': 1}    # suite rejections and suite acceptances per repository
rows = [r for f in sorted(DATA.glob('independent_results*.json')) for r in json.load(open(f))['rows']
        if r.get('artifact') == 'built' and r.get('module_imports') and r.get('o2') in ('pass', 'fail')]
cands = json.load(open(next(f for f in (DATA / 'candidates.json', DATA / 'ungated_candidates.json') if f.exists()), encoding='utf-8'))
accepted = [r for r in json.load(open(SA_DIR / 'same_artifact_results.json'))['rows'] if r.get('artifact') == 'built']
REPL = {r['k']: r for r in json.load(open(SA_DIR / 'replaced_definitions.json'))}
acc_defs = {(r['repo'], r['rel'], d) for r in accepted for d in REPL[r['k']]['replaced_top']}


def pristine(repo, rel):
    """The module at the pinned commit (manifest.csv), read from the local clone or the manifest URL."""
    m = {r['name']: r for r in csv.DictReader(open(SA_DIR.parents[1] / 'manifest.csv', encoding='utf-8'))}[repo]
    proj = Path(os.environ.get('MAS_PROJECT_ROOT', SA_DIR.parents[4]))
    local = proj / ('.full_mas_work' if m['group'] == 'pilot' else '.dataset_work') / repo
    if not local.exists():
        local = Path(tempfile.mkdtemp()) / repo
        subprocess.run(['git', 'clone', '--quiet', m['url'], str(local)], check=True)
    return subprocess.run(['git', '-C', str(local), 'show', f"{m['pinned_sha']}:{rel}"], check=True,
                          capture_output=True, text=True).stdout


def replaced_names(src, patch_src, line):
    """Top-level definitions the candidate replaces, plus the class of a replaced method."""
    mtree = ast.parse(src)
    try:
        ptree = ast.parse(dedent(patch_src))
    except SyntaxError:
        lines = patch_src.splitlines(); i = 0
        while i < len(lines) and (not lines[i].strip() or lines[i].startswith(('import ', 'from ', '#'))):
            i += 1
        ptree = ast.parse(dedent('\n'.join(lines[i:])))
    top = {n.name for n in mtree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    defs = [n for n in ptree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    names = [n.name for n in defs if n.name in top]
    funcs = {n.name for n in defs if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name not in names}
    for n in mtree.body:
        if isinstance(n, ast.ClassDef) and n.lineno <= line <= (n.end_lineno or n.lineno):
            if funcs & {m.name for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))} and n.name not in names:
                names.append(n.name)
    return names


def select():
    pool = []
    for r in rows:
        r['names'] = replaced_names(pristine(r['repo'], r['rel']), cands[r['i']]['refactored_code'], r['line'])
        if not r['names'] or any((r['repo'], r['rel'], d) in acc_defs for d in r['names']):
            continue
        pool.append(r)
    chosen = []
    for repo in sorted({r['repo'] for r in pool}):          # per repository, so repositories do not interact
        own = sorted((r for r in pool if r['repo'] == repo), key=lambda r: r['i'])
        random.Random(f'7-{repo}').shuffle(own)
        for verdict, cap in MAX_PER_REPO.items():
            chosen += [r for r in own if r['o2'] == verdict][:cap]
    chosen.sort(key=lambda r: r['i'])
    sel = [{'k': r['i'], 'repo': r['repo'], 'rel': r['rel'], 'line': r['line'], 'dotted': r['dotted'],
            'o2': r['o2'], 'o2_reaches': r.get('o2_reaches'), 'names': r['names'], 'changed_set': r['changed_set']}
           for r in chosen]
    json.dump({'eligible': len(rows), 'pool_after_exclusions': len(pool), 'max_per_repo': MAX_PER_REPO,
               'selected': sel}, open(DATA / 'selection.json', 'w'), indent=1)
    return sel


if sys.argv[1] == 'select':
    sel = select()
    print(f"{len(sel)} selected: {sum(s['o2'] == 'fail' for s in sel)} suite rejections, "
          f"{sum(s['o2'] == 'pass' for s in sel)} suite acceptances, {len({s['repo'] for s in sel})} repositories")
    sys.exit(0)
sel = json.load(open(DATA / 'selection.json'))['selected']

# ---- run provenance_control.py with the candidate list, prompt definitions, and output dir replaced
code = (SA_DIR / 'provenance_control.py').read_text(encoding='utf-8')
anchor = "sys.argv = argv\nHERE = Path(__file__).resolve().parent\n"
assert code.count(anchor) == 1
code = code.replace(anchor, anchor + "SA, recs, O2ROWS = _IND['SA'], _IND['recs'], _IND['O2ROWS']\n")
old_out = "OUTDIR = HERE if SEED == 7 else HERE / 'control_repeats'"
assert code.count(old_out) == 1
code = code.replace(old_out, "OUTDIR = _IND['out']")
ns = {'__file__': str(SA_DIR / 'provenance_control.py'), '__name__': '__main__',
      '_IND': {'SA': {'rows': [{**s, 'artifact': 'built', 'module_imports': True} for s in sel]},
               'recs': {s['k']: {'refactored_code': cands[s['k']]['refactored_code']} for s in sel},
               'O2ROWS': {s['k']: {'replaced_top': s['names'], 'replaced_method': []} for s in sel},
               'out': DATA}}
sys.argv = [str(SA_DIR / 'provenance_control.py')] + sys.argv[1:3]       # reference [, repositories]
exec(compile(code, str(SA_DIR / 'provenance_control.py'), 'exec'), ns)
