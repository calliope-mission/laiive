---
status: active
step: supply
next: owner OK to approve reports fd7f1f1c and 316846ce by index; Eppen dateless pages
---
# Bergamo sweep

#127 merged. Expect about 56 upcoming candidates.

## Steps
- [x] Deploy search. Run one Bergamo sweep. Read the dry-run report (2026-10-30, see below).
- [x] Club del Ticket as a Bergamo source, for La Piazzetta (owner, 2026-10-30).
- [ ] Owner OK on the candidates to approve (Aura write), then approve by index.
- [ ] Owner OK to fix ticket links on known events (PATCH through the gateway, see below).
- [ ] Eppen "carries almost no dates": page 2 on 3 of 4 fetches before; page 1 on
      2026-10-30 (sweep 4). Decide retry or drop.

Rejected designs are recorded in `services/search/agent/extraction.py`. Do not reuse them.

## Sweeps of 2026-10-30 (all dry run, 8 Tavily credits each)
- 1 (002fa7ba) and 2 (316846ce): Aura's write server dropped out of the container's
  routing table and the dedup probes failed (52 of 70, then 74 of 74), so every night read
  "new". Re-probed in the container: report 2 is 39 new, 31 exists, 4 similar.
- 3 (cb9f1234): a DNS flap in the container, clubdelticket.com unread.
- 4 (fd7f1f1c): clean. Los Palmeras at #26 with street, prices and ticket page.
- To approve, report 4: 2, 5, 14, 15, 16, 22, 26. Owner's call: 4 (Dieci10 Halloween
  party, no act), 7 (Dieci10 jazz night, similar), 28 and 31 (musicals).
- To approve, report 2 (Eppen nights page 1 lost in report 4): 13, 14, 15, 16, 18, 21, 25,
  29, 30, 32, 37, 39, 43, 51. Owner's call: 20 (Druso balera, no act), 24 (library
  reading with music?), 33 (L'esule di Roma 10 Nov, similar to its other dates).
- Never: portale.arci.it (11 nights, all outside the province: Torino, Padova, Mantova...),
  choruslife talks (Buffa, Poli), Eleazaro Rossi (comedy), visitbergamo rows without a
  venue, the "live" Druso row from Facebook. With auto-write on, the weekly sweep would
  have written the ARCI and choruslife ones.
- Ticket links on known events: Fiorella Mannoia (98b1fef8) and Gigi D'Alessio
  (ca90e66f) have none; choruslife.com gives their arena pages. Three Druso nights
  (613e2426, c28d588b, 44fa7eaf) hold "Acquista i biglietti" as their link.

## Decisions
- 2026-10-30: clubdelticket.com is read with a new `depth: "schema"`: headless Chromium,
  then only the page's schema.org JSON-LD events whose `addressLocality` is the swept city
  (`browser.schema_events`). Its visible text has no links, so the ticket page would be lost;
  the JSON-LD carries the exact start and the offer URL, which becomes `ticket_url`.
  The ticket link is the Club del Ticket event page, not the conciertosya.com checkout
  behind it (that link carries Club del Ticket's referral id).
- The performer field is not passed on (lower case on this site, the model copied it), and
  the source note carries La Piazzetta's street from Songkick (Via per Grumello, 24127).
- Ceiling: the home page shows the next 20 nights of every city, about a week. The page's
  city filter is only in its search box (the site's JSON feed was not used: the auto-mode
  classifier refused a call to it). Read that box if a week ahead falls short.
- The sweep's dedup probes read with READ_ACCESS, as the retriever does.
- A ticket_url that is not an http(s) address is dropped in the shared draft coercion.
