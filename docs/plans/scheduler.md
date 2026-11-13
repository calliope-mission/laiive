---
status: blocked
step: supply
next: owner runs `prefect cloud login` (the saved key gets 401), then Start-ScheduledTask -TaskName "laiive flows"
---
# Scheduler

`services/search/flows/serve.py` is not running, so no sweep schedule fires.

## Owner, saved for later (2026-10-14)
- [x] Root `.env`: `GATEWAY_URL=http://127.0.0.1:8000` (it still points at Fly, so every
      Prefect run fails until this changes). Done 2026-10-14. Only the flows read this
      variable: it says which gateway the sweeps knock on, nothing else moves.
- [x] Retry `make fly-deploy-gateway` (it failed on a DNS lookup of `api.depot.dev`, which
      resolves now), then `flyctl apps destroy laiive-search`. Done 2026-10-14: gateway
      release v25 carries no `SEARCH_URL`; `laiive-search` is gone from Fly.
- [x] Merge #166 (Marseille plan closed) and #167 (`make search-up`). Both in `develop`
      (2026-10-14, released as v0.10.0).
- [x] Decide whether `serve.py` sweeps Marseille too; today it schedules Bergamo and Torino.
      Owner, 2026-10-14: yes. `marseille-weekly`, Wednesday 10:00, one city in French
      (branch `feat/marseille-schedule`). The extractor's date check now reads the French
      months and weekdays it missed (the Marseille plan's condition for a French schedule).
- [x] Owner: a scheduled sweep auto-writes its "new" candidates to Aura (`SEARCH_SWEEP_AUTO_WRITE`,
      global). The hand-run Marseille sweeps were curated first: the 2026-10-13 Tavily dry run
      had 63 "new" of which 12 were worth writing (Paris pages, comedy, other cities). Decide
      before the first Wednesday: accept that, or a per-deployment dry run (an `auto_write`
      field on the sweep request, Marseille off, approve by hand from the report).
      Owner, 2026-10-14: accept it; review the weekly report after each run.

## Steps
- [ ] Run `serve.py` with `make search-up` running: search is local only (2026-10-13), so
      the Fly gateway cannot reach it, and the root `.env` now points the flows at the
      compose gateway. Checked 2026-10-14: an admin JWT through the local gateway gets 200.
      Owner, 2026-11-12: "start it". The "laiive flows" Task Scheduler task is registered
      (services/search/README.md: at logon, restarted if it dies, log in
      `services/search/data/serve.log`). Its first start stopped on Prefect Cloud's 401:
      the saved API key is no longer valid. Blocked on the owner's `prefect cloud login`,
      then `Start-ScheduledTask -TaskName "laiive flows"`.
- [ ] On first run, delete the stale `backfill-nightly` deployment in Prefect Cloud by hand,
      and `torino-province-weekly`, `marseille-weekly`, `san-francisco-weekly` (nothing
      serves them since 2026-11-12, so they only show Late).
- [ ] Per-city schedules and priorities, report retention, an alert when sweep quality drops
      below the baselines in `done/evals-and-monitoring.md`.
- [ ] Optional: containerize `serve.py`.

## Decisions
- Bergamo only (owner, 2026-11-12: "dont use credits for marseille, neither girona sweep,
  neither torino sweep in prefect (we will focus on bergamo by now)"). `serve.py` keeps the
  Bergamo province sweep, the weekly backfill and the Bergamo discovery flows; the Torino,
  Marseille and San Francisco sweeps are out of it (San Francisco by the same reason, it was
  not named). Girona was never scheduled: it is swept by hand. A city comes back as one
  `to_deployment` block in `serve.py`.
  Confirmed (owner, 2026-11-13): San Francisco stays out; the weekly backfill keeps running
  as it is.
- Marseille auto-writes like the Italian provinces (owner, 2026-10-14): the weekly report is
  the review surface, a wrong row is removed after the fact rather than approved before.
- The Fly gateway stays the public gateway (owner, 2026-10-14). The compose gateway that
  `make search-up` starts next to the search container is only the admin door for the
  flows; the flows keep calling a gateway, never the search service directly.
