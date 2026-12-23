---
status: blocked
step: supply
next: owner blocks portale.arci.it and re-pins La Piazzetta (#251); Eppen dateless pages
---
# Bergamo sweep

#127 merged. Expect about 56 upcoming candidates.

## Steps
- [x] Deploy search. Run one Bergamo sweep. Read the dry-run report (2026-10-30, see below).
- [x] Club del Ticket as a Bergamo source, for La Piazzetta (owner, 2026-10-30).
- [x] Approve by index after the dedup check (owner OK, 2026-10-30): 49 events written.
- [x] Ticket links on known events, through the production gateway (owner OK): 6 set.
- [x] Songkick Bergamo as a source (owner, 2026-10-30).
- [x] Clear the 82 ticket links that were no address (owner OK, 2026-10-30).
- [x] BoPo (bopoponteranica.it/eventi, Ponteranica) as a Bergamo source (owner, 2026-11-06).
      Read dry twice: Yakamoz (5 Nov) and Gotto Esplosivo (6 Nov), both right, city
      Ponteranica. The rest are talks and dinners.
- [x] The Pane e Guerra choir show (25 Nov) counts as a concert (owner, 2026-11-06). It was
      past the 12,000 characters one call reads; BoPo is now read date-first, in whole
      entries. Read dry twice: the choir show and Gotto Esplosivo, both right.
- [x] Bergamo sweep by hand (c9e3fae6, owner OK, 2026-11-06). Aura DNS flapped, so every
      probe failed; re-probed in the container: 70 exist, 7 similar, 37 new. Written: Gotto
      Esplosivo (tonight) and the choir show, both BoPo. Four more were worth writing and
      were not, because a report takes one approve: STAY CALMO djset (Daste, 23 Nov), La danza
      delle libellule, Ghost il musical (Donizetti), Concerti al Circolino (19 Nov). They come
      with the next sweep that writes. Left out: talks, kids' and comedy shows, Milan, Genoa,
      Vicenza and Verona rows, rows without a venue.
- [ ] Owner blocks portale.arci.it in Supabase `search_sources` (command handed over).
- [ ] La Piazzetta's pin: the writer pinned it on a restaurant of the same name in the
      centre. Owner runs the Cypher in the PR (Aura write by hand).
- [ ] Eppen "carries almost no dates": page 2 on 3 of 4 fetches before; page 1 on
      2026-10-30 (sweeps 4 and 5). Decide retry or drop.

Rejected designs are recorded in `services/search/agent/page_reader.py`. Do not reuse them.

## Sweeps of 2026-10-30 (all dry run, 8 Tavily credits each)
- 1 (002fa7ba) and 2 (316846ce): Aura's write server dropped out of the container's
  routing table and the dedup probes failed (52 of 70, then 74 of 74). Re-probed in the
  container: report 2 was 39 new, 31 exists, 4 similar.
- 3 (cb9f1234): a DNS flap in the container, clubdelticket.com unread.
- 4 (fd7f1f1c): clean. 14 written, Los Palmeras (31 Oct, La Piazzetta) among them.
- Report 2: 17 written (Eppen's nights that report 4 lost to a dateless page 1).
- 5 (2eba8e13), with Songkick: 26 chosen, 18 written (Los Pibes Chorros, 16 Apr 2027,
  among them); the last 8 (Apr-Oct 2027) failed on a DNS flap mid-approve and come with
  the next weekly sweep.
- Left out every time: portale.arci.it (national, all outside the province), choruslife
  talks, a comedian, rows without a venue, the "live" Druso row from Facebook, and
  "similar" rows that were the same night. With auto-write on, the weekly sweep writes the
  ARCI and choruslife ones. portale.arci.it was "trusted" (45 decayed new candidates, 6
  written); owner OK to block it, command handed over (2026-10-30).
- 82 events held a ticket_url that was no address (link text, or a link relative to its
  page). New ones are fixed in code; the 82 were cleared through the production gateway
  (owner OK, 2026-10-30; entity_edits keeps the old values). 0 left.

## Decisions
- 2026-10-30: a new `depth: "schema"` reads a page in headless Chromium for its schema.org
  JSON-LD events whose `addressLocality` is the swept city (`browser.schema_events`). Each
  line opens with the start, so the page is read a few entries at a time; the hall or
  town a listing appends to the name is cut in code; the ticket link is the offer's URL.
- clubdelticket.com: its visible text has no links. The ticket link is the Club del
  Ticket event page, not the conciertosya.com checkout behind it (referral id). The home
  page shows the next 20 nights of every city, about a week; the city filter is only in
  its search box (its JSON feed was not used: the auto-mode classifier refused the call).
- Songkick Bergamo is keyed `www.songkick.com` because `songkick.com` is Marseille's,
  read through Tavily. Tavily's text of the Bergamo page has no dates; its JSON-LD has all
  43 shows. Measured 34 of 34 Bergamo rows, twice. Its ticket link is Songkick's own page.
- The sweep's dedup probes read with READ_ACCESS, as the retriever does.
- A ticket_url that is not an http(s) address is dropped in the shared draft coercion; a
  relative one is joined to its page first (search extraction).
- Not fixed: geocode_venue asks by name before the stated street, so a common name
  ("La Piazzetta") wins over a right address. Needs its own plan if it recurs.
