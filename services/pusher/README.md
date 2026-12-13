# pusher

Turns what a promoter sends into event drafts, and writes an event to the graph
when the promoter confirms it in the form. Internal on :8003, reached only
through the gateway.

The chat only drafts. A voice note, a flyer photo, a PDF or a DOCX becomes text
first. A model extracts the drafts from the text, and the promoter checks each
one in a form. `POST /validate-event` is the only route that creates an event,
and every write goes through `laiive_shared.neo4j_writer`. The server keeps no
state: the browser sends the whole conversation with every turn.

Endpoints: `POST /chat/stream` (the submission chat, as a stream of server-sent
events) · `POST /ingest` (voice, photo or document into text) ·
`POST /validate-event` (publish a draft the form approved) ·
`PATCH /events/{uid}`, `/venues/{uid}`, `/artists/{uid}` (edit what the graph
holds) · `POST /translate`, `POST /extraction-cases` (for the review boxes of
the admin console) · `GET /health` · `GET /livez`.

Run: `make start-pusher` at the repository root. By hand, from this folder:
`uv sync`, then
`uv run --no-sync python -m uvicorn agent.api:app --host 127.0.0.1 --port 8003 --reload`.
The root `.env` needs the Neo4j and OpenAI keys.

Tests: `cd services/pusher && uv run --no-sync python -m pytest -q -m "not integration"`.
The live extraction set calls a model and costs money: `make evals-pusher`,
which `evals/README.md` explains.

`CLAUDE.md` in this folder has the other commands, the layout, the conventions
and the traps.
