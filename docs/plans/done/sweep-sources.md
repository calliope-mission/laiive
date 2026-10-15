---
status: done
step: supply
next: none; read the first weekly Torino and Venaria Reale reports, their sources are new
---
# Sweeps of 2026-10-15 and the sources they needed

Owner (2026-10-15): sweep Torino, Bergamo and Marseille, update the graph, and improve the
search service where the sweeps show it is needed.

Census before (2026-10-15): 812 events, 602 upcoming. Next 14 days: Marseille 107, Bergamo 31,
Torino 11. Torino had no vouched source at all; every other city has.

## Steps
- [x] 1. Hand-run sweeps as dry runs (local container, `SEARCH_SWEEP_AUTO_WRITE=false` through a
      compose override outside the repo), curate the "new" rows, approve by index.
  - Bergamo, report `e8d50946`: 105 candidates, 26 new, 69 exists, 10 similar, 9 credits. No
    vouched page lost its dates. 21 rows chosen (the 26 new less a musical, two kids' shows, a
    horror night, a Milano venue, a stale Instagram post, a tour listing dated to its on-sale
    day, one with no venue; plus the four Dieci10 nights marked "similar" to an earlier night
    of the same name). The approve claimed the report and then every write failed: Aura
    answered "Failed to obtain connection towards 'WRITE' server", from the container, while a
    fresh driver opened a write session minutes later. Nothing was written; the report stays
    on record as approved with 0 of 21 created (step 4 keeps this from happening again).
  - Bergamo again (owner, 2026-10-15), report `9db4dece`: 122 candidates, 35 new, 71 exists,
    16 similar, 8 credits, 31 pages read. 18 written: the same nights as above, less one whose
    venue read "Unknown" this time and one the ARCI portal now places in Gorizia. Skipped as
    before: podcasts and comedians at the ChorusLife Arena, a musical, kids' theatre, a horror
    night, Milano and Genova dates from teamworld and the ARCI portal.
  - Marseille, report `46206ce8`: 168 candidates, 40 new, 105 exists, 23 similar, 16 credits.
    29 written: the 40 new less two comedians (Elies Zoghlami twice, Achraf), a stand-up in La
    Ciotat, a drag cabaret, a storytelling festival, Amine Radi (humour), and four Fest club
    nights with no venue. The 23 "similar" are the Baby Club and Fest nights written by hand on
    2026-10-13 under the same names: skipped.
  - Torino, report `9713f5fa` (a first run, `aac22955`, died when the container was rebuilt
    under it): 144 candidates, 138 new, 2 exists, 4 similar, 9 credits, 39 pages read.
    56 written: Hiroshima, Blah Blah, sPAZIO211 (16 nights), CPG, Ziggy, OGR, Off Topic, and
    the big halls through cittando and four guidatorino rows. Skipped: 28 Songkick rows (23 of
    them named "E-man"), 12 rows of the city's own calendar (no venue), guidatorino's
    November-December rows (headline names; they return next week with the note below), the
    ARCI portal's Milano/Seregno/Gorizia nights, two comedians, three parties with no act.
  - Venaria Reale, report `5045868d`: 37 candidates, 36 new, 7 credits. 10 written: six
    Concordia nights whose venue read "Teatro della Concordia", and four Torino arena dates
    from Ticketone. Skipped: 17 Concordia rows whose venue was a category label ("Teatro
    Musica", "Teatro Commedia"), fixed by the note below for next week.
- [x] 2. Marseille pages whose URL carries a date are built when the sweep runs: JDS one page per
      day for the week from today (the first of a month is "1er"), Songkick this month and the
      next. Written once on 2026-10-13, the weekly sweep would have read 19-25 October forever.
      An `agenda` may be a function of the city, because the dict is keyed by domain. Dome
      Marseille moved to the browser: Tavily lost its dates at either depth on both days it
      was tried, a browser keeps them (date before each title).
- [x] 3. Vouch for Torino sources. A research pass (25 searches) then every candidate page read
      through Tavily extract, 11 credits in all. In, at basic depth: Hiroshima Mon Amour (the
      season, ~85 nights), guidatorino.com concerts, Blah Blah (live category), sPAZIO211,
      Bunker, CPG, Ziggy. At advanced: OGR (music), mentelocale (next 15 days), Teatro della
      Concordia (Venaria Reale, date-first, 130 nights). In a browser: Off Topic (between
      "PROSSIMI EVENTI" and "EVENTI PASSATI"). Tried and dropped after the sweep: Songkick
      Turin (names garbled), the city's own calendar (no venue in the listing). Left out and
      why: in the seed comments; Imbarchino too (last summer's nights after the upcoming
      ones, no year, no heading between them).
- [x] 4. An approve whose writes all fail puts the report back to `dry_run` (api.py) instead of
      leaving it approved with nothing written and no way to approve it again.
- [x] 5. Vouched pages no longer count against `max_pages`: Marseille's 22 of them left 3 of
      the 80 searched pages read, with the 8 search credits already spent.
- [x] 6. A seed may carry a `hint`, the extraction prompt's "Notes on this site": guidatorino
      (headline titles) and the Concordia (category labels read as venues).
- [x] 7. On start, the service marks every report still `running` as failed: a sweep runs in
      the process, so none survives a restart, and nothing could dismiss such a report.
      Checked live: the rebuilt container failed `aac22955` on its first start.
- [x] 8. Census after everything: 925 events (+113), 715 upcoming. Next 14 days: Marseille 117,
      Torino 46 (was 11), Bergamo 35 (was 31), Aix-en-Provence 18. Torino upcoming 20 -> 80,
      Bergamo 78 -> 87 and its towns (Cenate Sotto, Ranica, Treviglio...) the rest.

## Decisions
- Step: `supply` (assumed; it is where the other sweep plans live).
- Dry run and approve by hand rather than auto-write, for a hand run: the Marseille lesson
  (63 new, 12 worth writing) held again today (40 new, 29 worth writing; Torino 138 new, 56;
  Bergamo 35 new, 18). The weekly schedule keeps auto-write (scheduler.md); the Torino and
  Venaria seeds are new, so their first scheduled reports deserve a look.
- Hiroshima's own page lists ~85 nights and one call reads about a dozen (the Eppen skim):
  the city agendas fill in the rest. Chunking would need a date-first layout it does not have.
- Not done: a retry when a vouched page comes back dateless (bergamo-sweep.md's open item).
  Today's Bergamo sweeps lost none; Dome Marseille lost its dates again at advanced, as on
  2026-10-13, so the browser was the answer there, not a retry.
- JDS day pages, sPAZIO211 and Songkick give no time of day for most rows (00:00). Known
  since the first Marseille sweep, not chased.
- Cross-source twins with different names (an arena date on guidatorino, cittando, Ticketone
  and Songkick) are only caught by the embedding check; chosen by hand today, one per event.
- The ARCI portal and teamworld carry national dates (Milano, Genova, Gorizia, Messina) into
  every Italian sweep. Skipped by hand today; a scheduled sweep writes them to their real
  cities, which is off-target rather than wrong (answers-and-direct-sweeps.md said the same).
