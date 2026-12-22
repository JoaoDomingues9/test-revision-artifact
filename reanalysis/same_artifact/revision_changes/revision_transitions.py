"""What revision changes inside the test files of the controlled comparison (offline, no model).

For every run (seeds 7, 101, 202), reference version, and suite rejection (the 10 importable
ones), the FIRST and the LAST file written by the study's model are rebuilt from the logged
replies (as attempt_replay.py does) and run on both versions, keeping per-test outcomes,
failure messages, and each test's source. Each test of the first file that fails on the
reference is then followed into the last file:

  cause      'no test collected' (the file does not load), or, by its outcome on the OTHER
             version: 'sided with the other version' (passes there: an expectation that the
             reference does not meet), 'usage error' (fails on both, not an assertion: the
             test calls the code wrongly or cannot set up), or 'wrong expectation' (fails on
             both with an assertion);
  fate       in the last file: 'deleted' (no test of that name), 'still failing', 'passes on
             both versions', or 'passes on the reference only' (now sides with the reference).

Tests are matched by name (class and function, without parameters). The source of each test
is kept so that the changed assertions can be inspected.

Usage: SA_WORK=<dir> python revision_transitions.py   -> revision_transitions.json
"""
import json, os, re, sys
from pathlib import Path

OUT_HERE = Path(__file__).resolve().parent
SA_DIR = OUT_HERE.parent
os.environ.setdefault('CHARAC_GATEWAY', 'http://unused')
src_text = (SA_DIR / 'charac.py').read_text(encoding='utf-8')
lib = src_text[:src_text.index('rows = []\nclones = {}')]
G = {'__file__': str(SA_DIR / 'charac.py'), '__name__': 'charac_lib'}
argv = sys.argv; sys.argv = [argv[0]]
exec(compile(lib, str(SA_DIR / 'charac.py'), 'exec'), G)
sys.argv = argv
globals().update({k: v for k, v in G.items() if not k.startswith('__')})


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


def logs_and_results():
    runs = {}
    for d, seed_of in ((SA_DIR, lambda f: 7),
                       (SA_DIR / 'control_repeats', lambda f: int(f.name.split('_s')[1].split('_')[0].split('.')[0]))):
        for f in sorted(d.glob('control_*_results*.json')):
            for r in json.load(open(f))['rows']:
                runs.setdefault(seed_of(f), {})[(r['ref'], r['k'])] = {'row': r, 'replies': {}}
        for f in sorted(d.glob('control_*_llm_log*.jsonl')):
            seed, ref = seed_of(f), f.name.split('_')[1]
            for line in open(f, encoding='utf-8'):
                e = json.loads(line)
                runs[seed][(ref, e['k'])]['replies'][e['attempt']] = e['reply']
    return runs


def test_sources(code):
    """{'Class::func' or 'func': source} for every test function of the file."""
    out = {}
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return out
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test'):
            out[n.name] = ast.get_source_segment(code, n)
        elif isinstance(n, ast.ClassDef):
            for m in n.body:
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name.startswith('test'):
                    out[f'{n.name}::{m.name}'] = ast.get_source_segment(code, m)
    return out


def key(tid):
    """junit id 'test_charac.Class::func[param]' -> 'Class::func'."""
    cls, name = tid.split('::', 1)
    parts = cls.split('.')[1:]
    name = re.sub(r'\[.*$', '', name)
    return '::'.join(parts + [name])


SUITE_REJ = [r['k'] for r in SA['rows'] if r.get('artifact') == 'built' and r.get('module_imports') and r['o2'] == 'fail']
SAROWS = {r['k']: r for r in SA['rows']}
runs = logs_and_results()
rows = []
for seed in sorted(runs):
    for (ref, k), entry in sorted(runs[seed].items()):
        if k not in SUITE_REJ:
            continue
        sa = SAROWS[k]
        repo, rel = sa['repo'], sa['rel']
        dst = clone(repo)
        pp = [str(dst), str(dst / 'src')]
        mfile = dst / rel
        src = mfile.read_text(encoding='utf-8')
        versions = {'original': ast.unparse(ast.parse(src)),
                    'patched': build_candidate(src, parse_patch(recs[k]['refactored_code'])[0], sa['line'])}
        att = sorted(entry['replies'])
        row = {'seed': seed, 'ref': ref, 'k': k, 'repo': repo, 'attempts': len(att)}
        for label, a in (('first', att[0]), ('last', att[-1])):
            code = extract(entry['replies'][a])
            res = {'source': test_sources(code)}
            try:
                ast.parse(code)
            except SyntaxError:
                res['parses'] = False
                row[label] = res
                continue
            res['parses'] = True
            for v in ('original', 'patched'):
                mfile.write_text(versions[v], encoding='utf-8')
                try:
                    r = run_tests(code, pp, f'rt{seed}{ref[0]}{k}{label[0]}_{v}')
                finally:
                    subprocess.run(['git', '-C', str(dst), 'checkout', '--', rel], check=True, capture_output=True)
                res[v] = {'outcomes': r['outcomes'], 'msgs': {t: (m or '')[:300] for t, m in r['msgs'].items()},
                          'status': r.get('status')}
            row[label] = res
        rows.append(row)
        f, l = row.get('first', {}), row.get('last', {})
        print(seed, ref, k, repo, 'first', {v: len(f.get(v, {}).get('outcomes', {})) for v in ('original', 'patched')},
              'last', {v: len(l.get(v, {}).get('outcomes', {})) for v in ('original', 'patched')}, flush=True)
json.dump({'rows': rows}, open(OUT_HERE / 'revision_transitions.json', 'w'), indent=1)
print('-> revision_transitions.json')
