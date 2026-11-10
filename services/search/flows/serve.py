"""Run the schedules from this machine, Prefect Cloud only sees the calendar.

A `prefect deploy` with a `git_clone` pull step needs a managed work pool, which
has no private networking — so it needed a public gateway URL and a `github-laiive-pat`
Secret block neither of which exist yet (Phase 6 rethink, handoff.md). `serve()`
needs none of that: it registers the deployments' schedules with Prefect Cloud
and then blocks, executing runs in this process against whatever `GATEWAY_URL`
resolves to (default `http://127.0.0.1:8000`, i.e. the local stack). No work
pool, no worker, no image, no PAT — the trade-off is that schedules only fire
while this process and the stack are up; a missed run shows Late in the Cloud UI.

Same dual-import guard as city_sweep.py / backfill.py: Prefect (and a bare
`python flows/serve.py`) can load this as a top-level module with either
`flows/` or its parent on sys.path.
"""

try:
    from flows.backfill import backfill
    from flows.city_sweep import (
        BERGAMO_PROVINCE,
        MARSEILLE,
        SAN_FRANCISCO,
        TORINO_PROVINCE,
        city_sweep,
    )
    from flows.discovery import (
        agendas_city,
        collect_city,
        discover_city,
        evaluate_city,
    )
except ImportError:
    from backfill import backfill  # type: ignore[no-redef]
    from city_sweep import (  # type: ignore[no-redef]
        BERGAMO_PROVINCE,
        MARSEILLE,
        SAN_FRANCISCO,
        TORINO_PROVINCE,
        city_sweep,
    )
    from discovery import (  # type: ignore[no-redef]
        agendas_city,
        collect_city,
        discover_city,
        evaluate_city,
    )

from prefect import serve
from prefect.schedules import Cron

if __name__ == "__main__":
    serve(
        # One deployment per province rather than one sweep of both: the flow
        # runs its cities sequentially at minutes each, so twenty towns in one
        # run is over an hour in which any failure is reported against a single
        # run. Split, each province gets its own history and its own retry.
        #
        # All four fire Wednesday — Bergamo 04:00, Torino 07:00, Marseille
        # 10:00, San Francisco 13:00 — three hours apart, so they only collide on Tavily/OpenAI if
        # a run overruns. The weekly backfill (Mon 04:30) is the other Tavily
        # spender, one search per venue it cannot geocode; it has Monday to itself.
        city_sweep.to_deployment(
            name="bergamo-province-weekly",
            parameters={"cities": BERGAMO_PROVINCE},
            schedule=Cron("0 4 * * 3", timezone="Europe/Madrid"),
        ),
        city_sweep.to_deployment(
            name="torino-province-weekly",
            parameters={"cities": TORINO_PROVINCE},
            schedule=Cron("0 7 * * 3", timezone="Europe/Madrid"),
        ),
        # One city in French (owner, 2026-10-14): a single sweep of minutes,
        # eight phrasings, after the hand-run sweeps of 2026-10-13.
        city_sweep.to_deployment(
            name="marseille-weekly",
            parameters={"cities": MARSEILLE},
            schedule=Cron("0 10 * * 3", timezone="Europe/Madrid"),
        ),
        # English phrasings (owner, 2026-11-05), three hours after Marseille.
        city_sweep.to_deployment(
            name="san-francisco-weekly",
            parameters={"cities": SAN_FRANCISCO},
            schedule=Cron("0 13 * * 3", timezone="Europe/Madrid"),
        ),
        backfill.to_deployment(
            name="backfill-weekly",
            schedule=Cron("30 4 * * 1", timezone="Europe/Madrid"),
        ),
        # The city discovery pipeline (docs/plans/city-discovery-pipeline.md,
        # owner GATE 2): the Instagram sources twice a week, the discovery
        # review on the 1st every second month, the evaluation each Monday.
        # Fires only while this process and `make search-up` are up.
        collect_city.to_deployment(
            name="bergamo-collect",
            parameters={"city": "bergamo"},
            schedule=Cron("0 9 * * 2,5", timezone="Europe/Rome"),
        ),
        # The dated web agendas once a week, on a day of their own (Stage 3b).
        agendas_city.to_deployment(
            name="bergamo-agendas-weekly",
            parameters={"city": "bergamo"},
            schedule=Cron("0 9 * * 3", timezone="Europe/Rome"),
        ),
        discover_city.to_deployment(
            name="bergamo-discovery-review",
            parameters={"city": "bergamo", "mode": "review"},
            schedule=Cron("0 8 1 */2 *", timezone="Europe/Rome"),
        ),
        evaluate_city.to_deployment(
            name="bergamo-evaluate-weekly",
            parameters={"city": "bergamo", "days": 7, "week": True},
            schedule=Cron("0 8 * * 1", timezone="Europe/Rome"),
        ),
    )
