---
status: done
step: supply
next: none; San Francisco and London are on the weekly calendar only if the owner adds London
---
# London sweep, and a deeper San Francisco one

Owner (2026-11-05): sweep London, deeper than before: venues, local agendas and DJ sets. Do
the same for San Francisco's DJ sets, local agendas and clubs. Then feed the graph.

## Steps
- [x] London in `FOREIGN_CITIES`, English phrasings shared with San Francisco; six more of them
      for DJ sets, clubs, venues' calendars and local listings.
- [x] Songkick for London and San Francisco, read for its schema.org events: three pages of
      London's listing and of its electronic one, two of San Francisco's.
- [x] 19hz.info, the Bay Area's electronic listing, as a San Francisco source.
- [x] A "Thu: Nov 5" line opens an entry (`extraction._DATE`), so 19hz is read in chunks.
- [x] One dry-run sweep each, 50 searched pages instead of 25 (container setting).
- [x] Approved by index: London 209 written, San Francisco 287, 0 errors.
- [x] Container back without the override (auto-write on, 25 pages), with the fix below.
- [x] Fix: "London" became "Greater London" (see Decisions), in the writer and the resolver.
- [x] Owner OK (2026-11-06): City "Greater London" renamed "London" (one Cypher in the
      container, 87 venues kept). The backfill's repair (80 venues, through the gateway)
      pinned 33 venues across the graph; London is 86 of 87 on the street (The Steelyard
      left on the centroid).
- [x] "concerts in London this week" on production: "Plenty of concerts in London this
      week", Skepta, Walk Off The Earth, Howling Bells. PRs #262 and #263 merged.
- [x] Released v0.20.0 (#264), retriever and pusher deployed first; the London chip is live.

## Sweeps of 2026-11-06
- London (088fa365): 252 candidates, 209 written. Songkick carried most, its electronic
  listing the clubs (Phonox, fabric, KOKO, Night Tales, Drumsheds); search reached Skiddle,
  Dice and the Vortex. Left out: Brooklyn, Manchester and Boiler Room's cities, the jazz
  festival's rows with no venue, a comedian, a kids' rave, nights listed twice.
- San Francisco (50ad899d): 420 candidates, 287 written; 19hz gave about 200 club nights.
  Left out: Sacramento, San Jose, Santa Cruz and the rest outside San Francisco, Oakland and
  Berkeley; "TBA" venues; comedians, ballet, dance shows, talks. Twins left out by hand, which
  the sweep's dedup did not see: a 19hz night also on Songkick under the act's name alone, and
  nights written on 2026-11-05 from August Hall, technobeatscloud and the Bandshell.
- The local gateway answered 504 on both approves (209 and 287 writes, minutes each); the
  service wrote on and the reports say so. Wait on the report, never re-approve.

## Decisions
- Tried for London and left out: ra.co (Cloudflare block in the browser, Tavily cannot fetch),
  Skiddle (CloudFront 403), dice.fm (draws nothing in 20 s), fabric (cookie wall only). London's
  club nights come from search and Songkick's electronic listing.
- The deeper page budget is a hand-run setting (`SEARCH_SWEEP_MAX_PAGES=50` in a scratchpad
  compose override), not a new default.
- 2026-11-06: Nominatim answers "London" with Greater London, and `canonical_city_name`
  renamed the city after it: 209 events on a City "Greater London", and the chat read
  "London" as the venue ICA London ("nothing at ICA London this week"). A wider name holding
  the asked one now keeps the asked name. A London street names its borough as its town, so
  `in_town` also takes "Greater London" in the display name for London (`METRO_AREAS`).
