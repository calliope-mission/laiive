---
status: active
step: urgent-product-fix
next: release the date-only fix; then corrections in batches with the owner's OK, and the root causes, Ink Club first
---
# Fix the wrong event dates

The owner took the chat down on 2026-10-22 because some events carry wrong dates
(`chat-maintenance-switch.md`). On 2026-10-23 the owner named Ink Club and asked for a review
of every upcoming event against its source (date, venue, city, artists), one verdict per event.

## Steps
- [x] Review: all 616 upcoming events (2026-10-23; every one from a sweep, from 85 source pages)
      checked against the page they came from, read-only, by seven review agents plus Ink Club by
      hand. 471 right, 38 likely right, 3 in doubt, 104 wrong. The list, with the source link,
      what the page says and a confidence per event: the private artifact "laiive Event Source
      Check", https://claude.ai/artifact/RW566jaASqwiivB8tu7k3A
- [x] Owner decides (2026-10-23, Decisions below): hide all 107, sweeps stay on, chat back on.
- [x] Hide: the 107 set to `cancelled` (2026-10-23, owner's OK) through the gateway's owner-edit
      route (`PATCH /api/events/{uid}`) as the admin account, so the pusher's writer did the writes
      and the gateway filed an `entity_edits` row with the old and new status for each. 89 changed;
      18 were already `cancelled` before the review (15 visitbergamo copies, three real
      cancellations). The chat can show 508 upcoming events (597 before).
- [x] Chat back on, 2026-10-23 (`done/chat-maintenance-switch.md`).
- [x] Listings with no time placed by their date in every date window (`executor.py`; Findings).
- [ ] Release it (the retriever ships with the next release).
- [ ] Corrections, in batches with the owner's OK: the facts from the review's "page says", through
      the same edit route, then `status` back to `scheduled`. Duplicates, past and invented
      events, non-music and cancelled shows stay hidden.
- [ ] Root causes (Findings), one small PR each: Ink Club's dating gap first (the sweeps keep
      writing), then visitbergamo, cancelled shows and parking passes, fest.fr districts, old pages.

## Findings
- Ink Club, 2026-10-23: the calendar page still shows July (a "Luglio" heading, entries like
  "GIO 23", no year). Both upcoming Ink Club nights in the graph are July nights moved to
  October, written on 2026-10-08: "Sofa Sessions" stored for 23 Oct (the page says GIO 23,
  Thursday 23 July; 23 Oct is a Friday) and "SWAP PARTY + Marlon dj set" for 24 Oct (VEN 24,
  Friday 24 July; 24 Oct is a Saturday).
- The Bergamo sweep of 2026-10-08 09:17 UTC (report `3a22bbc9`) wrote five Ink Club nights, each a
  July entry put in October with the wrong weekday: PUNK ROCK RADUNO 17 Oct, UBOA 18 Oct, Open
  consolle 21 Oct (all three now past, still in the graph), Sofa Sessions 23 Oct, SWAP PARTY 24 Oct.
  The two later sweeps that day matched the same nights as existing.
- The date resolution (`agent/preparse.py`, in the code since 7492a33 on 2026-09-20) did not run
  on that page. Replayed on 2026-10-23 on Tavily's advanced text of the same page as of 8 October:
  25 of 25 entries dated July or August, none upcoming.
- Why it did not run cannot be shown now: the search container was recreated on 2026-10-20 (its
  logs are gone) and the Wayback Machine has no capture near that day. Two gaps in the code allow
  it: (1) a page counts as vouched only when that sweep's own extract of it succeeded
  (`discovery.py`: `vouched = {hit.url for hit in agenda}`), so when the extract fails the same page
  can arrive as a search hit and be read with no resolution; (2) `preparse.resolve` passes entry
  lines that come before any month heading through silently, so a text that lost its heading is
  neither dated nor flagged.
- The review, 2026-10-23. What is wrong in the 107 wrong or doubtful events (one event can have
  several): venue 41, date 28, time 24, duplicate 22, not music 15, artists 15, past 10, city 8,
  cancelled 7, invented 2.
- Where it comes from:
  - visitbergamo.net: 15 of its 17 events are wrong. They copy Eppen's events with the town as the
    venue, and six took the next listing entry's date.
  - Whole months shifted only twice: Ink Club, and a TicketOne tribute stored for 19 Nov 2026
    that is on 19 Mar 2027.
  - Old content dated into the future: a 2021 article (The Courettes, Pm Warson: four events) and
    a January 2026 concert in Colere (three copies).
  - Off by one entry: three Le Molotov nights took the next row's date, room and time; the same
    slip in Torino (anyplans) and Girona.
  - fest.fr gives only the district ("Marseille 3e"), stored as the venue: 9 events.
  - Cancelled shows still upcoming: 7, three of them with "ANNULÉ" in their own description.
  - Arena parking passes stored as concerts: 5. Comedy, talks, a film, a parking pass: 15 not music.
  - Druso is in Ranica, stored in Bergamo (4); one time stored as UTC (Andrea Motis, 18:00 local).
  - infoconcert's 144 were read right; its 9 errors are infoconcert's own (times that differ from
    the venue, two cancellations and a postponement made after the sweep).
- 18 of the 107 were already `cancelled` when the review ran: every visitbergamo copy the review
  found wrong (15) and three shows their venues called off. The chat never showed them.
- Listings with no time: the writer stores them at their day's midnight with
  `start_time_known = false`, and the date windows read that as 00:00. Every window ends at 06:00
  after its last day, so each took the next day's listings, and "tonight" (from 18:00) dropped its
  own day's. Live, Friday 2026-10-23: "stasera" in Bergamo answered two Saturday listings; across
  the graph, tonight's window held 14 Saturday listings and none of Friday's 5. Now a listing with
  no time is matched by its date, and "still to come" keeps it all its day.
- The chat shows only `status = 'scheduled'` events (`executor.py`, `query_builder.py`), so setting
  an event's status to `cancelled` hides it without deleting it.

## Decisions
- Owner, 2026-10-23: hide every event the review found wrong or in doubt (`status = 'cancelled'`)
  until it is corrected, and each correction needs the owner's OK. The sweeps stay on and keep
  writing (about one written event in six was wrong). The chat comes back now.
