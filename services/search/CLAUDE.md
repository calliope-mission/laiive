# Search

FastAPI on Python 3.13, run with uv, plus Prefect flows. The root `CLAUDE.md` says what the search service is for. This file holds only what is specific to this folder.

## Commands

Run from `services/search`: `config.py` reads the root `.env` as `../../.env`.

- Tests: `uv run --no-sync python -m pytest -q`. One file: add `tests/pipeline/test_pipeline_runs.py`. No test reaches a network: `tests/conftest.py` replaces every client.
- Lint: `uv run --no-sync ruff check .` and `uv run --no-sync ruff format --check .`.
- The service runs in a local Docker, never on Fly (owner, 2026-10-13): `make search-up` at the root builds it and starts it behind a local gateway. Its image carries headless Chromium for browser-only sources; give the container about 1 GB. Read the first trap before you start it.
- A pipeline stage by hand, with `make search-up` running: the root targets `make discover`, `make profile-sources`, `make collect`, `make agendas` and `make pipeline-eval`. Each runs `uv run --no-sync python -m flows.city_discovery <stage>`; `--help` lists the stages.
- A script runs as a module: `uv run --no-sync python -m agent.scripts.recheck_venue "<venue>"`. Both scripts write to a live system (Aura, Supabase), so the owner runs them. Of `agent.scripts.deep_search`, only `write --write` writes (to Aura), and only after the owner's OK. With no argument, `recheck_venue` only prints what it does.
- The evals call a model. `evals/README.md` has the commands and what a run costs.

## Layout

- `agent/api.py`: the app. It serves the sweep, its reports, the backfill and the stats, and mounts `agent/pipeline/routes.py` under `/discovery`.
- `agent/sweep.py`: the city sweep (`sweep_city`). It searches with `tavily.py` and reads each page with `page_reader.py`. Around it: `browser.py` reads the pages only a browser can, `preparse.py` resolves a club calendar's dates in code, `learning.py` ranks sources and queries, `reports.py` keeps the reports in Supabase, `pages.py` the text of the pages behind each one in `data/sweep_pages/`, `stats.py` feeds the admin dashboard, `address_lookup.py` finds a venue's street address.
- `agent/graph.py`: the only door to the graph. Writes go through `laiive_shared.neo4j_writer`.
- `agent/pipeline/`: the city discovery pipeline. Six stages: `discover`, `profiling`, `collect`, `agendas`, `extract`, `evaluate`. Seven modules serve them: `city_profile` (what `agent/cities/<city>.json` holds), `registry`, `runs`, `review`, `dataset`, `providers`, `store`.
- `agent/scripts/`: two owner-run scripts, and `deep_search/`, the merge, review and write steps of the weekly deeper search with one rules file per city (`docs/plans/deeper-searches.md`). No `ops/` folder before three scripts of that kind exist (`openspec/specs/repo-structure/spec.md`).
- `flows/`: Prefect flows. They are HTTP clients of the gateway and import nothing from `agent/`. `serve.py` holds the schedules. `city_discovery.py` is also the command behind the make targets.
- `evals/`: one folder per study, with its inputs, its truth, its runner and a `results/` folder for what the runner writes. All of it is tracked.
- `tests/`: `conftest.py` and ten test files at the top, the sixteen pipeline tests in `tests/pipeline/`. `tests/fixtures/` holds six recorded provider answers that five of those read.
- `data/`: the flyer dataset, the deeper searches' work folders and the sweeps' page text. Git-ignored, and mounted into the container.

## Conventions

- Sweeps write their "new" candidates to the graph as soon as they finish (2026-10-08); the dedup marks and the writer's probe guard against duplicates. `SEARCH_SWEEP_AUTO_WRITE=false` puts them back to dry-run with human approve.
- A new module-level client (HTTP, OpenAI, Anthropic, Neo4j) is patched in `tests/conftest.py` and added to the list at its top. Without that the tests call the real service.
- In the pipeline, code owns every date, radius and dedup decision. The models only read.
- Every provider call of the pipeline happens inside a `runs.Run`. It is the run's row and the budget guard at once.
- A stage answers 202 with a job row and runs in a background task: a plain `def`, never `async def` around blocking work.
- A prompt sits beside its `*_PROMPT_VERSION`: two in `agent/page_reader.py`, one in `agent/pipeline/extract.py`. Change a prompt, bump its version. The two eval studies cover the page reader only: run them after a change there. No study covers the caption prompt of `pipeline/extract.py`.
- A new city is a new file in `agent/cities/`, not new code.

## Traps

- Starting the app writes to Supabase: it marks every report still `running` as failed (`_lifespan` in `agent/api.py`). Never start a second copy, on the host or in Docker, while a sweep runs.
- "Discovery" means the pipeline only. The sweep was `agent/discovery.py` until 2026-12-11, and the plans under `docs/plans/done/` keep the old names.
- No module is named "extraction" any more: the page reader is `agent/page_reader.py`. The word is still a setting (`extraction_model`), a column of the review row, and stage 4 (`pipeline/extract.py`).
- Two imports carry another name on purpose. `agent/api.py` imports `sweep` as `city_sweep`, because its route handler is named `sweep`. Five pipeline modules import `city_profile` as `profiles`, because they hold a `profile` variable.
- No `__init__.py` under `tests/`: the tests import helpers with `from conftest import ...`, and a test file name must be unique across both folders.
- `tests/conftest.py` blanks `INTERNAL_API_KEY` and sets a dummy Tavily key before the app is imported.
- An empty variable in the shell outranks the `.env` file. A hand-run script that needs `ANTHROPIC_API_KEY` loads the root `.env` with `override=True`; `config.py` says why.
- A running `flows/serve.py` keeps the entry points it registered. Restart it after a flow file is renamed.
- The eval runners need `PYTHONPATH=.`, and a run rewrites its tracked `results/` folder. Read `git diff` afterwards, then commit or restore.
- The image copies the whole folder without `tests/`, `evals/` and `data/`, installs no Prefect, and starts `agent.api:app`. `agent/api.py` keeps its place.
