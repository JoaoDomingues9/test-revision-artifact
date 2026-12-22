"""Coverage fix for the replay library (same_artifact.py), applied by the scripts in this folder.

run_pytest and import_only_lines ask coverage for one file (--include=<module file>) and then
take the union of 'executed_lines' over EVERY file in the JSON report. When a repository's own
coverage configuration sets `source` or `source_pkgs` (toolz, jsonschema, mistune, sqlparse at
the pinned commits), coverage ignores --include ("include-ignored") and reports the whole
package, so line numbers of other files enter the union. Runs whose working directory is a
temporary folder (generated and characterisation test files) read no repository configuration
and are unaffected, except through import_only_lines, which runs in the clone: there the union
can only GROW the set of lines treated as run at import, so reach computed from those runs is a
lower bound. Suite runs in those four repositories are affected in both directions.

apply(G) re-executes the two functions in the library's namespace G with one change: only the
report entry whose real path is the target file is used. The analyses in this folder ran with this
patch. ../same_artifact.py now contains the same fix (_target_lines); apply(G) is then a no-op.
"""
import ast
from pathlib import Path

SA_DIR = Path(__file__).resolve().parents[1]
HELPER = '''
def _target_lines(files, cwd, cov_file):
    want = os.path.realpath(str(cov_file))
    out = set()
    for f, d in files.items():
        p = f if os.path.isabs(f) else os.path.join(str(cwd), f)
        if os.path.realpath(p) == want:
            out |= set(d['executed_lines'])
    return out
'''


def fixed_source():
    src = (SA_DIR / 'same_artifact.py').read_text(encoding='utf-8')
    if 'def _target_lines(' in src:              # the library already carries the fix
        return ''
    tree = ast.parse(src)
    seg = {n.name: ast.get_source_segment(src, n) for n in tree.body if isinstance(n, ast.FunctionDef)
           and n.name in ('run_pytest', 'import_only_lines')}
    old1 = ("            for f, d in json.load(open(j))['files'].items():\n"
            "                executed |= set(d['executed_lines'])")
    new1 = "            executed |= _target_lines(json.load(open(j))['files'], cwd, cov_file)"
    old2 = ("        for f, d in json.load(open(j))['files'].items():\n"
            "            ex |= set(d['executed_lines'])")
    new2 = "        ex |= _target_lines(json.load(open(j))['files'], pp[0], cov_file)"
    assert seg['run_pytest'].count(old1) == 1 and seg['import_only_lines'].count(old2) == 1
    return HELPER + '\n' + seg['run_pytest'].replace(old1, new1) + '\n\n' + seg['import_only_lines'].replace(old2, new2) + '\n'


def apply(G):
    exec(compile(fixed_source(), 'covfix', 'exec'), G)
    return G
