"""Fetch the group truth set's pages once, the way a sweep fetches them.

Run from services/search (one Tavily extract call, about one credit):
    PYTHONPATH=. uv run --no-sync python evals/groups/fetch_pages.py

The pages are saved as text so the eval reads the same thing every run; the
truth in truth.json is read off these files, not off the live sites.
"""

import pathlib

from agent import tavily

HERE = pathlib.Path(__file__).parent

PAGES = {
    # A festival's own page: every night is part of it.
    "c2c": "https://clubtoclub.it/event/c2c-festival-2026/",
    # A festival's programme, theatre and music mixed.
    "temporada-alta": "https://temporada-alta.com/en/programme/",
    # A venue agenda that carries a named festival among its own nights.
    "spazio211": "https://www.spazio211.com/eventi/",
    # Two venue agendas with no festival: any group here is invented.
    "druso": "https://www.drusobg.com/event-list",
    "blahblah": "https://www.blahblahtorino.com/eventi/categoria/live/elenco/",
}


def main() -> None:
    by_url = {hit.url.rstrip("/"): hit for hit in tavily.extract(list(PAGES.values()))}
    (HERE / "pages").mkdir(exist_ok=True)
    for name, url in PAGES.items():
        hit = by_url.get(url.rstrip("/"))
        if hit is None:
            print(f"{name}: not fetched")
            continue
        (HERE / "pages" / f"{name}.txt").write_text(hit.raw_content, encoding="utf-8")
        print(f"{name}: {len(hit.raw_content)} characters")


if __name__ == "__main__":
    main()
