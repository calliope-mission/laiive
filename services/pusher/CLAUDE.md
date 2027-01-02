# Pusher

FastAPI on Python 3.13, run with uv. The root `CLAUDE.md` says what the pusher is for. This file holds only what is specific to this folder.

## Commands

Run from `services/pusher`: `config.py` reads the root `.env` as `../../.env`.

- Dev server: `uv run --no-sync python -m uvicorn agent.api:app --host 127.0.0.1 --port 8003 --reload`. `/livez` answers without touching the graph. `/health` makes one round trip to Aura.
- Unit suite: `uv run --no-sync python -m pytest -q -m "not integration"`. One file: add `tests/test_conversation.py`.
- Lint: `uv run --no-sync ruff check .` and `uv run --no-sync ruff format --check .`.
- The script runs as a module: `uv run --no-sync python -m agent.scripts.extraction_cases --help`. Its three commands (`seed`, `add`, `export`) read or write Supabase with the owner's key, so the owner runs them.
- The live extraction set costs money and runs from the root: `make evals-pusher`. `evals/README.md` explains it.

## Layout

- `agent/` is flat on purpose: five modules and one script. No folder for the steps before three step modules exist (`openspec/specs/repo-structure/spec.md`).
- `agent/api.py`: the HTTP surface. There is no single entry module: each handler calls the module that owns the work.
- `agent/conversation.py`: one turn of the submission chat (`process_turn`) and the walk through a set of events. `agent/converters.py`: the extraction and refine prompts, and image and document into text. A promoter's recording never comes here: the page sends it to the public chat's `/api/transcribe`, which pays for 90 seconds at most. `audio_to_text` serves the extraction set only.
- `agent/graph.py`: the only door to the graph. It owns the Neo4j driver, the embeddings client and the geocoder. Every write goes through `laiive_shared.neo4j_writer`.
- `agent/push_records.py`: one row per write attempt in Supabase `push_records`.
- `agent/scripts/extraction_cases.py`: moves the extraction set between its dataset file and the admin console.
- `evals/`: `datasets/extraction/` is the labelled extraction set, read live by `tests/test_extraction_cases.py`. `datasets/refine/` is what one message may do to an open form, read live by `tests/test_refine_cases.py`. `checks.py` holds the pass rules of both. `dedup_review.csv` is 52 labelled conversations still under review; no test reads it.
- `tests/`: flat, seven test files and `conftest.py`.

## Conventions

- The server keeps no state. The browser sends the whole conversation with every turn, and once a form is open the form itself, hand edits included: `walk`, a draft list and its cursor, with one draft for a single event.
- An open form is the draft. A message changes only the fields it speaks of (`refine_draft`): the model names them, code lays them over the draft, and `check_draft` corrects only those. The same message may change a night that waits behind the form, by its number in the set. One that is published it may not, and a change that fits two waiting nights changes neither: the chat asks.
- What one model call may cost is in `config.py`: its time limit, its retries, its longest answer. A new call passes all three. A slow model or an answer cut at its limit reaches the page as an error with a code (`timeout`, `too_long`), which the page words itself and which leaves the form as it was. Only the reading can fail a turn: a reply that fails (`_chat` gives "") still sends the form, and the page adds a line of its own. What one request may hold is in `agent/api.py` and `WalkInput`.
- The model writes `T00:00` both for midnight and for a text with no hour. The words of the text decide (`_stated_start`): without a midnight in them only the day is kept, `missing_required` counts `start_at` as missing, and the chat asks for the hour.
- The reply model is told what the message really changed (`_changed_note`). Without it the chat answers "done" to a change nobody made.
- The form is the only way to publish. `POST /validate-event` is the one route that creates an event; the chat never writes.
- The owner of a write is the gateway's `X-User-Id` header, never a field of the body.
- A new module-level client (OpenAI, Neo4j, HTTP, the geocoder) is patched in `tests/conftest.py` and added to the list at its top. Without that the tests call the real service.
- A model call, a geocode and a graph write all block. A handler hands them to `asyncio.to_thread` or `run_in_threadpool`.
- A prompt sits beside its `*_PROMPT_VERSION`: one in `agent/conversation.py`, two in `agent/converters.py`. Change a prompt, bump its version. The extraction and refine prompts have an eval: run `make evals-pusher` after a change there. Nothing measures the chat replies, the image prompt or the translate prompt.
- A `push_records` row that fails to write never fails the submission. `/health` reports how many failed.

## Traps

- Importing `agent.api` builds three OpenAI clients, the Neo4j driver and the geocoder, and `config.py` exits when a required key is missing. So a test run needs the keys too, real or not.
- `tests/conftest.py` blanks `INTERNAL_API_KEY`, the Supabase keys and Phoenix before the app is imported. Without that every request is a 403 and a write test inserts a real row.
- A date in a fixture is built from today (`SOON` in `tests/conftest.py`). A fixed date ends up in the past, and the correction layer then questions it.
- `agent/scripts/extraction_cases.py` is also library code: `agent/api.py` imports it for `POST /extraction-cases`. It finds the dataset by counting folders (`parents[2]`), so a move needs that number changed.
- `refine_draft` returns the draft unchanged when the model's reply does not parse: a model swap that breaks the reply format loses what the promoter wrote with only a warning in the log. The extraction raises `UnreadableAnswer` instead, because "no events" would open a blank form.
- A waking Aura fails the first write. `agent/graph.py` retries once on a fresh driver, which is safe because the writer merges by identity. A second failure is a 503, not a 500. When the first try was written and only its answer was lost, the second one meets its own night, by its uid, and `graph.write_event` answers "created".
- The geocode cache is `.geocode_cache.json` in the folder the service starts in, unless `REDIS_URL` is set. It is git-ignored.
- The image copies the whole folder, tests and evals included, and starts `agent.api:app`. `agent/api.py` keeps its place.
