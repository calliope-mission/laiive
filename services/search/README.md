# search

Admin-triggered internet event discovery (Phase 5). Internal on :8004, reached
only via the gateway's `/api/admin/search/*` (admin JWT).

Pipeline: Tavily search per city → LLM extraction (`gpt-4o-mini`, `gpt-4o`
fallback) → dedup against the graph (identity probe + vector similarity) →
dry-run report persisted in Supabase `search_reports`. `POST /reports/{id}/approve`
replays the stored report through `laiive_shared.neo4j_writer` with
`source='admin_search'` — the only write path. Since 2026-10-08 a finished
sweep takes that path by itself for the candidates its dry run marked `new`;
`SEARCH_SWEEP_AUTO_WRITE=false` puts sweeps back to dry-run with a human approve.

Endpoints: `POST /sweep` · `GET /reports` · `GET /reports/{id}` ·
`POST /reports/{id}/approve` · `POST /reports/{id}/dismiss` · `POST /backfill`
(embeddings + venue locations, bounded) · `GET /stats` · `GET /health`.

Run: `make search-up` at the repository root builds the image and starts the
service behind a local gateway; the service never goes to Fly. The root `.env`
needs `TAVILY_API_KEY`, the Supabase service-role key, and the Neo4j and OpenAI
keys. Tests: `cd services/search && uv run --no-sync python -m pytest -q`.
`CLAUDE.md` in this folder has the other commands, the layout and the traps.

## Prefect flows (Phase 5b, D17)

`flows/` are thin HTTP clients of the public gateway — they sign in as a
Supabase admin service account (password grant per run) and never reach this
service or the graph directly. `city_sweep` (weekly, one task per city, a
markdown artifact per run) and `backfill` (weekly).

**Scheduling runs via `flows/serve.py`**, not `prefect deploy` — the scheduling
rethink (2026-08-17): a managed work pool has no private networking
and needed a public gateway URL plus a `github-laiive-pat` Secret block, neither
of which exist pre-deploy. `serve()` registers the deployments' cron schedules
with Prefect Cloud and then blocks in this process, executing runs locally
against whatever `GATEWAY_URL` resolves to. No work pool, no worker, no PAT, no
image.

Setup, in order:

1. Provision the service account (writes to Supabase — owner runs it):
   `uv run --env-file ../../.env python -m agent.scripts.create_admin_user --email <email>`
2. Either set env vars directly (`GATEWAY_URL`, `SUPABASE_ADMIN_EMAIL`,
   `SUPABASE_ADMIN_PASSWORD`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` — root
   `.env` already has all of these), or put the non-secret ones in Prefect
   Variables (`laiive_gateway_url`, `laiive_supabase_url`,
   `laiive_supabase_publishable_key`) and the credentials in Secret blocks
   (`supabase-admin-email`, `supabase-admin-password`) — env wins when both are
   present.
3. `uv run --group flows python flows/serve.py`, with the gateway
   and this service running. Long-lived process; run it
   under whatever keeps a process alive on your box (systemd, a compose
   `restart: unless-stopped` service, `pm2`, ...).

**Verified live 2026-08-17**: `serve()` registered `city-sweep-weekly` and
`backfill-nightly` in Prefect Cloud; `prefect deployment run
'backfill/backfill-nightly'` from a second shell created a Cloud flow run that
the local `serve()` process picked up, executed against the local gateway, and
completed in ~7s — the whole point of the rethink, proven end to end. Those
were the names of that day. Today `serve.py` registers five deployments, which
is all Prefect Cloud's free plan holds. `city-sweep/weekly` carries the eleven
city sweeps as its schedules, three hours apart (the `WEEKLY_SWEEPS` table):
on Wednesday from 04:00 `bergamo-province-weekly`, `torino-province-weekly`,
`marseille-weekly`, `san-francisco-weekly`, `london-weekly`, `girona-weekly`
and `madrid-weekly`; on Thursday from 04:00 `barcelona-weekly`,
`milano-weekly`, `lisboa-weekly` and `porto-weekly`. Beside it
`backfill-weekly` (Monday 04:30), Europe/Madrid, and the three schedules of
the city discovery pipeline listed below.

Ad hoc local run without touching schedules: `uv run --env-file ../../.env`
with the same env vars, then `python flows/city_sweep.py` directly.

## City discovery pipeline (docs/plans/city-discovery-pipeline.md)

Finds a city's live-music sources, picks each one's channel, collects their
Instagram posts twice a week and their dated web agendas once a week, reads
caption, flyer and page into review items, and keeps the books. Everything under `/discovery/*` (admin only through the
gateway), code in `agent/pipeline/`, one data file per city in `agent/cities/`.
A stage answers 202 with a job row (`discovery_runs`) the caller polls.

- `POST /discovery/discover` {city, mode intense|review} · `POST /discovery/profile`
  · `POST /discovery/collect` · `POST /discovery/agendas` ·
  `GET /discovery/eval?city=&days=&week=` ·
  `GET /discovery/runs[/{id}]` · `GET|POST /discovery/review/...` (the queue, the
  decisions, missed events, the source registry).
- Root `.env`: `SERPAPI_API_KEY`, `APIFY_TOKEN`, `ANTHROPIC_API_KEY` (all optional:
  a stage without its key refuses to run). Settings: `SEARCH_FLYER_READ`
  (`needed`, the default, or `always`), `SEARCH_TRUSTED_CONFIDENCE` (0.9), `SEARCH_BUDGETS` (a JSON
  object over `agent/pipeline/runs.py` BUDGETS), `SEARCH_DATA_DIR` (the flyer
  dataset folder; `./services/search/data` is the compose volume).
- From the laptop, with `make search-up` running: `make discover MODE=intense`,
  `make discover`, `make profile-sources`, `make collect`, `make agendas`,
  `make pipeline-eval` (`CITY=bergamo` by default). The reviews are `/admin/reviews` (events, sources, runs) on the
  local frontend against the local gateway.
- Schedules: `flows/serve.py` registers `bergamo-collect` (Tuesday and Friday
  09:00), `bergamo-agendas-weekly` (Wednesday 09:00) and
  `bergamo-evaluate-weekly` (Monday 08:00), Europe/Rome. The discovery review
  of the 1st of every second month is a hand run, `make discover`: the free
  plan had no room for it. They fire only while
  `serve.py` and `make search-up` are up. To keep `serve.py` alive on the
  laptop, the owner registers it once with Windows Task Scheduler (run from
  the repo root; a hidden PowerShell at logon, restarted if it dies, run as
  soon as the laptop is awake again). The task keeps the folder it was
  registered from: after the repository moves, register it again.

  ```powershell
  $root = (Get-Location).Path
  $action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -Command `"Set-Location '$root\services\search'; uv run --no-sync python flows/serve.py *>> data\serve.log`""
  $trigger = New-ScheduledTaskTrigger -AtLogOn
  $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 5) -ExecutionTimeLimit ([TimeSpan]::Zero)
  Register-ScheduledTask -TaskName "laiive flows" -Action $action -Trigger $trigger -Settings $settings
  Start-ScheduledTask -TaskName "laiive flows"
  ```

  `Unregister-ScheduledTask -TaskName "laiive flows" -Confirm:$false` removes it.
