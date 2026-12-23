"""Give a genre to upcoming events written without one (plans/genres.md, step 7).

The same guess a sweep now makes for a new event (laiive_shared.genres): gpt-4o
names the style only when it is sure (a known act, or the style stated in the
name or description). Dry run by default: prints uid, guess and name, one per
line. `--write` sets each through `neo4j_writer.update_event`, the validation
and Cypher an owner's edit uses; the edit audit in Supabase is not written, so
the plan records what ran. Writes to whatever NEO4J_URI points at: Aura, from
the root .env. Owner's OK first.

Run: cd services/retriever && uv run --no-sync python -m agent.scripts.ops.backfill_genres [--write]
"""

import sys

from laiive_shared.genres import guess_genres
from laiive_shared.neo4j_writer import update_event
from neo4j import READ_ACCESS
from openai import OpenAI

from config import settings

from .genre_tree import driver

MODEL = "gpt-4o-2024-08-06"
BARE = """
MATCH (e:Event)-[:HOSTED_AT]->(v:Venue) WHERE e.start_at >= datetime()
  AND NOT (e)-[:HAS_GENRE]->(:Genre)
OPTIONAL MATCH (a:Artist)-[:PERFORMS_AT]->(e)
WITH e, v, collect(a.name) AS artists
RETURN e.uid AS uid, e.name AS name, artists, v.name AS venue,
       left(coalesce(e.description, ''), 300) AS description, e.source_url AS url
ORDER BY e.start_at
"""


def main(write: bool) -> int:
    d = driver()
    try:
        with d.session(
            database=settings.neo4j_database, default_access_mode=READ_ACCESS
        ) as session:
            rows = [dict(r) for r in session.run(BARE)]
        events = [
            {
                k: r[k]
                for k in ("name", "artists", "venue", "description", "url")
                if r[k]
            }
            for r in rows
        ]
        guesses = guess_genres(OpenAI(api_key=settings.openai_api_key), MODEL, events)
        print(f"{len(rows)} without a genre, {len(guesses)} guessed", file=sys.stderr)
        failed = 0
        with d.session(database=settings.neo4j_database) as session:
            for i, genre in sorted(guesses.items()):
                row = rows[i]
                if not write:
                    print(f"{row['uid']}\t{genre}\t{row['name']}")
                    continue
                result = update_event(session, row["uid"], {"genre": genre})
                print(f"{row['uid']}\t{genre}\t{result.status}\t{row['name']}")
                failed += result.status != "updated"
        return failed
    finally:
        d.close()


if __name__ == "__main__":
    sys.exit(main("--write" in sys.argv[1:]))
