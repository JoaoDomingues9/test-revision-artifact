"""Extract the candidates of the Ungated (matched) run, which no acceptance process selected.

Ungated (matched) generates one candidate per target (one attempt, no QA, no feedback) in all
fifteen repositories. Its result files store each task as the repr of the pipeline's task
model; this script reads the leading fields of that repr with Python's tokenizer and writes
ungated_candidates.json (repo, aggregate_id, constituent_smell_ids, original_code,
refactored_code, test_code).

Usage: python extract_candidates.py <dir with *__ungated-matched__r1.result.json> [glob] [outdir]
       (e.g. '*__model2-selftested__r1.result.json' gemma/ for the second generator)
"""
import ast, io, json, re, sys, tokenize
from pathlib import Path

ROOT = re.compile(r'[A-Za-z]:(?:\\\\[^\\"]+)+?(?=\\\\\.(?:probe|full_mas|dataset)_work)')   # on JSON text
WANT = ('aggregate_id', 'constituent_smell_ids', 'status', 'original_code', 'refactored_code', 'test_code')


def leading_fields(rep):
    """Read `name=value` pairs from the start of the repr until every field in WANT is read.
    Values are Python literals (strings, lists); the tokenizer finds where each one ends."""
    out, pos = {}, 0
    while not all(w in out for w in WANT):
        m = re.compile(r'\s*(\w+)=').match(rep, pos)
        if not m:
            break
        name, pos = m.group(1), m.end()
        depth, end = 0, None
        for tok in tokenize.generate_tokens(io.StringIO(rep[pos:]).readline):
            if tok.string in '([{' and tok.type == tokenize.OP:
                depth += 1
            elif tok.string in ')]}' and tok.type == tokenize.OP:
                depth -= 1
            if depth == 0:
                end = pos + tok.end[1]
                break
        try:
            out[name] = ast.literal_eval(rep[pos:end])
        except (ValueError, SyntaxError):
            out[name] = rep[pos:end]
        pos = end
    return out


rows = []
PATTERN = sys.argv[2] if len(sys.argv) > 2 else '*__ungated-matched__r1.result.json'
OUTDIR = Path(sys.argv[3]) if len(sys.argv) > 3 else Path(__file__).resolve().parent
for f in sorted(Path(sys.argv[1]).glob(PATTERN)):
    repo = f.name.split('__')[0]
    for t in json.load(open(f))['tasks']:
        fl = leading_fields(t)
        assert all(w in fl for w in WANT), (repo, t[:200])
        row = {'repo': repo, **{w: fl[w] for w in WANT}}
        for key in ('aggregate_id', 'constituent_smell_ids'):          # run-machine paths -> <ROOT>
            row[key] = json.loads(ROOT.sub('<ROOT>', json.dumps(row[key])))
        rows.append(row)
OUTDIR.mkdir(exist_ok=True)
NAME = 'ungated_candidates.json' if PATTERN == '*__ungated-matched__r1.result.json' else 'candidates.json'
json.dump(rows, open(OUTDIR / NAME, 'w'), indent=1)
print(len(rows), 'candidates')
