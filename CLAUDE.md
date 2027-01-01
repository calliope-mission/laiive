# CLAUDE.md

## Project
- What it is: laiive, a chat that answers "what can I do tonight?" for live music, over a Neo4j graph.
- Stack: Python services (FastAPI, uv), Fastify + TS gateway, Vite + React SPA, Neo4j Aura, Supabase, Redis. Fly.io + Cloudflare Pages.
- Main folders. Each has its own `CLAUDE.md` with its commands, conventions and traps: read it before working there.
  - `frontend` (8081, the web app: chat, admin console, promoter and account pages).
  - `services/gateway` (port 8000, the only public surface: Supabase JWT auth, rate limits, injects `X-User-Id`/`X-User-Role`/`X-Internal-Key`).
  - `services/retriever` (8002, reads the graph to answer a chat turn, through `agent/pipeline.py`).
  - `services/pusher` (8003, writes events via `/validate-event`). `services/search` (8004, sweeps and the city discovery pipeline; it runs in a local Docker only, never on Fly: owner, 2026-10-13).
  - `services/shared`: the contract. SSE protocol + TS mirror `ts/protocol.ts` (never redeclare in the frontend) and `neo4j_writer.py`, the only graph write path.
- Where each kind of file goes and how the repository may grow: `openspec/specs/repo-structure/spec.md`. Read it before adding a folder.
- Root `.env` only, loaded as `../../.env`, so run Python from inside `services/<svc>`. Deploy runbook: `docs/deploy.md`.

## Commands
- Install: `cd services/<svc> && uv sync` / `cd frontend && npm install`
- Run, test and lint one component: the commands are in its `CLAUDE.md`. Python tools run as `uv run --no-sync python -m <tool>` (bare `uv run uvicorn` and `uv run pytest` fail here).
- `make check` is the whole gate (hooks over the tree, typecheck, lint, build, every unit suite, the graph tier); the pre-push hook runs it, run it by hand before a PR.
- Lint/format: pre-commit (ruff, ruff-format, commitizen).
- Machine gotchas (ports, uv, DNS, commits): `docs/dev-box.md`. Read it when a command fails strangely.

## Rules
- Run tests before saying a task is done, and `make check` before opening a PR.
- Keep changes small and focused on the current plan step.
- Ask before deleting files, adding dependencies, or changing the roadmap order.
- Propose a plan before implementing. Explain tradeoffs when there is a real design choice.
  Micro changes skip this (see "Micro changes").
- Never `async def` around blocking work in anything that yields SSE frames.
- Never read `.history/` or `docs/pm-log.jsonl`.
- Supabase writes and tag deletion or force-push: hand me the command. Aura writes need my OK.
- A change that stores a new kind of personal data, adds a company that handles it, or changes how long
  it is kept also changes the privacy page: `frontend/src/i18n/privacy.ts`, five languages, and its date.

## Git
- `develop` is the trunk; `main` is production. Branch `<type>/<kebab-desc>` from `develop`, PR to `develop`.
- Conventional Commits, lowercase subject, body says why, `Refs: #123`. Merge commits, never squash.
- Release: release PR -> `make release` -> deploy -> merge `main` back into `develop` locally, never as a PR (PR #66 deleted `main`).
- PRs go to `origin` (`calliope-mission/laiive`). Never push to the `laiive` remote. Commit with explicit paths.

## Roadmap and plans
- `docs/ROADMAP.md` is the roadmap. I own the step order. Never change it without asking.
- Plans live in `docs/plans/`. One file per feature or fix, starting with:
  ```yaml
  ---
  status: todo | active | blocked | done
  step: <roadmap step slug>
  next: <one line>
  ---
  ```
- Before working: read the plan for the task. If there is none, create one and ask me which roadmap step it belongs to.
- `step: urgent-product-fix` is my label for an urgent small plan that fits no roadmap step. It is not in the roadmap list on purpose.
- After each finished step: tick it, update `status` and `next`, write down any decision taken.
- When a plan is finished: set `status: done` and move it to `docs/plans/done/`.
- `/roadmap` refreshes the status section of `docs/ROADMAP.md`.

## Micro changes
- A micro change needs no plan file and no roadmap step: a fast debug, a copy or style tweak,
  a one-spot fix. Do it straight away, then tell me what changed.
- It is micro only if it is about 3 files and 40 lines or less, has no real design choice, and
  touches no schema, protocol, auth, money, or Supabase/Aura writes. Otherwise it needs a plan.
- Commit as usual; the body starts with `micro:` and says why. Tests still run before "done".
- When I say "micro" or "quick", treat it as micro unless it breaks the limits above; then say so.

## Tracking files
- The only tracking files are: this file, `docs/ROADMAP.md`, and `docs/plans/`.
- Do not create handoff, status, summary, audit, or report files. Put that information in the plan or in "Decisions" below.

## Decisions
- Budget $30-50/month all-in: Aura Free (auto-pauses), Supabase free, mini-first models.
- Aura Free pauses after three idle days and drops off DNS while paused: from 2026-11-14 to
  2026-11-18 every chat answered "graph unavailable" until the owner pressed Resume. The
  retriever reads `RETURN 1` every 6 hours (`agent/api.py`, owner 2026-11-18) so the pause
  never comes from idleness again; if it pauses now, the retriever itself was down.
- Ownership decides who may edit, never who may create.
- Chat-only, no crawlable pages yet.
- The pmctl project tracker is retired (2026-10-04). `docs/pm-log.jsonl` is history only.
- Archive branches, never build on them: `legacy/pre-refactor`, `experiment/k3s`.
- Production is traced (owner, 2026-10-28; replaces "traces stay local" of 2026-10-16). The
  retriever and pusher post OTLP to the gateway's inbox (`/api/otlp/v1/traces`, internal key),
  which keeps it in Supabase `trace_batches`; `make traces` replays it into the laptop's Phoenix
  (`localhost:6006`) as `prod-laiive-*` and writes Phoenix's daily costs to `daily_costs` for the
  admin console. Costs come from Phoenix, never the OpenAI billing API. Local runs still send
  straight to the host's Phoenix; compose services reach it through `host.docker.internal`
  (a container left on the `.env` default posts to its own localhost and its spans vanish).
  The retriever's `LANGFUSE_*` Fly secrets are leftovers from before Phoenix.
- No GitHub Actions (2026-10-17): the Free plan's 2,000 minutes went in two weeks of October on a
  private repo and the owner does not pay GitHub. The workflows and the dependency-graph
  auto-submission are gone. The rulesets on `develop` and `main` do apply (seen 2026-12-22): PR only,
  no delete, no force-push. They must require no status check: nothing runs one, so every PR would
  block. The gate
  runs here: pre-commit on commit, commitizen on the message, `make check` on push and before a PR.
  Never propose a workflow, a schedule or a repo secret.
- Earlier decisions (D1-D19): `docs/plans/done/foundation-refactor.md`.
- A decision about one component is in that component's `CLAUDE.md`. A structural decision, or an
  exception to the layout spec, is a numbered file in `docs/adr/`.

## How to write final responses
- Plain English. Short sentences. Bullet points.
- Clear structure: what changed, what is next, what is worth to put atention to, what I must decide.
- Put in [brackets] what I should know or need to learn.
- This applies to final responses only, not to code, commits, or plan files.
