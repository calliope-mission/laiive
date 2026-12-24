"""One local page with every doubtful row of the week, grouped by kind of doubt.

    cd services/search
    uv run --no-sync python -m agent.scripts.deep_search.doubts data/deep/2026-12-24

Reads every `<work>/<city>/final.json`, writes `<work>/doubts.html`. The owner
opens the page, answers each group, and the answers go into the city's rules
file (a kind of doubt that will come back) or into the week's `decisions.json`
(a single row).
"""

import argparse
import html
import json
from collections import Counter, defaultdict
from pathlib import Path

from agent.scripts.deep_search.merge import load_rules

STYLE = (
    "body{font:14px system-ui;margin:24px;max-width:1300px}"
    "table{border-collapse:collapse;width:100%}"
    "td,th{border-bottom:1px solid #ddd;padding:3px 8px;text-align:left;vertical-align:top}"
    "summary{font-size:16px;font-weight:600;margin:14px 0 6px;cursor:pointer}"
    "h1{font-size:20px}.n{color:#666;font-weight:400}"
)
HEAD = "<tr><th>City</th><th>Date</th><th>Night</th><th>Hall</th><th>Town</th><th>Why</th><th>Page</th></tr>"


def kind_of(group: str) -> str:
    """The doubt without what is particular to one row: "town farther out: Monza" is "town farther out"."""
    return group.split(":")[0].strip() or "no reason given"


def doubts_by_kind(work: Path) -> dict[str, list[tuple[str, dict]]]:
    kinds = defaultdict(list)
    for final in sorted(work.glob("*/final.json")):
        city = load_rules(final.parent.name)["city"]
        for item in json.loads(final.read_text(encoding="utf-8")):
            if item["verdict"] == "doubt":
                kinds[kind_of(item["group"])].append((city, item))
    return dict(sorted(kinds.items(), key=lambda kv: -len(kv[1])))


def row_html(city: str, item: dict) -> str:
    draft = item["draft"]
    link = f'<a href="{html.escape(item["source_url"], quote=True)}">page</a>'
    cells = [
        city,
        draft["start_at"][:16].replace("T", " "),
        draft["name"][:70],
        draft["venue"][:40],
        draft["city"],
        item["group"][:110],
    ]
    row = "".join(f"<td>{html.escape(cell)}</td>" for cell in cells)
    return f"<tr>{row}<td>{link if item['source_url'] else ''}</td></tr>"


def page(kinds: dict[str, list[tuple[str, dict]]], title: str) -> str:
    out = [
        f"<!doctype html><meta charset='utf-8'><title>{html.escape(title)}</title>",
        f"<style>{STYLE}</style><h1>{html.escape(title)}</h1>",
        "<p>Nothing here is written. Each block is one kind of doubt. Click a block to open it.</p>",
    ]
    for number, (kind, rows) in enumerate(kinds.items(), 1):
        cities = Counter(city for city, _ in rows).most_common()
        count = f"{len(rows)} rows: " + ", ".join(f"{city} {n}" for city, n in cities)
        out.append(
            f"<details><summary>{number}. {html.escape(kind)} "
            f"<span class='n'>{html.escape(count)}</span></summary><table>{HEAD}"
        )
        rows.sort(
            key=lambda r: (
                r[0],
                r[1]["group"],
                r[1]["draft"]["venue"],
                r[1]["draft"]["start_at"],
            )
        )
        out += [row_html(city, item) for city, item in rows]
        out.append("</table></details>")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "work", type=Path, help="the week's work folder, e.g. data/deep/2026-12-24"
    )
    args = parser.parse_args()
    kinds = doubts_by_kind(args.work)
    title = f"Doubts of the deeper searches, {args.work.name}"
    (args.work / "doubts.html").write_text(page(kinds, title), encoding="utf-8")
    for number, (kind, rows) in enumerate(kinds.items(), 1):
        print(number, len(rows), dict(Counter(city for city, _ in rows)), "|", kind)
    print(
        f"{sum(len(rows) for rows in kinds.values())} doubts -> {args.work / 'doubts.html'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
