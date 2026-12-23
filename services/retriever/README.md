# retriever

Answers a chat question from the event graph. Internal on :8002, reached only
through the gateway. The service only reads the graph: its Neo4j client is
read-only.

A turn runs six steps, one module each in `agent/stages/`: classifier, resolver,
clarifier, router, executor, composer. A model turns the question into
constraints. Code checks the names in it, picks the query and runs it. A model
writes the answer. The event cards come from the graph, never from a model.
Four more model calls sit around these: a moderation call before the
classifier, beside an injection check in code; the clarifier, for a name that
code cannot settle; the query builder, for a rare kind of question; and the
embedding of the question, for the search by meaning. A query that a model
wrote passes a guard and runs read-only.

Endpoints: `POST /chat/stream` (the chat, as a stream of server-sent events) ·
`GET /events` (cards by uid) · `GET /venues`, `GET /artists` (by name or uid) ·
`POST /transcribe` (speech to text for the chat's voice input) ·
`GET /admin/graph-stats` (counts for the admin console) · `GET /health` ·
`GET /livez`.

Run: `make start-retriever` at the repository root. By hand, from this folder:
`uv sync`, then
`uv run --no-sync python -m uvicorn agent.api:app --host 127.0.0.1 --port 8002 --reload`.
The root `.env` needs the Neo4j and OpenAI keys.

Tests: `cd services/retriever && uv run --no-sync python -m pytest -q -m "not integration"`.
The graph tier needs the frozen graph: `make test-graph-up` at the root. The
live evals call models and cost money: `make evals` and `make bench`, which
`evals/README.md` explains.

`CLAUDE.md` in this folder has the other commands, the layout, the conventions
and the traps.
