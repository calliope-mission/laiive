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
        GIRONA,
        LONDON,
        MADRID,
        MARSEILLE,
        SAN_FRANCISCO,
        TORINO_PROVINCE,
        city_sweep,
    )
    from flows.city_discovery import (
        agendas_city,
        collect_city,
        discover_city,
        evaluate_city,
    )
except ImportError:
    from backfill import backfill  # type: ignore[no-redef]
    from city_sweep import (  # type: ignore[no-redef]
        BERGAMO_PROVINCE,
        GIRONA,
        LONDON,
        MADRID,
        MARSEILLE,
        SAN_FRANCISCO,
        TORINO_PROVINCE,
        city_sweep,
    )
    from city_discovery import (  # type: ignore[no-redef]
        agendas_city,
        collect_city,
        discover_city,
        evaluate_city,
    )

from prefect import serve
from prefect.schedules import Cron

# The weekly calendar of the city sweeps: deployment, its list, its hour on
# Wednesday (Europe/Madrid). One deployment a list rather than one sweep of
# all: the flow runs its cities one after the other at minutes each, so every
# list gets its own history and its own retry. Three hours apart, so two only
# share Tavily, OpenAI and the search container if a run overruns.
#
# The cities came back on 2026-12-13 (owner; docs/plans/scheduler.md), after a
# month of Bergamo alone: Torino, Marseille and San Francisco under the names
# their deployments had, London and Girona for the first time. Madrid joined
# on 2026-12-23 (owner), in the last slot of the day. A city joins or leaves
# as one line here and in DEFAULT_CITIES; tests/test_flows.py holds the two
# together.
WEEKLY_SWEEPS = [
    ("bergamo-province-weekly", BERGAMO_PROVINCE, 4),
    ("torino-province-weekly", TORINO_PROVINCE, 7),
    ("marseille-weekly", MARSEILLE, 10),
    ("san-francisco-weekly", SAN_FRANCISCO, 13),
    ("london-weekly", LONDON, 16),
    ("girona-weekly", GIRONA, 19),
    ("madrid-weekly", MADRID, 22),
]

if __name__ == "__main__":
    serve(
        *(
            city_sweep.to_deployment(
                name=name,
                parameters={"cities": cities},
                schedule=Cron(f"0 {hour} * * 3", timezone="Europe/Madrid"),
            )
            for name, cities, hour in WEEKLY_SWEEPS
        ),
        # The other Tavily spender: one search per venue it cannot geocode.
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
