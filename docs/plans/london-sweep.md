---
status: active
step: supply
next: read the London and San Francisco dry-run reports, approve by index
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
- [ ] One dry-run sweep each, 50 searched pages instead of 25 (container setting).
- [ ] Approve by index after reading the candidates.
- [ ] Container back without the override. PR to `develop`.

## Decisions
- Tried for London and left out: ra.co (Cloudflare block in the browser, Tavily cannot fetch),
  Skiddle (CloudFront 403), dice.fm (draws nothing in 20 s), fabric (cookie wall only). London's
  club nights come from search and Songkick's electronic listing.
- The deeper page budget is a hand-run setting (`SEARCH_SWEEP_MAX_PAGES=50` in a scratchpad
  compose override), not a new default.
