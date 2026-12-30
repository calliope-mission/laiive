---
status: active
step: supply
next: read the first reports of Barcelona, Milano, Lisboa and Porto (Thursday 31 December) and approve none; that day's deeper search writes the week's nights and dismisses the reports
---
# Scheduler

`services/search/flows/serve.py` runs since 2026-12-24, as the "laiive flows" task.

## Owner, saved for later (2026-10-14)
- [x] Root `.env`: `GATEWAY_URL=http://127.0.0.1:8000` (it still points at Fly, so every
      Prefect run fails until this changes). Done 2026-10-14. Only the flows read this
      variable: it says which gateway the sweeps knock on, nothing else moves.
- [x] Retry `make fly-deploy-gateway` (it failed on a DNS lookup of `api.depot.dev`, which
      resolves now), then `flyctl apps destroy laiive-search`. Done 2026-10-14: gateway
      release v25 carries no `SEARCH_URL`; `laiive-search` is gone from Fly.
- [x] Merge #166 (Marseille plan closed) and #167 (`make search-up`). Both in `develop`
      (2026-10-14, released as v0.10.0).
- [x] Decide whether `serve.py` sweeps Marseille too; today it schedules Bergamo and Torino.
      Owner, 2026-10-14: yes. `marseille-weekly`, Wednesday 10:00, one city in French
      (branch `feat/marseille-schedule`). The extractor's date check now reads the French
      months and weekdays it missed (the Marseille plan's condition for a French schedule).
- [x] Owner: a scheduled sweep auto-writes its "new" candidates to Aura (`SEARCH_SWEEP_AUTO_WRITE`,
      global). The hand-run Marseille sweeps were curated first: the 2026-10-13 Tavily dry run
      had 63 "new" of which 12 were worth writing (Paris pages, comedy, other cities). Decide
      before the first Wednesday: accept that, or a per-deployment dry run (an `auto_write`
      field on the sweep request, Marseille off, approve by hand from the report).
      Owner, 2026-10-14: accept it; review the weekly report after each run.

## Steps
- [x] Run `serve.py` with `make search-up` running: search is local only (2026-10-13), so
      the Fly gateway cannot reach it, and the root `.env` now points the flows at the
      compose gateway. Checked 2026-10-14: an admin JWT through the local gateway gets 200.
      Owner, 2026-11-12: "start it". The "laiive flows" Task Scheduler task is registered
      (services/search/README.md: at logon, restarted if it dies, log in
      `services/search/data/serve.log`). Its first start stopped on Prefect Cloud's 401:
      the saved API key is no longer valid. Blocked on the owner's `prefect cloud login`,
      then `Start-ScheduledTask -TaskName "laiive flows"`.
      Done 2026-12-24: the owner logged in and said "start the runs today". Two more
      things stood in the way, both under Decisions: the task pointed at the folder the
      repository had left, and Prefect Cloud's free plan holds five deployments.
- [x] The city sweeps are one deployment (owner, 2026-12-24: "build option A"; branch
      `feat/weekly-sweeps-one-deployment`). `city-sweep/weekly` carries every line of
      `WEEKLY_SWEEPS` as a schedule with its own towns; `serve.deployments()` returns the
      five and a test counts them against the limit. The discovery review is a hand run.
- [x] Barcelona, Milano, Lisboa and Porto join the calendar (owner, 2026-12-24), on
      Thursday from 04:00, three hours apart. Portuguese phrasings and months for the
      last two, Spanish for Barcelona, Milano with the Italian ones; Songkick's page for
      each. The date check now reads fevereiro, outubro and dezembro.
- [x] The cities come back to the calendar (owner, 2026-12-13; branch
      `feat/weekly-sweep-calendar`). `serve.py` holds six Wednesday sweeps in one table
      (`WEEKLY_SWEEPS`), three hours apart, Europe/Madrid: `bergamo-province-weekly` 04:00,
      `torino-province-weekly` 07:00, `marseille-weekly` 10:00, `san-francisco-weekly` 13:00,
      `london-weekly` 16:00, `girona-weekly` 19:00. A test holds the table and
      `DEFAULT_CITIES` together. Nothing fires until the step above is done.
- [x] Madrid joins the calendar (owner, 2026-12-23; branch `feat/madrid-weekly-sweep`):
      `madrid-weekly`, Wednesday 22:00, the seventh line of `WEEKLY_SWEEPS`. Madrid had no
      settings of its own: a city missing from `FOREIGN_CITIES` is swept with the Italian
      phrasings, inside Italy. It now has eight Spanish phrasings (`SPANISH_TEMPLATES`) and
      two pages of Songkick's Madrid listing and of its electronic one, read in the browser.
      Like the other six, nothing fires until `serve.py` runs.
- [x] On first run, delete the stale `backfill-nightly` deployment in Prefect Cloud by hand.
      `torino-province-weekly`, `marseille-weekly` and `san-francisco-weekly` are registered
      again under their old names since 2026-12-13, so they should come back to life rather
      than show Late: check the list after the first start.
      2026-12-24: `backfill-nightly` was already gone, and the three were never in the
      cloud (the limit). The cloud now holds `city-sweep/weekly`, `backfill-weekly`,
      `bergamo-collect`, `bergamo-agendas-weekly` and `bergamo-evaluate-weekly`.
- [ ] First sweeps of Barcelona, Milano, Lisboa and Porto: read each report against the
      review rules (`done/madrid-sweep.md`), and add the pages a city's first report
      vouches for. Until then Songkick's is their only vouched page.
- [ ] Per-city schedules and priorities, report retention, an alert when sweep quality drops
      below the baselines in `done/evals-and-monitoring.md`.
- [ ] Optional: containerize `serve.py`.

## Decisions
- Nobody approves a weekly report (owner, 2026-12-30). The deeper search of the week reads the
  reports that wait, writes their good nights under the hall names the graph holds, and
  dismisses them after its own write (`deeper-searches.md`). This replaces the "hand approve"
  of 2026-12-24 below.
  - Why: an approve writes each hall as the page spells it, which makes twin halls. A report
    approved between the search's `snapshot` and its `write` can have its nights written twice.
  - Sixteen reports a week, not the eleven named below: Torino's line sweeps six towns.
  - Auto-write stays off, so a week whose search is skipped writes nothing. Its reports wait.
- The schedules run (2026-12-24, owner: "start the runs today"). What it took:
  - 23 missed runs were deleted from Prefect Cloud first (owner: "Delete 22 late runs";
    two of October were past due under the name Scheduled). A runner that starts picks
    up every run that is past due: 13 Bergamo sweeps, 5 collects, 3 agendas, 2 backfills.
  - The "laiive flows" task still pointed at the repository's former folder
    (`...\AI\AI-SAFE-EARTH\laiive`), where nothing is left but the log its failed
    starts wrote. Its action now names this folder. The README says to register it
    again after a move.
  - Prefect Cloud's free plan holds five deployments in a workspace ("Current limit: 5
    deployments", its 403 to the sixth). `serve.py` asked for twelve and stopped at the
    second, so no sweep but Bergamo's had ever been registered. Offered: one deployment
    for the sweeps, a Prefect server on the laptop, or paying. Owner: the first.
  - Five deployments, six flows: the discovery review gave its place (the 1st of every
    second month, the rarest of them). It is `make discover` by hand; the next was due
    on 2027-01-01. The cloud's `bergamo-province-weekly` and `bergamo-discovery-review`
    deployments were deleted to make room; their past runs stay in the cloud.
  - A schedule that joins on its own day runs that day: Porto's 13:00 was planned the
    moment the task started at noon, against a search container built before Porto had
    settings (it would have been swept in Italian, inside Italy, and written). That one
    run was cancelled. The container was rebuilt from the branch afterwards.
- Barcelona, Milano, Lisboa and Porto are swept every week (owner, 2026-12-24: "add
  lisbon, porto, barcelona, and milano to the cities to focus on"). Barcelona comes back
  after "no longer swept"; Berlin stays out.
  - Names: Lisboa, not Lisbon. The writer renames a city to what Nominatim calls it, so
    the sweep asks under the name the graph stores. Checked that day: Lisboa, Porto,
    Barcelona and Milano each answer with their own city. The graph already holds a
    Barcelona and a Milano.
  - Slots: Thursday 04:00, 07:00, 10:00 and 13:00 Europe/Madrid. Wednesday is full.
  - Barcelona is asked in Spanish, the language of its halls' ticketing, and in Catalan
    (owner, later the same day: "Add catalan to barcelona search"): four of Girona's
    phrasings, each with its month in Catalan, for the council's and the neighbourhoods'
    own programmes. Twelve credits a sweep, as London.
  - Sources: Songkick's page for each, read for its schema.org events like Madrid's.
    Barcelona and Milano two pages of the listing and of its electronic one (two pages
    end on 23 January and on 5 February); Lisboa and Porto one, which holds two months.
  - None of the four was swept by hand first, unlike every city before. Their first
    reports are Thursday's, 2026-12-31.
  - Cost: 12 credits a week for Barcelona, 8 each for Lisboa and Porto, 5 for Milano,
    so 33 on top of the 106: about 600 a month of the 1,000 free ones, before the
    backfill.
- Auto-write is off (owner, 2026-12-24: `SEARCH_SWEEP_AUTO_WRITE=false` in the root
  `.env`, then `make search-up`; the container answers False). This replaces "accept it"
  of 2026-10-14. Every scheduled sweep now leaves a report that waits for a hand approve:
  eleven a week. What it answers: Madrid's first scheduled sweep would have opened twin
  halls (`dedup.md`), and the four new cities have no review behind them. (Owner,
  2026-12-30: off becomes the default in the code too, `search-failures.md` step 1.)
- Madrid is swept every week again (owner, 2026-12-23: "Launch a search for Madrid now,
  include it at the list of cities that have usual searches"). This replaces "Madrid,
  Barcelona and Berlin are no longer swept" for Madrid; Barcelona and Berlin stay out.
  - Slot: Wednesday 22:00 Europe/Madrid, three hours after Girona.
  - Sources: Songkick's Madrid listing holds about two weeks a page (fifty shows on
    2026-12-23), so two pages are a month ahead. No other vouched page yet.
  - The page reader is untouched: it already finds Spanish dates ("24 de diciembre").
  - First sweep, by hand, the same day (report `fc104e79`): a dry run, as on 2026-12-13
    (the search container rebuilt from the branch with `SEARCH_SWEEP_AUTO_WRITE=false`,
    then put back). 8 Tavily credits, 28 pages read, 23 with events, 156 candidates: 155
    new, 1 the graph holds. 125 of the new rows are Songkick's, 14 guiadelocio.es's, 6
    conciertos.club's. Written the same day with a deeper search beside it: `madrid-sweep.md`.
  - Seen in that report, for the review: "Wah!" at IFEMA 17 times (a dinner show, every
    night); nights listed twice (Cupido, La Oreja de Van Gogh and Piano Jazz, each from
    two sites; Marmozets beside Muse, whose opening act they are); a row named only
    "Disney"; "Cabaret" starting at 08:46; many starts at 00:00, the hour unknown.
  - Cost: 8 credits a week on top of the 98, about 460 a month of the 1,000 free ones.
- The cities are back on the weekly calendar (owner, 2026-12-13, after every city was swept
  by hand that day: `done/sweeps-2026-12-13.md`). This replaces "Bergamo only" below.
  - Back as before: Torino, Marseille, San Francisco. New: London and Girona, hand runs
    until now. Banyoles stays a hand run (9 credits that day for one event).
  - A province town stays while its sweep pays. Torino keeps Venaria Reale, Settimo Torinese,
    Pinerolo, Ivrea and Chieri (42 events for 29 credits); Moncalieri, Rivoli, Collegno and
    Nichelino are out (8 for 23). Bergamo's nine towns are out (4 for 45, five reports with
    nothing to write): the city's own sweep already reads the province's concerts off L'Eco
    di Bergamo. The lake and mountain towns were listed for their summer seasons (not
    decided: worth asking again before summer).
  - Cost, in the Tavily credits each sweep used that day: Bergamo 8, Torino and its five
    towns 38, Marseille 17, San Francisco 12, London 12, Girona 11. 98 a week, about 425 a
    month of the 1,000 free ones (53 a week before, Bergamo with its towns). The weekly
    backfill comes on top: one search for each venue it cannot geocode, 100 venues a run
    at most.
  - Auto-write stays as decided on 2026-10-14. What it means with that day's numbers: the
    reports of these six lists held 930 "new" rows; the review kept 619 and held back 311
    (Marseille 63 of 79): other towns, comedy and theatre, twins of nights the graph holds
    under another name, misread dates. A scheduled run writes every "new" row, and those
    311 are still "new" to the next one. `SEARCH_SWEEP_AUTO_WRITE=false` on the search
    container turns each scheduled report into a dry run that waits for a hand approve.
    Open: the owner's call before the first Wednesday.
  - A scheduled run never writes a row marked "similar", and that mark holds back each
    later night of a party that repeats: 20 of the 25 real nights among that day's 68
    "similar" rows (Parti a 90, 2000 Mon Amour, a weekly house night). It belongs to
    `dedup.md`.
- Bergamo only (owner, 2026-11-12: "dont use credits for marseille, neither girona sweep,
  neither torino sweep in prefect (we will focus on bergamo by now)"). `serve.py` keeps the
  Bergamo province sweep, the weekly backfill and the Bergamo discovery flows; the Torino,
  Marseille and San Francisco sweeps are out of it (San Francisco by the same reason, it was
  not named). Girona was never scheduled: it is swept by hand. A city comes back as one
  `to_deployment` block in `serve.py`.
  Confirmed (owner, 2026-11-13): San Francisco stays out; the weekly backfill keeps running
  as it is.
  Replaced on 2026-12-13 (above). A city now comes back as one line of `WEEKLY_SWEEPS`.
- Marseille auto-writes like the Italian provinces (owner, 2026-10-14): the weekly report is
  the review surface, a wrong row is removed after the fact rather than approved before.
- The Fly gateway stays the public gateway (owner, 2026-10-14). The compose gateway that
  `make search-up` starts next to the search container is only the admin door for the
  flows; the flows keep calling a gateway, never the search service directly.
