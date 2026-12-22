"""The four suite-accepted replication candidates whose original-derived kept tests fail on the
patched module: a direct call through a public entry point on both versions (no model call).

Each probe runs in a fresh interpreter on the original module and on the module rebuilt with
the candidate (the reconstruction of ../same_artifact.py). Expected output:

  k=20  boltons     iter_find_files(d, '*.txt', ignored='.#*')   ['a.txt']  vs ['.#a.txt', 'a.txt']
  k=184 sqlparse    format(sql, right_margin=20)                 NotImplementedError vs AttributeError
  k=220 validators  iban('gb82west12345698765432')               False vs True (lower case accepted)
  k=227 voluptuous  examples/dataclasses_example.main()          first line of the printed output differs

With IND_DATA=gemma, the two suite-accepted divergences of the second generator instead:

  k=7   boltons         iter_find_files(<missing directory>, '*.txt')  [] vs FileNotFoundError
  k=54  more-itertools  type(loops(3))                                 repeat vs generator

Usage: SA_WORK=<dir with the clones> [IND_DATA=gemma] python run_divergences.py
"""
import ast, json, os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SA_DIR = HERE.parent
src_text = (SA_DIR / 'same_artifact.py').read_text(encoding='utf-8')
lib = src_text[:src_text.index('clones, pristine_suite = {}, {}')]
argv = sys.argv; sys.argv = [argv[0]]
exec(compile(lib.replace('HERE = Path(__file__).resolve().parent', f'HERE = Path({str(SA_DIR)!r})'),
             'same_artifact_lib', 'exec'))
sys.argv = argv
HERE = Path(__file__).resolve().parent
DATA = Path(os.environ.get('IND_DATA', HERE))
if not DATA.is_absolute():
    DATA = HERE / DATA
cands = json.load(open(next(f for f in (DATA / 'candidates.json', DATA / 'ungated_candidates.json') if f.exists()),
                       encoding='utf-8'))
sel = {s['k']: s for s in json.load(open(DATA / 'selection.json'))['selected']}
PROBES = {
    20: ("iter_find_files(d, '*.txt', ignored='.#*')",
         "import os, tempfile\nfrom boltons.fileutils import iter_find_files\nd = tempfile.mkdtemp()\n"
         "open(os.path.join(d, 'a.txt'), 'w').close(); open(os.path.join(d, '.#a.txt'), 'w').close()\n"
         "print(sorted(os.path.basename(p) for p in iter_find_files(d, '*.txt', ignored='.#*')))"),
    184: ("sqlparse.format('select a, b, c from t', right_margin=20)",
          "import sqlparse\ntry:\n    print(repr(sqlparse.format('select a, b, c from t', right_margin=20)))\n"
          "except Exception as e:\n    print(type(e).__name__)"),
    220: ("iban('gb82west12345698765432'), iban('GB82WEST12345698765432')",
          "from validators import iban\nprint(bool(iban('gb82west12345698765432')), bool(iban('GB82WEST12345698765432')))"),
    227: ("examples.dataclasses_example.main(), first printed line",
          "import io, contextlib\nfrom examples.dataclasses_example import main\nbuf = io.StringIO()\n"
          "with contextlib.redirect_stdout(buf):\n    main()\nprint(buf.getvalue().splitlines()[0][:60])"),
}
if DATA.name == 'gemma':
    PROBES = {
        7: ("iter_find_files(<missing directory>, '*.txt')",
            "import os, tempfile\nfrom boltons.fileutils import iter_find_files\nd = tempfile.mkdtemp()\ntry:\n"
            "    print(list(iter_find_files(os.path.join(d, 'missing'), '*.txt')))\nexcept Exception as e:\n"
            "    print(type(e).__name__)"),
        54: ("type(loops(3))",
             "from more_itertools import loops\nprint(type(loops(3)).__name__)"),
    }
for k, (call, probe) in PROBES.items():
    s = sel[k]
    dst = WORK / f"clone_{s['repo']}"
    if not dst.exists():
        local = PROJ / ('.full_mas_work' if manifest[s['repo']]['group'] == 'pilot' else '.dataset_work') / s['repo']
        subprocess.run(['git', 'clone', '--quiet', str(local) if local.exists() else manifest[s['repo']]['url'], str(dst)], check=True)
        subprocess.run(['git', '-C', str(dst), 'checkout', '--quiet', manifest[s['repo']]['pinned_sha']], check=True)
    pp = [str(dst), str(dst / 'src')]
    mfile = dst / s['rel']
    src = mfile.read_text(encoding='utf-8')
    versions = {'original': ast.unparse(ast.parse(src)),
                'patched': build_candidate(src, parse_patch(cands[k]['refactored_code'])[0], s['line'])}
    out = {}
    for v, code in versions.items():
        mfile.write_text(code, encoding='utf-8')
        try:
            p = subprocess.run([PY, '-c', probe], cwd=dst, capture_output=True, text=True, timeout=60,
                               env={**os.environ, 'PYTHONPATH': os.pathsep.join(pp)})
            out[v] = (p.stdout or p.stderr).strip().splitlines()[-1]
        finally:
            subprocess.run(['git', '-C', str(dst), 'checkout', '--', s['rel']], check=True)
    print(f"k={k} {s['repo']}: {call}\n   original: {out['original']}\n   patched:  {out['patched']}")
