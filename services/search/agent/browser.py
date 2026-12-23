"""Pages read in a real browser, for the vouched sources Tavily cannot read.

Some programmes only exist after their JavaScript has run, and some sites
refuse a fetcher outright. Measured on Marseille, 2026-10-13: Tavily extract
got nothing usable from Shotgun's venue pages, La Caravelle's calendar or the
Opéra's programme; a headless Chromium read all of them, dates included. A
source opts in with `depth: "browser"` in learning.SEED_SOURCES. No Tavily
credit is spent on these pages.

Not a way past bot checks, and not meant to be: infoconcert and Resident
Advisor answer headless Chromium with a verification page, and are left out.

One browser per call, one page at a time: Chromium is the heaviest thing this
service runs (give its local container about 1 GB). Tests patch `render` (see
tests/conftest.py).

A source with `depth: "schema"` is read the same way, but what it yields is
the events the page states in schema.org JSON-LD (the markup search engines
read) that take place in the swept city, one line each: see schema_events.
"""

import json

from loguru import logger
from playwright.sync_api import sync_playwright

from agent.tavily import SearchHit

# Per page. A programme that has not drawn itself by then is read as it stands.
PAGE_TIMEOUT_MS = 20_000
# After the page settles, for listings that load their rows in a second pass.
SETTLE_MS = 2_000


def render(urls: list[str], events_in: str | None = None) -> list[SearchHit]:
    """The visible text of each page, after its JavaScript has run; with
    `events_in`, the page's schema.org events in that city instead.

    Plain def on purpose: a sweep runs in the threadpool, and the sync API
    blocks. A page that fails is logged and skipped; a browser that will not
    start (Chromium missing on a dev box) costs these pages, never the sweep.
    """
    if not urls:
        return []
    hits: list[SearchHit] = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                # /dev/shm is 64 MB in a container; Chromium crashes on big pages.
                args=["--disable-dev-shm-usage"],
            )
            try:
                for url in urls:
                    if hit := _read(browser, url, events_in):
                        hits.append(hit)
            finally:
                browser.close()
    except Exception as e:
        logger.error(f"Browser unavailable, {len(urls)} page(s) not read: {e}")
    return hits


def schema_events(blobs: list[str], city: str) -> str:
    """The schema.org events in these JSON-LD blobs held in `city`, one line
    each: its start, then JSON under the extraction prompt's own field names.

    The start opens the line so a long page is read a few whole entries at a
    time (the source says `date_first`): read whole, Songkick's 34 Bergamo
    nights came back as 12 (2026-10-30). It is the venue's wall clock with the
    offset dropped and a space for the "T" ("2026-10-31 21:00"): the
    extraction asks for naive local times, and page_reader._DATE does not see
    a date glued to its "T".
    """
    lines = []
    for blob in blobs:
        try:
            data = json.loads(blob)
        except ValueError:
            continue
        for event in _events(data):
            place = _first(event.get("location"))
            address = _first(place.get("address"))
            locality = str(address.get("addressLocality") or "")
            if locality.strip().casefold() != city.casefold():
                continue
            offers = [o for o in _list(event.get("offers")) if isinstance(o, dict)]
            prices = sorted(
                {o["price"] for o in offers if isinstance(o.get("price"), int | float)}
            )
            start = str(event.get("startDate") or "")[:16].replace("T", " ")
            # No "performer": Club del Ticket writes it in lower case ("los
            # palmeras") and the model copied that over the titled name.
            row = {
                "name": _act(str(event.get("name") or ""), place.get("name"), locality),
                "venue": place.get("name"),
                "address": address.get("streetAddress"),
                "city": locality,
                "prices": prices,
                "price_currency": next(
                    (o["priceCurrency"] for o in offers if o.get("priceCurrency")), None
                ),
                "ticket_url": next((o["url"] for o in offers if o.get("url")), None),
            }
            row = {k: v for k, v in row.items() if v}
            lines.append(f"{start} {json.dumps(row, ensure_ascii=False)}")
    return "\n".join(lines)


def _act(name: str, *places) -> str:
    """The name without the hall or town a listing appends to it: "Los
    Palmeras @ La Piazzetta" (Songkick), "Los Palmeras en Bergamo" (Club del
    Ticket). Asked to drop it, the model kept it, or took the lower-case
    performer instead. A name the dedup probe would never match either way."""
    for place in filter(None, places):
        for joint in (" @ ", " en ", " at "):
            tail = f"{joint}{place}".lower()
            if name.lower().endswith(tail) and len(name) > len(tail):
                return name[: -len(tail)]
    return name


def _events(node):
    """Every dict typed as an Event (MusicEvent, ...) anywhere in the JSON-LD."""
    if isinstance(node, list):
        for item in node:
            yield from _events(item)
    elif isinstance(node, dict):
        if any(str(t).endswith("Event") for t in _list(node.get("@type"))):
            yield node
        else:
            for value in node.values():
                yield from _events(value)


def _list(value) -> list:
    return value if isinstance(value, list) else [] if value is None else [value]


def _first(value) -> dict:
    """The first dict of a field that may be one, a list of them, or text."""
    return next((v for v in _list(value) if isinstance(v, dict)), {})


# The text of each JSON-LD block on the page.
_JSONLD = "els => els.map(e => e.textContent)"


def _read(browser, url: str, events_in: str | None = None) -> SearchHit | None:
    page = browser.new_page()
    try:
        try:
            page.goto(url, wait_until="networkidle", timeout=PAGE_TIMEOUT_MS)
        except Exception as e:
            # A page that never goes idle (analytics, live widgets) has usually
            # drawn its programme anyway; read what is there.
            logger.info(f"{url}: not idle after {PAGE_TIMEOUT_MS} ms ({e})")
        page.wait_for_timeout(SETTLE_MS)
        blobs = []
        if events_in:
            blobs = page.eval_on_selector_all(
                'script[type="application/ld+json"]', _JSONLD
            )
            text = schema_events(blobs, events_in)
        else:
            text = page.inner_text("body")
    except Exception as e:
        logger.warning(f"Browser could not read {url}: {e}")
        return None
    finally:
        page.close()
    if not text.strip():
        if blobs:
            # Most nights on such a page are elsewhere; none here is no fault.
            logger.info(f"{url}: no schema.org events in {events_in}")
        else:
            # Includes a page that never loaded (a DNS flap, 2026-10-30).
            logger.warning(f"Browser read nothing on {url}")
        return None
    return SearchHit(url=url, raw_content=text)
