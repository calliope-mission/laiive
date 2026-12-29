---
status: done
step: retrieval
next: none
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

## Steps
- [x] 1. Owner answers the decisions (2026-11-12): "retreiver ring to 20km". Order and
      chips were not answered; built with the proposals (nearest first, no chips).
- [x] 2. Executor: a city whose own nights matched the template is answered from a circle
      around the graph's City centre, the rings starting at `city_default_radius_km` (20):
      20 km when it holds five nights, else 30 or 50. One read out to the cap, as the
      rings already did; the city's own nights come first because they are nearest. The
      note says "searched within 20 km of X, nearest first ... say which town".
      Tests in `test_executor.py` (`TestAroundAPlace`, the happy path still never geocodes).
- [x] 3. `many_results_note`: past 20 cards the reply also suggests "dates (a day or a
      weekend)", unless the ask is already one day (`classifier.widen_day`), test.
- [x] 4. `make check`, the owner's `make evals` (it posts its rows to Supabase), PR. Merged into
      `develop`; the full eval runs of 2026-12-22 and 2026-12-28 include it.

## Decisions
- The default ring is 20 km (owner, 2026-11-12). Nearest first, no chips (the proposals;
  the owner did not object).
- The ring applies only when the city's own nights matched. A place the template found
  nothing in keeps the old path: the box of a neighbourhood ("Kreuzberg") answers alone
  when it holds five, and a thin answer grows from 1 km. A neighbourhood must not turn
  into its whole city.
- A city answer costs one Aura read more (the City centre, then the circle); Nominatim is
  still never called while the graph holds the city's centre.
- Left as it was: a thin city answer counts its alternatives inside the city, not inside
  the ring ("near X" already did the same). Worth a look if the counts read wrong.
