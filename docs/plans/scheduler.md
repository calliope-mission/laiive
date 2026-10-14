---
status: todo
step: supply
next: start services/search/flows/serve.py against the local gateway
---
# Scheduler

`services/search/flows/serve.py` is not running, so no sweep schedule fires.

## Steps
- [ ] Run `serve.py` with `GATEWAY_URL=http://127.0.0.1:8000` in the root `.env` and
      `make search-up` running: search is local only (2026-10-13), so the Fly gateway
      cannot reach it. Checked 2026-10-14: an admin JWT through the local gateway gets 200.
- [ ] On first run, delete the stale `backfill-nightly` deployment in Prefect Cloud by hand.
- [ ] Per-city schedules and priorities, report retention, an alert when sweep quality drops
      below the baselines in `evals-and-monitoring.md`.
- [ ] Optional: containerize `serve.py`, or move `prefect.yaml` to a managed pool.
