"""Save what a deeper search is compared against: the graph's coming nights and halls,
and the sweep reports that wait for a decision.

    docker exec laiive-search .venv/bin/python -m agent.scripts.deep_search.snapshot data/deep/2026-12-31

Reads Aura and Supabase, writes neither. Writes `<work>/graph.json` and
`<work>/reports.json`. Run it in the search container: its driver is the one
that reaches Aura when the laptop's DNS flaps (docs/dev-box.md).
"""

import argparse
import json
from collections import Counter
from pathlib import Path

from neo4j import READ_ACCESS

from agent import reports
from agent.graph import _driver
from config import settings

EVENTS = """
MATCH (e:Event)-[:HOSTED_AT]->(v:Venue)-[:LOCATED_IN]->(c:City)
WHERE e.start_at >= datetime() - duration('P1D') AND coalesce(e.status, '') <> 'cancelled'
RETURN e.uid AS uid, e.name AS name, toString(e.start_at) AS start_at,
       v.name AS venue, c.name AS city, e.source AS source,
       [(a:Artist)-[:PERFORMS_AT]->(e) | a.name] AS artists
"""
HALLS = """
MATCH (v:Venue)-[:LOCATED_IN]->(c:City)
RETURN v.name AS venue, c.name AS city, v.address AS address, v.geocode_precision AS precision
"""
# More than the towns swept in a week, so one listing holds every waiting report.
REPORTS_LISTED = 100


def graph_snapshot() -> dict:
    with _driver.session(
        database=settings.neo4j_database, default_access_mode=READ_ACCESS
    ) as session:
        return {
            "events": session.run(EVENTS).data(),
            "halls": session.run(HALLS).data(),
        }


def waiting_reports() -> list[dict]:
    listed = reports.list_reports(limit=REPORTS_LISTED, status="dry_run")
    sweeps = [row for row in listed if row.get("kind", "sweep") == "sweep"]
    return [reports.get_report(row["id"]) for row in sweeps]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "work", type=Path, help="the week's work folder, e.g. data/deep/2026-12-31"
    )
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    graph = graph_snapshot()
    (args.work / "graph.json").write_text(
        json.dumps(graph, ensure_ascii=False), encoding="utf-8"
    )
    waiting = waiting_reports()
    (args.work / "reports.json").write_text(
        json.dumps(waiting, ensure_ascii=False), encoding="utf-8"
    )
    by_city = Counter(event["city"] for event in graph["events"])
    print(f"graph: {len(graph['events'])} coming nights, {len(graph['halls'])} halls")
    print(f"  {by_city.most_common(12)}")
    print(f"reports waiting: {[(r['city'], r['created_at'][:10]) for r in waiting]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
