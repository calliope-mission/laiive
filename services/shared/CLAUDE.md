# Shared

A Python library, `laiive_shared`, and one TypeScript file. The three Python services install it; it is never deployed. The root `CLAUDE.md` says what it is for. This file holds only what is specific to this folder.

## Commands

Run from `services/shared`. Nothing here reads the `.env`.

- Tests: `uv run --no-sync python -m pytest -q`. One file: add `tests/test_ts_contract.py`.
- Lint: `uv run --no-sync ruff check .` and `uv run --no-sync ruff format --check .`.

## Layout

- `laiive_shared/protocol.py`, `cards.py`, `checks.py`: the Python side of the wire protocol. `ts/protocol.ts` is its TypeScript mirror, which the frontend reads through the `@shared` alias.
- `laiive_shared/neo4j_writer.py`: the only code that writes events, venues, artists, cities and genres to the graph. Around it: `normalize.py` holds the identity keys it merges on, `embedding_text.py` the text each embedding is made from, `geocode.py` and `geocode_store.py` the Nominatim geocoder and its cache.
- Four model calls that two services share: `flyer.py`, `speech.py`, `language.py`, `genres.py`. `llm.py` holds the sampling arguments and `drafts.py` turns a model's JSON into drafts.
- What every service mounts: `health.py` (`/livez`), `internal_auth.py` (the internal key), `request_id.py`, `tracing.py`, and `serve.py`, the listener the images start.
- `testing.py`: the fake Neo4j session that the tests of the pusher, of search and of this folder replay the writer against.
- `tests/`: flat, nineteen test files.

## Conventions

- Nothing here imports a service, builds a model client, or reads a key or the environment. The caller passes in the model client, the embedding function, the geocoder and the settings.
- A service writes to the graph only through the writer, which it calls from its own `agent/graph.py`.
- A change to a model that `tests/test_ts_contract.py` mirrors changes `ts/protocol.ts` in the same commit. A new payload model also goes into `MIRRORED_MODELS` in that test, and a new event name into `SSE_EVENTS` in the TypeScript file.
- What a field may hold is in `checks.py`, and the writer applies it to every create and edit: a text past its limit is cut with a warning, never refused; a ticket link that is no web address is refused to a promoter and left out of a sweep's night.
- Wire names are snake_case on both sides. The frontend imports the types from `ts/protocol.ts` and never declares its own copy.
- A public name that services import from the package top is listed in `laiive_shared/__init__.py`. The rest is imported from its module, such as `laiive_shared.geocode`.

## Traps

- The parity test compares field names only, for 17 models, plus the event names. A changed type or a changed optional mark passes it. Eight interfaces in `ts/protocol.ts` have no Python model, so nothing checks them; the layout spec lists them under "Open questions".
- `testing.py` answers by matching text in the writer's queries, mostly the `RETURN` columns. Change a `RETURN` in `neo4j_writer.py` and the fake answers with an empty row, in three test suites. Change both files together.
- The services install this folder as an editable package, so an edit here changes what their tests run at once. Run their suites too: `make test-all` at the root.
- A dependency added to `pyproject.toml` here belongs in the lock file of every service. Relock each one, or its image build stops at `uv sync --locked`.
- `serve.py` starts `/app/.venv/bin/uvicorn`, a path that exists only inside the images. Locally a service runs `python -m uvicorn`.
- `setup_tracing` runs at module scope of a service's `agent/api.py`, before the first model call. It patches the `openai` and `anthropic` modules, not a client.
- `install_internal_auth` with an empty key checks nothing: that is the local and the test path. `/livez` and `/health` are never checked.
- `tests/` holds nineteen test files. Past twenty, the layout spec asks for sub-folders.
- `geocode_city` in `geocode.py` takes Nominatim's first settlement answer. For "Vitrolles" that is the village in the Hautes-Alpes (05110), not the town by Marseille (13127). So in the graph the City node, its four venues and seven events sit 150 km out, and every venue answer there is refused as too far (found 2026-11-20). Left for now (owner, 2026-11-20). The fix: prefer a city or town over a village or hamlet among the settlement answers, under a new cache key, then one repair sweep.
- An event whose venue is in another town than its city is hidden (`status: cancelled`), never re-pinned. The writer refuses such a pin by design (three Torino rows of the 2026-11-19 approve, owner 2026-11-20).
