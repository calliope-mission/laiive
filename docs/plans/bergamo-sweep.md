---
status: active
step: supply
next: owner OK to approve the 2026-10-30 dry run; Eppen page 2 retry or drop
---
# Bergamo sweep

#127 merged. Expect about 56 upcoming candidates.

## Steps
- [x] Deploy search. Run one Bergamo sweep. Read the dry-run report (2026-10-30, see below).
- [x] Club del Ticket as a Bergamo source, for La Piazzetta (owner, 2026-10-30).
- [ ] Owner OK on the candidates to approve (Aura write).
- [ ] Eppen page 2 "carries almost no dates": Tavily stripped dates on 3 of 4 fetches,
      about 37 candidates lost. Decide retry or drop.

Rejected designs are recorded in `services/search/agent/extraction.py`. Do not reuse them.

## Decisions
- 2026-10-30: clubdelticket.com is read with a new `depth: "schema"`: headless Chromium,
  then only the page's schema.org JSON-LD events whose `addressLocality` is the swept city
  (`browser.schema_events`). Its visible text has no links, so the ticket page would be lost;
  the JSON-LD carries the exact start and the offer URL, which becomes `ticket_url`.
  The ticket link is the Club del Ticket event page, not the conciertosya.com checkout
  behind it (that link carries Club del Ticket's referral id).
- Ceiling: the home page shows the next 20 nights of every city, about a week. The page's
  city filter is only in its search box (the site's JSON feed was not used: the auto-mode
  classifier refused a call to it). Read that box if a week ahead falls short.
