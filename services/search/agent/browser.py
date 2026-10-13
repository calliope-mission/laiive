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
"""

from loguru import logger
from playwright.sync_api import sync_playwright

from agent.tavily import SearchHit

# Per page. A programme that has not drawn itself by then is read as it stands.
PAGE_TIMEOUT_MS = 20_000
# After the page settles, for listings that load their rows in a second pass.
SETTLE_MS = 2_000


def render(urls: list[str]) -> list[SearchHit]:
    """The visible text of each page, after its JavaScript has run.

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
                    if hit := _read(browser, url):
                        hits.append(hit)
            finally:
                browser.close()
    except Exception as e:
        logger.error(f"Browser unavailable, {len(urls)} page(s) not read: {e}")
    return hits


def _read(browser, url: str) -> SearchHit | None:
    page = browser.new_page()
    try:
        try:
            page.goto(url, wait_until="networkidle", timeout=PAGE_TIMEOUT_MS)
        except Exception as e:
            # A page that never goes idle (analytics, live widgets) has usually
            # drawn its programme anyway; read what is there.
            logger.info(f"{url}: not idle after {PAGE_TIMEOUT_MS} ms ({e})")
        page.wait_for_timeout(SETTLE_MS)
        text = page.inner_text("body")
    except Exception as e:
        logger.warning(f"Browser could not read {url}: {e}")
        return None
    finally:
        page.close()
    if not text.strip():
        logger.warning(f"Browser read nothing on {url}")
        return None
    return SearchHit(url=url, raw_content=text, score=1.0)
