---
status: todo
step: self-improvement
next: waits for the end-to-end suite in docs/plans/evals-and-monitoring.md (its training set and gate)
---
# Prompt optimisation with DSPy

Owner, 2026-10-10: the prompts (classifier, composer, query builder) should be
tuned with DSPy, against the eval datasets, instead of by hand.

## Open
- Roadmap step: owner's call (model-routing, guardrails or self-improvement).
- The datasets are the training set and the gate: a tuned prompt ships only if it
  passes the offline suites, the same as a hand edit.

## Decisions
- 2026-11-07 (owner): DSPy may be added, once the end-to-end suite exists.
- Proposed, not decided: a dev dependency of the retriever only. It tunes prompts
  offline; the running service keeps reading plain prompt strings.
