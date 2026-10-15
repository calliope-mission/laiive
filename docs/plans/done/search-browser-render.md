---
status: done
step: supply
next: none; the Marseille sweep runs weekly (scheduler.md), browser sources included
---
# Browser rendering inside the search service

Owner (2026-10-13): pages only a browser reads are fetched by the search service itself,
not by scratch scripts. Comes from `marseille-sweep.md` step 9.

## Steps
- [x] 1. `agent/browser.py`: `render(urls)` in headless Chromium (Playwright sync API, one
      browser per call, one page at a time). A browser that will not start returns [].
- [x] 2. `SEED_SOURCES` opt in with `depth: "browser"`; `between` cuts a page to the text
      between two headings, case-blind (Shotgun prints "UPCOMING EVENTS").
      Marseille: five Shotgun clubs, La Caravelle, the Opéra.
- [x] 3. Tests: the browser is faked in conftest; a sweep reads browser pages with no
      Tavily credit; the cut; a browser that will not start. 148 pass.
- [x] 4. Image: Playwright's Chromium headless shell, installed with its apt deps before
      USER. Built and run locally as uid 10001 with `--memory=1g`: Shotgun and the Opéra
      render. Image 1.08 GB.
- [x] 5. No Fly change: search runs only in local Docker (owner, 2026-10-13).
- [x] 6. Rebuilt the local container and swept Marseille (2026-10-15, report `46206ce8`,
      dry run): 168 candidates, 105 exists, 23 similar, 40 new, 16 credits. The browser
      pages read: the Baby Club nights came back "similar" to the ones written by hand on
      2026-10-13, the Opéra's programme gave six new recitals. Follow-up in
      `sweep-sources.md`: Dome Marseille and Off Topic (Torino) joined the browser sources.

## Decisions
- Inside the search service (owner's choice), not a render service of its own.
- Headless shell, not full Chromium: about half the size, and the full build got no
  further on infoconcert, the one site that blocked the shell.
- Not a way past bot checks. Infoconcert and Resident Advisor answer headless Chromium
  with a verification page and are left out of the seeds. Infoconcert's events this
  week came in by hand (Playwright with a real Chrome), recorded in `marseille-sweep.md`.
- Search never goes to Fly; it always lives in a local Docker (owner, 2026-10-13). The
  container needs about 1 GB free for Chromium during a sweep.
- Rows marked "Annulé"/"Reporté" have no rule in the extraction prompt yet.
