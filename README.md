# Fixing the Test Instead of the Bug: replication package

Data and scripts for the paper *Fixing the Test Instead of the Bug: How LLM Test Revision Hides Regressions*, by João Domingues and Nuno Pombo.

The study takes 40 refactorings that an LLM wrote and that broke the code. For each one, a model writes tests and revises the ones that fail. It does so twice: once against the original code and once against the broken version. The package holds the patches, every model reply, the result of every test on both versions, and the scripts.

## Check the numbers of the paper

```text
python analysis/paper_numbers.py
```

This prints the counts reported in the paper from the stored results. It needs Python 3.10 or later, no other package, no network, and no model. It takes a few seconds.

## Where each result comes from

`SA` stands for `reanalysis/same_artifact`.

| Paper | Stored data | Script that made it |
|---|---|---|
| The 40 patches | `reanalysis/accepted_patches.json` (group A), `SA/independent/ungated_candidates.json` (B), `SA/independent/gemma/candidates.json` (C) | |
| Which patches the project's suite rejects | `SA/same_artifact_results.json`, `SA/independent/independent_results.json`, `SA/independent/gemma/independent_results.json` | `SA/same_artifact.py`, `SA/independent/independent_replay.py` |
| RQ1 and RQ2, group A, three runs | `SA/control_*`, `SA/control_repeats/` (replies); `SA/revision_changes/revision_transitions.json` (first and last file on both versions) | `SA/provenance_control.py`, `SA/revision_changes/revision_transitions.py` |
| RQ1 and RQ2, groups B and C | `SA/independent/control_*`, `SA/independent/gemma/control_*` (replies); `analysis/trace_unselected.json` (first and last file on both versions) | `SA/independent/independent_control.py`, `analysis/trace_unselected.py` |
| State after each round of revision; the check with the first test file | `analysis/trace_rounds.json` | `analysis/trace_rounds.py` |
| Read one version, revise against the other | `SA/crossed/`, `SA/crossed_repeats/crossed/`, `SA/independent/crossed_replication/` | `SA/crossed_control.py` and the scripts in those folders |
| No failure messages | `SA/nofeedback_*` | `SA/nofeedback_control.py` |
| Feedback without the sentence about correct code | `SA/neutral_feedback/` | `SA/neutral_feedback/neutral_fix_control.py` |
| Prompt for the intended behaviour, all 40 patches | `analysis/intended_original.json`, `analysis/intended_patched.json`, and their `_llm_log.jsonl` files (replies); `analysis/intended_prompt_protocol.md` (fixed before the run, with a note on the one missing case) | `analysis/intended_prompt.py` |
| Second test writer (`gemma4:31b`) | `SA/second_tester/`, `SA/crossed_repeats/second_tester/` | `SA/crossed_control.py` |
| RQ3, what each author decided on those 14 patches | `analysis/judgements.csv` (the one disagreement is not counted) | |
| RQ3, the 14 patches that the suite accepts | `SA/policy_evaluation/adjudication_results.json` (earlier notes: the call and both results, or the argument; where they differ from `judgements.csv`, the paper follows the latter) | `SA/policy_evaluation/adjudicate_replications.py` |
| RQ3, what the original-based tests say | `SA/policy_evaluation/policy_replications_results.json` | `SA/policy_evaluation/policy_replications.py` |
| RQ3, the 68 rule-based refactorings | `SA/policy_evaluation/positive_controls_v2_results.json` | `SA/policy_evaluation/positive_controls_v2.py` |

The prompts are the constants `SYSTEM`, `PROMPT`, and `FIX` in `SA/charac.py`, and in `analysis/intended_prompt.py` for the prompt that asks for the intended behaviour. Files ending in `_llm_log.jsonl` hold the model replies word for word.

## Names used in the files

The scripts predate the paper and use other names.

| In the files | In the paper |
|---|---|
| `original`, `patched` as the reference (`ref`) | original-based, patch-based |
| `first`, `last` | test file before and after revision |
| set `study`, set `gemma` | groups B and C |
| `O2` | verdict of the project's own test suite |
| `O0orig` | verdict of the original-based tests |
| `k` | number of the patch inside its group |
| seeds 7, 101, 202 | runs 1, 2, 3 |

`verdict_kept_*` fields come from an earlier analysis that dropped failing tests from a file. The paper does not use them.

## Run the tests again (no model)

```text
pip install -r reanalysis/same_artifact/requirements.txt      # Python 3.12 or later; also needs git and network
SA_WORK=/tmp/work python analysis/trace_unselected.py         # groups B and C, about ten minutes
SA_WORK=/tmp/work python reanalysis/same_artifact/revision_changes/revision_transitions.py   # group A
```

`analysis/trace_rounds.py` works the same way and takes a few minutes. To split it, run `trace_rounds.py 0 3`, `1 3`, and `2 3` with a different `SA_WORK` each, then `trace_rounds.py merge`.

`trace_unselected.py` skips the cases already in `analysis/trace_unselected.json`, so move that file away first to repeat them all.

The scripts clone each project at the commit in `manifest.csv`. They run tests written by a language model, so use a container or a machine that you can afford to lose. `trace_unselected.py` stops a test run after 90 seconds and kills any that uses more than 2 GB of memory.

## Ask the model again

The scripts that call a model need an [Ollama](https://ollama.com) server, given in `CHARAC_GATEWAY`. The exact model versions are in `model_digests.txt`. New replies can differ from the stored ones even with the same seed.

## License

The scripts (`*.py`) that we wrote are under the MIT License (`LICENSE`). Our data, meaning the results, the logs, and the documentation, are under CC BY 4.0 (`LICENSE-DATA`). Neither covers the third-party code described below.

## Third-party code

The patches, and some model replies, contain code from open-source projects, which keeps the license of its project. Each project's address, commit, and license are in `manifest.csv`.
