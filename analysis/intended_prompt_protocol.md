# Intended-behaviour prompt: protocol fixed before the run

Written 2026-12-22 11:24, before any model call.

**Question.** The main prompt asks for tests that record what the code does now, and its feedback says that the code is correct by definition. Does the effect remain when the model is asked to test the intended behaviour and is told that a failure may be a fault in the code?

**Cases.** The same 40 faulty patches (groups A, B, C), one run each, on both versions (original-based and patch-based).

**Fixed.** Model qwen3-coder-next:q8_0 (digest 3f68e12b44ee), temperature 0.2, seed 7, 8,192 output tokens, at most three attempts, up to 15 failure messages, code shown, versions, and harness, all as in the main experiment.

**Changed.** The system message, the request, and the feedback message (constants SYSTEM, PROMPT, FIX in intended_prompt.py). All three change together, so the run cannot tell which one matters. The loop stops when no test fails, or after three attempts, or when the model returns a file with the same code (it stands by its tests).

**Measures.** As in paper_numbers.py: files that accept the patch; files with a catching test and with a misguided test, first and last file.

**Reporting.** All 40 cases are reported whatever the outcome, next to run 1 of the main experiment. A model reply that does not parse counts as no usable file. Cases lost to server errors are rerun, never dropped silently.

**Outcome of the run (added 2026-12-22, after it).** 79 of the 80 cases finished. The patch-based case of patch 53 in group C (`more-itertools`) is missing: the model server crashed on its first request every time (CUDA error, an illegal memory access), while the other cases finished on the same server. We did not change the prompt or the options to get past the crash. The run was interrupted by these errors and resumed, and the last three cases ran before the missing one was tried again.
