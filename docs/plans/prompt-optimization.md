---
status: todo
step: self-improvement
next: waits for roadmap step 11 and the evals baseline (evals-and-monitoring.md E3, E4)
---
# Prompt optimisation with DSPy

Owner, 2026-10-10: the prompts (classifier, composer, query builder) should be
tuned with DSPy, against the eval datasets, instead of by hand.

## Open
- DSPy itself or `gepa` alone, and which classifier model to tune for (Haiku or Luna).
- The datasets are the training set and the gate: a tuned prompt ships only if it
  passes the offline suites, the same as a hand edit.

## Findings (2026-11-08, read-only survey; nothing decided)
- Prerequisites missing: no train/validation/held-out split, and the pass/fail rules sit
  inside the test functions (`test_classifier_case` + `_matches`, `test_turn_case` +
  `_expected` + `_reply_problems`). Proposed: `evals/datasets/classifier/split.json` by
  case id (about 54/27/27, balanced on the tags; cases already echoed in the prompt go to
  train), and `evals/checks.py` that pytest and the optimizer both score with.
- Classifier first: largest labelled set, JSON output, rule checks. `Classifier` would
  take its prompt as an argument, so a candidate runs the real path, `enforce()` too.
- DSPy 3.4.1 (PyPI, 2026-10-12) calls every model through LiteLLM, required on Python
  3.13; it does not use our `anthropic` package (its extra pins `<1.0`, we run 2.6.0).
  LiteLLM 1.108.3 brings boto3, huggingface-hub, tokenizers, tiktoken, aiohttp and wants
  `openai>=2.20` (we run 2.14.0); uv locks dev groups with production, so a dev-only DSPy
  may move production's `openai`. LiteLLM would also be a second LLM call layer, which
  roadmap step 8 (model-routing) plans to own.
- Alternative: `gepa` 0.1.4 (PyPI, 2026-07-15), the optimizer DSPy itself pins. No
  required dependencies; takes our own scorer and the reflection model as a plain
  callable, so every call goes through `get_openai_client()`, traced and priced; budget
  stops `max_metric_calls`, `max_reflection_cost`.
- Room to gain: on the 2026-11-07 bench Haiku 5.5 passed 114 of 116 classifier and
  clarifier cases in all three runs; Luna (the `models-rollback` fallback) 110-111.
- Rough cost of a first run: about $1.00 (400 scored classifications, about 30 reflection
  calls on Terra, held-out and one `make evals`), ceiling $2.50.

## Decisions
- 2026-11-07 (owner): DSPy may be added, once the end-to-end suite exists.
- 2026-11-08 (owner): the proof of concept is roadmap step 11 (`self-improvement`), this
  plan, not the evals plan.
- Proposed, not decided: a dev dependency of the retriever only. It tunes prompts
  offline; the running service keeps reading plain prompt strings.
