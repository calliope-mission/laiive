---
status: todo
step: supply
next: owner's saved tasks below, then start serve.py against the local gateway
---
# Scheduler

`services/search/flows/serve.py` is not running, so no sweep schedule fires.

## Owner, saved for later (2026-10-14)
- [ ] Root `.env`: `GATEWAY_URL=http://127.0.0.1:8000` (it still points at Fly, so every
      Prefect run fails until this changes).
- [ ] Retry `make fly-deploy-gateway` (it failed on a DNS lookup of `api.depot.dev`, which
      resolves now), then `flyctl apps destroy laiive-search`.
- [x] Merge #166 (Marseille plan closed) and #167 (`make search-up`). Both in `develop`
      (2026-10-14, released as v0.10.0).
- [ ] Decide whether `serve.py` sweeps Marseille too; today it schedules Bergamo and Torino.

## Steps
- [ ] Run `serve.py` with `GATEWAY_URL=http://127.0.0.1:8000` in the root `.env` and
      `make search-up` running: search is local only (2026-10-13), so the Fly gateway
      cannot reach it. Checked 2026-10-14: an admin JWT through the local gateway gets 200.
- [ ] On first run, delete the stale `backfill-nightly` deployment in Prefect Cloud by hand.
- [ ] Per-city schedules and priorities, report retention, an alert when sweep quality drops
      below the baselines in `evals-and-monitoring.md`.
- [ ] Optional: containerize `serve.py`, or move `prefect.yaml` to a managed pool.
