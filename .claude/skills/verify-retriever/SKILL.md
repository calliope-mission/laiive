---
name: verify-retriever
description: Run the retriever test suite the way this machine needs it run. Use after changing anything under services/retriever.
---

Run tests for `services/retriever`. Always `cd services/retriever` first — there is no root uv
project, and every service resolves the root `.env` relative to its own directory.

One invocation is broken here and it fails *before* running anything real:

- Bare **`uv run pytest`** dies on this machine with `Failed to canonicalize script path`. Use
  `uv sync` as its own step, then `uv run --no-sync python -m pytest`.

## Default — unit tests, no external services

```
cd services/retriever && uv sync
cd services/retriever && uv run --no-sync python -m pytest -q -m "not integration"
```

(Don't list test files by name, the markers are the source of truth. Since 2026-12-10 the
tests are in `tests/unit/` and `tests/cases/`, the helpers in `tests/support/`; see
`services/retriever/CLAUDE.md`.)

## Integration — hits real Neo4j and OpenAI/OpenRouter, costs money

Confirm with the user before running.

```
cd services/retriever && uv run --no-sync python -m pytest -v --timeout=120 \
  -m integration
```

(Listing files by name is what broke this: `tests/test_full_pipeline.py` went away in the Phase 2
refactor, so the old command collected nothing and passed. The marker picks up the eval corpus's
live tier too — 11 assertions that had no trigger at all.)

## Coverage

```
cd services/retriever && uv run --no-sync python -m pytest tests/ --cov=agent --cov-report=term
```

## Single test

```
cd services/retriever && uv run --no-sync python -m pytest -v tests/unit/test_query_builder.py::test_name
```

Add `--timeout=120` to anything that calls an LLM.

## Reading failures

Report the actual pytest output, and distinguish two failure shapes:

- **Collection error / import error** — importing `agent/api.py` needs no Neo4j (the pipeline
  is built on first use), so this is rarely the environment. It usually means a module moved:
  the steps are in `agent/stages/`, the scripts in `agent/scripts/ops/` and
  `agent/scripts/evals/`, the test helpers in `tests/support/`.
- **Assertion failure** — a real regression. Investigate.
