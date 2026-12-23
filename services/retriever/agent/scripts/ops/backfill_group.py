"""Put existing nights in a festival group, through the writer's own edit path.

For rows written before groups existed (docs/plans/done/event-groups-and-scenarios.md,
step 3f). It goes through `neo4j_writer.update_event`, the same validation and
Cypher an owner's edit uses; the edit audit in Supabase is not written, so the
plan records what ran. Writes to whatever NEO4J_URI points at: Aura, from the
root .env. Owner's OK first (`.claude/settings.json` asks).

Run: cd services/retriever && uv run --no-sync python -m agent.scripts.ops.backfill_group \\
         '{"name": "Club to Club", "kind": "festival"}' <event uid> [<event uid> ...]
"""

import json
import sys

from laiive_shared.neo4j_writer import update_event
from neo4j import GraphDatabase

from config import settings


def main(group: dict, uids: list[str]) -> int:
    driver = GraphDatabase.driver(
        settings.neo4j_uri, auth=(settings.neo4j_user, settings.neo4j_password)
    )
    failed = 0
    try:
        with driver.session(database=settings.neo4j_database) as session:
            for uid in uids:
                result = update_event(session, uid, {"group": group})
                print(f"{uid}: {result.status} {result.changed or result.message}")
                failed += result.status != "updated"
    finally:
        driver.close()
    return failed


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    sys.exit(main(json.loads(sys.argv[1]), sys.argv[2:]))
