---
status: done
step: supply
next: none; genres is next in the owner's order
---
# Event data quality: unknown times and event names

From the 2026-10-10 feedback replay (wrong-event-data thread).

## Owner decisions (2026-10-10)
- A time the page did not give is shown as "time unknown", never as 00:00.
- An event without its own name is named after the artist only, never
  artist + venue.

## What was found (2026-10-11, read-only count on Aura)
- The flag already existed: the writer stores `start_time_known`, the card hides
  the hour when it is false. 43 of 341 events had it false.
- But 62 swept events sat at exactly 00:00 with the flag TRUE. The extraction
  model writes "T00:00:00" for a date-only page (the prompt says not to), and
  `has_explicit_time()` reads "00:00" as a stated time. All 62 were read by
  hand: operas, arena shows, jazz nights; none a real midnight show.
- The name "<artist> live at <venue>" came from our own writer fallback, not
  from extraction. 3 saved events carry it, all promoter submissions.
- The reply text got the raw `start_at`, so it could say "at 00:00" too.

## Steps
- [x] 1. Writer: a swept event at exactly 00:00 is saved as time unknown. A
      promoter who types 00:00 keeps it.
- [x] 2. Card: the date plus "time unknown" (en/es/it/ca). The reply gets the
      date and "(time unknown)", never the midnight.
- [x] 3. Name rule in the shared writer (`event_name()`): the event's own title,
      else the artists' names. Both duplicate probes (writer and sweep) also look
      for the old "live at" name, so a resweep does not copy a saved event.
- [x] 4. Backfill (owner's OK 2026-10-11; the owner ran it, `left: 0`):
      - the 62: `start_time_known = false` where `source = 'admin_search'`,
        the time is 00:00 and the flag is true;
      - the 3 "live at" names renamed to the artist only (promoter-owned rows).
      Then `legacy_event_name()` and the two-name probe were removed. The 3 renamed
      events lost their embedding (re-embedding failed in the owner's shell with
      "invalid model ID"; it works from the service config), so the next sweep's
      backfill embeds them again.

## Decisions
- 2026-10-11: midnight from a sweep means "no time", without reading the page
  again. Checking each page was the plan's first idea; the 62-of-62 sample made
  it unnecessary. Cost: a real midnight DJ set found by a sweep shows "time
  unknown" instead of 00:00. That is less information, not a wrong one.
- 2026-10-11: no "strip ' at <venue>' from a name" rule. Every artist + venue
  name found came from our own fallback, now gone.
- 2026-10-11: no extraction prompt change. The prompt already asks for a date
  only; changing it needs a truth measurement on pages, and the writer rule
  covers it either way.
