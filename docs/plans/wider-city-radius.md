---
status: todo
step: retrieval
next: the owner picks the default ring (proposed 20 km) and the order (proposed nearest first); then build
---
# A city ask looks around the city by default

Owner, 2026-11-11, while the Bergamo sweep moved into the province: "The retriever should
search for a wider radius by default; if too many events are in the answer, suggest a filter
by distance, genre or dates."

## Today
- "concerts in Bergamo" is a template query on the city itself. The circle around it
  (`executor._execute_around_place`, the rings 1, 2, 3, 5, 10, 15, 20, 30, 50 km from the
  graph's City centre) runs only when the city alone has fewer than
  `location_min_events` (5) nights, or when the user said "near Bergamo" (radius 30).
  So a night in Seriate, Osio Sopra, Ranica or Curno never shows for "in Bergamo" while the
  city has five of its own, and most of the new province sources are there.
- Too many: past two pages (20 cards) `pipeline.many_results_note` already tells the
  composer to suggest, in one sentence, narrowing by genre or a start time, and by a
  shorter distance when the search had a centre (owner, 2026-10-14). Dates are not in it.

## Proposal
1. A named city with no distance typed is searched as the city plus a default ring around
   its centre, `city_default_radius_km`, proposed 20 km: the towns around the city
   (Seriate, Dalmine, Osio Sopra, Curno, Alzano, Ranica, Stezzano, Ponte San Pietro), not
   the upper valleys or the lake, which a "near Bergamo" or a typed distance still reach.
   Code owns the number, the model never sets it. "near X" keeps 30,
   and a typed distance wins as today. The note tells the composer it searched within N km
   and to say which town each night is in, as the "near X" note does.
2. Order: nearest first inside the ring, as "near X" does today (proposed), or by date.
3. The narrowing sentence adds dates ("a day or a weekend"), beside genre, start time and
   a shorter distance, so all three asks the owner named are offered.
4. Checks: the executor tests for "in X" (the ring always runs, the city's own nights
   first when nearest-first ties), `many_results_note`, the turn and classifier eval sets
   for city asks (`make evals`, about $0.08). The same rule covers every city (London,
   Marseille, San Francisco), so the number must suit them too.

## Decisions for the owner
- The default ring: 20 km (proposed), 30 km like "near X", or the province's own size.
- The order: nearest first (proposed) or by date.
- Whether the narrowing offer also becomes chips (one per filter), like the "further" chip
  today. Not proposed now: the sentence first, chips once the evals show it is used.

## Steps
- [ ] 1. Owner answers the three decisions above.
- [ ] 2. Executor: the default ring for a city ask, setting in `config.py`, tests.
- [ ] 3. `many_results_note`: dates in the narrowing sentence, test.
- [ ] 4. `make check`, `make evals`, PR.
