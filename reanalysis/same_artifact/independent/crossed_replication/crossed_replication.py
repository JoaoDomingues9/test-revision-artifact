"""The crossed condition on candidates that no acceptance process selected (needs the model).

The crossed design (code READ x version FB that the attempts run on, whose failures are fed
back, and that the final filtering keeps tests on) ran on the 10 importable suite rejections of
the 23 rebuilt acceptances. Here it runs on the suite rejections of the two replication samples
(selection.json: 20 Ungated (matched) candidates of the study's generator in eleven
repositories, 10 Self-tested candidates of gemma4:latest in the five pilot repositories), whose
uncrossed controlled comparison (READ = FB, run 1, seed 7) is already stored next to them.

Runs ../../crossed_control.py UNCHANGED except for:
  * the candidate list, the replaced definitions, and the candidate code (from the replication
    sample, as independent_control.py does for provenance_control.py);
  * attempt 1 reused from the replication's own controlled comparison for the READ version
    (control_<READ>_llm_log.jsonl of that sample: same prompt, same seed);
  * the output directory: <sample>/ (study/ or gemma/) next to this script.
Study's model, prompt, system and feedback messages, temperature 0.2, 8192 output tokens,
seed 7, at most three attempts, stopping rule, filtering, and runs on both versions as before.

Usage: CHARAC_GATEWAY=<ollama url> SA_WORK=<dir> REPL=study|gemma python crossed_replication.py <READ> <FB>
"""
import json, os, sys
from pathlib import Path

OUT_HERE = Path(__file__).resolve().parent
SA_DIR = OUT_HERE.parents[1]
REPL = os.environ['REPL']
DATA = SA_DIR / 'independent' / ('gemma' if REPL == 'gemma' else '')
DATA = DATA if REPL == 'gemma' else SA_DIR / 'independent'
sel = [s for s in json.load(open(DATA / 'selection.json'))['selected'] if s['o2'] == 'fail']
cands = json.load(open(next(f for f in (DATA / 'candidates.json', DATA / 'ungated_candidates.json') if f.exists()),
                       encoding='utf-8'))
code = (SA_DIR / 'crossed_control.py').read_text(encoding='utf-8')


def replace(old, new):
    global code
    assert code.count(old) == 1, old
    code = code.replace(old, new)


anchor = "sys.argv = argv\nHERE = Path(__file__).resolve().parent\nSTUDY_MODEL = MODEL\n"
replace(anchor, anchor + "SA, recs, O2ROWS = _REP['SA'], _REP['recs'], _REP['O2ROWS']\n")
replace("OUTDIR = HERE / ('crossed' if READ != FB else 'second_tester')", "OUTDIR = _REP['out']")
replace("HERE.glob(f'control_{READ}_llm_log*.jsonl')", "_REP['data'].glob(f'control_{READ}_llm_log.jsonl')")
# A model call that receives nothing for 10 minutes is retried (crossed_control.py waits 30).
replace("urllib.request.urlopen(req, timeout=1800)", "urllib.request.urlopen(req, timeout=600)")
# Resume (REPEAT_RESUME=1): replies logged by an interrupted run of the same condition
# (<tag>_llm_log.partial.jsonl) are reused as they are, keyed by (candidate, attempt); only
# missing attempts call the model, as in ../../crossed_repeats/repeat_control.py.
replace("first = {}\n", """first = {}
PRIOR = {}
if os.environ.get('REPEAT_RESUME') == '1':
    _partial = OUTDIR / f'{TAG}_llm_log.partial.jsonl'
    for _line in (open(_partial, encoding='utf-8') if _partial.exists() else []):
        _e = json.loads(_line)
        if not _e['reused']:
            PRIOR[(_e['k'], _e['attempt'])] = (_e['reply'], {'eval_count': _e.get('eval_count'),
                                                             'done_reason': _e.get('done_reason'),
                                                             'from_partial_log': True})
_chat_model = chat


def chat(messages):                        # k and a are the module-level loop variables
    return PRIOR[(k, a)] if (k, a) in PRIOR else _chat_model(messages)


""")
out = OUT_HERE / REPL
out.mkdir(parents=True, exist_ok=True)
rep = {'SA': {'rows': [{**s, 'artifact': 'built', 'module_imports': True} for s in sel]},
       'recs': {s['k']: {'refactored_code': cands[s['k']]['refactored_code']} for s in sel},
       'O2ROWS': {s['k']: {'replaced_top': s['names'], 'replaced_method': []} for s in sel},
       'out': out, 'data': DATA}
sys.argv = [str(SA_DIR / 'crossed_control.py')] + sys.argv[1:3]
exec(compile(code, str(SA_DIR / 'crossed_control.py'), 'exec'),
     {'__file__': str(SA_DIR / 'crossed_control.py'), '__name__': '__main__', '_REP': rep})
