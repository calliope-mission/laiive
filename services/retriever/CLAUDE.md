# Retriever

FastAPI on Python 3.13, run with uv. The root `CLAUDE.md` says what the retriever is for. This file holds only what is specific to this folder.

## Commands

Run from `services/retriever`: `config.py` reads the root `.env` as `../../.env`.

- Dev server: `uv run --no-sync python -m uvicorn agent.api:app --host 127.0.0.1 --port 8002 --reload`. `/livez` answers without touching the graph.
- Unit suite: `uv run --no-sync python -m pytest -q -m "not integration"`. One file: add `tests/unit/test_router.py`.
- Graph tier: `uv run --no-sync python -m pytest -q -m "graph and not integration"`. It needs the frozen graph (`make test-graph-up` at the root) and skips without it.
- Lint: `uv run --no-sync ruff check .` and `uv run --no-sync ruff format --check .`.
- A script runs as a module: `uv run --no-sync python -m agent.scripts.evals.model_bench --list`.
- The live evals cost money and run from the root: `make evals`, `make bench`. `evals/README.md` explains them. A run that calls a model adds `--timeout=120`.

## Layout

- `agent/api.py`: the HTTP surface. `/chat/stream` enters through `Pipeline.run_turn` in `agent/pipeline.py`, the one entry of a chat turn. The lookups (`/events`, `/venues`, `/artists`) read `stages/executor.py` directly.
- `agent/stages/`: one module per step. A turn runs classifier, resolver, clarifier, router, executor, composer, in that order.
- `agent/tools/`: the safety guard (moderation and the injection screen). `agent/clients/`: the read-only Neo4j client. `agent/utils/llm_utils.py`: where the model clients of a turn are built. Two ops scripts, `backfill_genres.py` and `genre_tree.py`, build their own.
- `agent/scripts/ops/`: scripts that read or change the live graph (schema, backfills, the genre tree, the census). `agent/scripts/evals/`: eval runs, the model bench, the prompt optimizers, the feedback read, traces, the frozen embeddings.
- `evals/`: the datasets, the scorer (`checks.py`), the model list the bench reads (`models.toml`) and the generated output (`runs/`, `bench/`, `optimizer/`, git-ignored).
- `tests/unit/`: tests of single modules. `tests/cases/`: driven by `evals/datasets/`, directly or through the frozen graph. `tests/support/`: helpers that are not tests. `tests/conftest.py` stays at the top.

## Conventions

- The names in an ask (city, venue, artist) are checked against the graph in code first (`agent/stages/resolver.py`, difflib + Nominatim, 2026-10-14). Only a doubt code cannot settle (a name the graph holds as both an act and a venue, or under neither; a town nobody knows) goes to one small model call, `agent/stages/clarifier.py` (owner, 2026-10-18). Code owns every radius and date; the model only names things.
- An artist's name is looked for in the line-up and in the event's own name, by whole words: a "Candlelight: Coldplay" night is filed under its quartet or nobody. The nights the artist plays come first and the reply says the rest may be tributes (`agent/stages/executor.py`, 2026-12-29).
- A vibe ("something intimate") sorts what the other words find and never drops an event; the 0.70 threshold is only for a festival name the graph does not hold and for a vibe with nothing beside it (`agent/stages/router.py`, 2026-12-29).
- "Clubbing" is the genre `club-night` and DJs are `dj-set`: the stated format, or dance music when the format says nothing else (`DANCE_FORMATS` in `agent/stages/executor.py`, 2026-12-29). A kind of place ("clubs in Milano") stays `venue_type`.
- The reply's language is the message's; a message with none of its own ("Coldplay") takes the page's, sent by the chat as `language` (2026-12-29).
- No model writes Cypher (owner, 2026-12-17): the path was retired on 2026-12-28 after a month with none of 54 queries using it (`docs/plans/done/retrieval-accuracy.md` step 3). An ask the constraints cannot express, a count for one, gets the plain search.
- A new test goes in `unit/` unless it reads `evals/datasets/`.
- A prompt sits beside its `*_PROMPT_VERSION`. Change the prompt, bump the version, run the evals.
- A new eval suite is named in up to three places: `SUITES` in `tests/support/eval_collector.py`, the `evals` target in the root Makefile, and `ROLES` in `agent/scripts/evals/model_bench.py` if the bench should run it.
- `from evals.checks import ...` is the `evals/` folder of the service. `agent/scripts/evals/` is a different package that only holds scripts.

## Traps

- `/transcribe` needs `ffmpeg` on the PATH and answers 502 without it, on purpose: no cut, no paid call. The image has it, the dev box does not, so `tests/unit/test_audio.py` skips here and local voice input needs an install or the container.
- Importing `agent.api` must never need Neo4j: the pipeline is built on first use (`get_pipeline`). The import does start the Aura keep-alive thread, which sleeps six hours before its first read.
- `tests/conftest.py` blanks `INTERNAL_API_KEY`, the Supabase keys and Phoenix before the app is imported. Without that every request is a 403 and tests write real rows.
- Moved files find the service root by counting folders: `Path(__file__).resolve().parents[2]` under `tests/*/`, `parents[3]` under `agent/scripts/*/`. A file that moves needs its number changed.
- `SUITES` matches a test file by its name. Rename a `*_cases.py` file and its suite leaves the run rows without an error.
- `tests/support/manifest.py` names the module of each prompt (`PROMPTS`). Move a prompt and the manifest import fails.
- `ops/backfill_genres.py` and `ops/genre_tree.py` have no `--help`. `backfill_genres` with any argument but `--write` is a dry run against the graph the `.env` names, which is Aura. `genre_tree` takes `build` or `write`.
- Two scripts are also library code: `tests/support/graph_fixture.py` imports `ops/setup_schema.py`, and `tests/support/eval_collector.py` reads `PRICES` from `evals/traces.py`.
- The eval scripts import from `tests/support/` too: `model_bench.py` and `optimize_turns.py` read `graph_fixture.py`, and `optimize_turns.py` plays cases with `turns.py`. No test imports `optimize_turns.py`, so after a rename there check that it still imports.
- The image copies the whole folder, tests and evals included, and starts `agent.api:app`. `agent/api.py` keeps its place.
