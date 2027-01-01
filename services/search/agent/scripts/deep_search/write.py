"""Write the week's kept rows into the graph, after the owner's OK.

    docker exec laiive-search .venv/bin/python -m agent.scripts.deep_search.write data/deep/2026-12-24 barcelona porto
    docker exec -d laiive-search .venv/bin/python -m agent.scripts.deep_search.write data/deep/2026-12-24 barcelona porto --write

Without `--write` it writes nothing: it checks every kept row of the cities
named against the writer's own model and prints the counts. With `--write` it
WRITES TO AURA, through `agent.graph.write_event`, the service's only door to
the graph. Every write needs the owner's OK, each week.

A run can stop and start again: each row's answer goes to `<work>/results.tsv`
as it comes, and a row already answered created, duplicate or invalid is
skipped. About one row a second; a new hall is also geocoded, and one with no
address costs a Tavily search, so run `review` and the address lookup first.
"""

import argparse
import json
import time
from collections import Counter
from pathlib import Path

from laiive_shared import EventDraft

SETTLED = ("created", "duplicate", "invalid")
ATTEMPTS = 3
# Seconds before the second try, doubled before the third: Aura's write leader
# comes back within a minute when it drops (docs/dev-box.md).
RETRY_WAIT = 10
PROGRESS_EVERY = 50


def kept_rows(work: Path, cities: list[str]) -> list[dict]:
    rows = []
    for city in cities:
        final = json.loads((work / city / "final.json").read_text(encoding="utf-8"))
        rows += [
            {
                "key": f"{city}:{item['key']}",
                "draft": item["draft"],
                "source_url": item["source_url"],
            }
            for item in final
            if item["verdict"] == "keep"
        ]
    return rows


def problems(rows: list[dict]) -> Counter:
    """What the writer's model refuses, counted by message."""
    found: Counter[str] = Counter()
    for row in rows:
        try:
            draft = EventDraft(**row["draft"])
        except ValueError as error:
            found[str(error)[:120]] += 1
            continue
        for field in ("name", "start_at", "venue", "city"):
            if not getattr(draft, field):
                found[f"missing {field}"] += 1
    return found


def settled(results: Path) -> set[str]:
    if not results.exists():
        return set()
    lines = (line.rstrip("\n").split("\t") for line in results.open(encoding="utf-8"))
    return {parts[0] for parts in lines if len(parts) >= 2 and parts[1] in SETTLED}


def write_one(row: dict) -> tuple[str, str, str]:
    from agent import graph  # here, so a dry run never opens the Aura driver

    status, uid, message = "error", "", ""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            result = graph.write_event(EventDraft(**row["draft"]), row["source_url"])
        except Exception as error:  # noqa: BLE001 - any failure is retried, then recorded
            message = f"{type(error).__name__}: {error}"[:300]
            if attempt < ATTEMPTS:
                time.sleep(RETRY_WAIT * attempt)
            continue
        notes = [result.message or ""] + list(result.warnings or [])
        return (
            result.status,
            result.uid or "",
            "; ".join(note for note in notes if note),
        )
    return status, uid, message


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "work", type=Path, help="the week's work folder, e.g. data/deep/2026-12-24"
    )
    parser.add_argument(
        "cities", nargs="+", help="rules file names, e.g. barcelona porto"
    )
    parser.add_argument(
        "--write", action="store_true", help="write to Aura (needs the owner's OK)"
    )
    args = parser.parse_args()
    rows = kept_rows(args.work, args.cities)
    refused = problems(rows)
    results = args.work / "results.tsv"
    todo = [row for row in rows if row["key"] not in settled(results)]
    print(
        f"{len(rows)} kept rows | {len(rows) - len(todo)} already written | {len(todo)} to write"
    )
    if refused:
        print("the writer's model refuses:", dict(refused))
        return 1
    if not args.write:
        print("nothing written: add --write after the owner's OK")
        return 0
    started = time.time()
    count: Counter[str] = Counter()
    with results.open("a", encoding="utf-8") as out:
        for number, row in enumerate(todo, 1):
            status, uid, message = write_one(row)
            count[status] += 1
            message = " ".join(message.split())[:400]
            out.write("\t".join([row["key"], status, uid, message]) + "\n")
            out.flush()
            if number % PROGRESS_EVERY == 0:
                print(f"{number}/{len(todo)} {int(time.time() - started)}s", flush=True)
    print("finished", dict(count), flush=True)
    return 0 if not count["error"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
