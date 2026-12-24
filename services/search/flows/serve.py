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
        BARCELONA,
        BERGAMO_PROVINCE,
        GIRONA,
        LISBOA,
        LONDON,
        MADRID,
        MARSEILLE,
        MILANO,
        PORTO,
        SAN_FRANCISCO,
        TORINO_PROVINCE,
        city_sweep,
    )
    from flows.city_discovery import (
        agendas_city,
        collect_city,
        evaluate_city,
    )
except ImportError:
    from backfill import backfill  # type: ignore[no-redef]
    from city_sweep import (  # type: ignore[no-redef]
        BARCELONA,
        BERGAMO_PROVINCE,
        GIRONA,
        LISBOA,
        LONDON,
        MADRID,
        MARSEILLE,
        MILANO,
        PORTO,
        SAN_FRANCISCO,
        TORINO_PROVINCE,
        city_sweep,
    )
    from city_discovery import (  # type: ignore[no-redef]
        agendas_city,
        collect_city,
        evaluate_city,
    )

from prefect import serve
from prefect.deployments.runner import RunnerDeployment
from prefect.schedules import Cron

# Prefect Cloud's free plan holds five deployments in a workspace (its 403 of
# 2026-12-24: "Current limit: 5 deployments"). Twelve were asked for, one a
# city sweep, so `serve()` stopped at the second and nothing ran. A deployment
# may carry any number of schedules, each with its own parameters, so the city
# sweeps are one deployment now and the calendar below is its schedules.
# tests/test_flows.py counts what `deployments()` returns against this.
DEPLOYMENT_LIMIT = 5

# The weekly calendar of the city sweeps: schedule, its list, its day (cron's
# numbering: 3 is Wednesday, 4 Thursday) and its hour, Europe/Madrid. One
# schedule a list rather than one sweep of all: the flow runs its cities one
# after the other at minutes each, so every list gets its own run and its own
# retry. Three hours apart, so two only share Tavily, OpenAI and the search
# container if a run overruns.
#
# The cities came back on 2026-12-13 (owner; docs/plans/scheduler.md), after a
# month of Bergamo alone: Torino, Marseille and San Francisco, then London and
# Girona for the first time. Madrid joined on 2026-12-23 (owner), in the last
# slot of Wednesday. Barcelona, Milano, Lisboa and Porto on 2026-12-24 (owner),
# on Thursday: Wednesday is full. A city joins or leaves as one line here and
# in DEFAULT_CITIES; tests/test_flows.py holds the two together.
WEEKLY_SWEEPS = [
    ("bergamo-province-weekly", BERGAMO_PROVINCE, 3, 4),
    ("torino-province-weekly", TORINO_PROVINCE, 3, 7),
    ("marseille-weekly", MARSEILLE, 3, 10),
    ("san-francisco-weekly", SAN_FRANCISCO, 3, 13),
    ("london-weekly", LONDON, 3, 16),
    ("girona-weekly", GIRONA, 3, 19),
    ("madrid-weekly", MADRID, 3, 22),
    ("barcelona-weekly", BARCELONA, 4, 4),
    ("milano-weekly", MILANO, 4, 7),
    ("lisboa-weekly", LISBOA, 4, 10),
    ("porto-weekly", PORTO, 4, 13),
]


def deployments() -> list[RunnerDeployment]:
    """Everything `serve()` registers: at most DEPLOYMENT_LIMIT of them."""
    return [
        city_sweep.to_deployment(
            name="weekly",
            schedules=[
                Cron(
                    f"0 {hour} * * {day}",
                    timezone="Europe/Madrid",
                    parameters={"cities": cities},
                    slug=name,
                )
                for name, cities, day, hour in WEEKLY_SWEEPS
            ],
        ),
        # The other Tavily spender: one search per venue it cannot geocode.
        backfill.to_deployment(
            name="backfill-weekly",
            schedule=Cron("30 4 * * 1", timezone="Europe/Madrid"),
        ),
        # The city discovery pipeline (docs/plans/city-discovery-pipeline.md,
        # owner GATE 2): the Instagram sources twice a week, the evaluation
        # each Monday. Fires only while this process and `make search-up` are
        # up. The discovery review, the 1st of every second month, gave its
        # place to the limit above and is a hand run: `make discover`.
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
        evaluate_city.to_deployment(
            name="bergamo-evaluate-weekly",
            parameters={"city": "bergamo", "days": 7, "week": True},
            schedule=Cron("0 8 * * 1", timezone="Europe/Rome"),
        ),
    ]


if __name__ == "__main__":
    serve(*deployments())
