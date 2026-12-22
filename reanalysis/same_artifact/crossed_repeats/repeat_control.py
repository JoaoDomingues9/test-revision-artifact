"""Runs 2 and 3 of the crossed condition and of the second test writer (needs a model).

The crossed condition (READ != FB, study's model) and the second test writer (READ = FB,
gemma4:31b, reasoning disabled) ran once, with run 1's seed (7). This script repeats them with
the seeds of runs 2 and 3 of the controlled comparison (101, 202), by executing
../crossed_control.py UNCHANGED except for four
replacements:
  * OPTIONS['seed'] = REPEAT_SEED (101 or 202), as provenance_control.py does for its repetitions;
  * attempt 1 reused (crossed only) from the SAME run of the controlled comparison
    (control_repeats/control_<READ>_llm_log_s<seed>_*.jsonl) instead of run 1;
  * the output directory: crossed/ or second_tester/ next to this script;
  * the output tag gets the suffix _s<seed>.
Model, prompt, system and feedback messages, temperature 0.2, 8192 output tokens, at most three
attempts, stopping rule, filtering, and the runs on both versions are those of run 1.

Usage: CHARAC_GATEWAY=<ollama url> SA_WORK=<dir> REPEAT_SEED=101|202 [CONTROL_MODEL=gemma4:31b
       CONTROL_THINK=0 | CONTROL_REUSE_FIRST=1] python repeat_control.py <READ> <FB>
"""
import os, sys
from pathlib import Path

OUT_HERE = Path(__file__).resolve().parent
SA_DIR = OUT_HERE.parent
SEED = int(os.environ['REPEAT_SEED'])
assert SEED in (101, 202), 'seeds of runs 2 and 3'
code = (SA_DIR / 'crossed_control.py').read_text(encoding='utf-8')


def replace(old, new):
    global code
    assert code.count(old) == 1, old
    code = code.replace(old, new)


replace("STUDY_MODEL = MODEL\n", f"STUDY_MODEL = MODEL\nOPTIONS['seed'] = {SEED}\n")
replace("OUTDIR = HERE / ('crossed' if READ != FB else 'second_tester')",
        f"OUTDIR = Path({str(OUT_HERE)!r}) / ('crossed' if READ != FB else 'second_tester')")
replace("TAG = f'read-{READ}_fb-{FB}' + ('' if MODEL == STUDY_MODEL else '_' + MODEL.replace(':', '-').replace('/', '-'))",
        "TAG = f'read-{READ}_fb-{FB}' + ('' if MODEL == STUDY_MODEL else '_' + MODEL.replace(':', '-').replace('/', '-'))"
        f" + '_s{SEED}'")
replace("HERE.glob(f'control_{READ}_llm_log*.jsonl')",
        f"(HERE / 'control_repeats').glob(f'control_{{READ}}_llm_log_s{SEED}_*.jsonl')")
# Resume (REPEAT_RESUME=1): replies already logged by an interrupted run of the same condition and
# seed (<tag>_llm_log.partial.jsonl) are reused as they are, keyed by (candidate, attempt); only
# missing attempts call the model. The conversation is rebuilt from those replies and from the
# test outcomes, as in the interrupted run; the new log repeats them, marked from_partial_log.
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
sys.argv = [str(SA_DIR / 'crossed_control.py')] + sys.argv[1:3]
exec(compile(code, str(SA_DIR / 'crossed_control.py'), 'exec'),
     {'__file__': str(SA_DIR / 'crossed_control.py'), '__name__': '__main__'})
