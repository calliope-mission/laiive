---
status: todo
step: retrieval
next: step 1, the tests that fail today
---
# A failed place lookup is not "no such place"

When the map service (Nominatim) does not answer, the code stores "this place does not exist". The
chat then says nothing is on there, and goes on saying it after the service is back.

It finishes a decision of 2026-12-17: a failed search is said as one (`agentic-architecture.md`,
session 1, "Failure"). That was built for the graph and the models, not for the map.

## What happens today

Checked on 2026-12-30; the first two were run.

- `_request` answers None for "no match" and for "no answer" alike, and `geocode` stores both
  (`laiive_shared/geocode.py:147-171, 346-348`). A stored miss lasts seven days in Redis (pusher,
  search). In the retriever, which has no Redis, it lasts until its machine is replaced.
- The promoter's chat asks "I could not find a town called Bergamo — which city is it in?" during
  the outage and after it (`checks.py:225-238`). Its own comment says an outage asks nothing.
- The chat answers "nothing on" for a place that is no town in the graph
  (`executor.py:1101-1103, 1179-1187`), because only `outcome.error` is told to the composer
  (`pipeline.py:458-460`).
- A new night in a town never looked up before is written with no country and its hour as UTC
  (`neo4j_writer.py:500-518`). With an empty country the town is a second node beside the real one
  (`:553`), and the hall under it a second hall.
- The weekly backfill marks the hall as checked and leaves it alone for seven days
  (`services/search/agent/graph.py:305-339`).
- The address lookup hides its failures too: `tavily.search` answers an empty list
  (`tavily.py:67-69`), `resolve_address` answers None, and None is stored
  (`geocode.py:319-325`).

## How

`laiive_shared.geocode` raises `PlaceLookupFailed` when the service does not answer, and stores
nothing. "No match" stays None and is stored as now. Each caller then says what it does:

| Caller | On a failed lookup |
|---|---|
| Chat, a place outside the graph (`executor.py:1101, 1179`) | "could not check right now" (`search_failed`), only when nothing was found |
| Chat, a town's local name (`resolver.py:440`) | goes on with the name as typed, as now |
| Promoter's chat, the town check (`checks.py:226`) | asks nothing |
| Writer, two towns compared (`neo4j_writer.py:242`) | two names are two towns, as now: a double can be merged later |
| Writer, the town of a new night (`:464`) | takes the country and the point of the town the graph already holds; for a new town writes nothing and answers "try again in a moment" |
| Writer, the hall (`:473`) | the town's middle, with a warning, as now; not marked as checked, so the next backfill looks again |
| Writer, an edit (`:1253`, `:1471`) | keeps the pin it had, and says so |
| Weekly backfill (`graph.py:234, 297-303`) | leaves the hall unmarked; stops after five failures in a row |

One trap in the chat: `_execute` tries the wider search after it has already found a few nights
(`executor.py:1041-1066`). A lookup that fails there must not throw those away.

## Steps

- [ ] 1. The tests, red today. Shared: an HTTP error raises and stores nothing, a real "no match" is
      stored; the town check asks nothing. Retriever: with the map down, an unknown place is
      `search_failed`, and a search that found two nights keeps them. The genuine miss of
      `tests/unit/test_executor.py` stays an empty answer. Search: the backfill leaves the hall
      unmarked; a failed address lookup is not stored.
- [ ] 2. `geocode.py` raises. In the same change every caller of the table catches, or a map outage
      would fail writes that pass today.
- [ ] 3. The address lookup says when it failed: `tavily.search` raises and `resolve_address` lets
      it through; `_resolved_address` already stores nothing then. The three other callers of
      `tavily.search` (`sweep.py:415`, `pipeline/discover.py:236`, `pipeline/profiling.py:308`)
      catch it, go on, and count it for `search-failures.md`.
- [ ] 4. The writer's new-town rule. Tests in `services/shared/tests`: a known town is written with
      its country with the map down; a new one is refused and nothing is written. The pusher answers
      it as a 503 to try again, and the sweep's row stays unwritten for the next run.
- [ ] 5. A region is not "nothing on" either. "Concerts in Lombardy" is refused as too wide
      (`executor.py:1104-1112`) and the reply says nothing is on. Hand the composer a note: too wide
      to search, ask for a town.
- [ ] 6. Compare: a composer case and turn cases for the map down and for a region; both suites
      three times before and after; `make check`.
- [ ] 7. The three towns in the graph with no country: Estoril, Cacém and Castelló d'Empúries (9
      nights, read on 2026-12-30). Not an outage: the town lookup takes only a city, town, village
      or hamlet (`geocode.py:51`), and the map files them as districts and a municipality. The first
      district called Estoril in its answer is in Brazil, so a wider filter alone would be wrong.
      Give them their country by hand (Aura write, owner's OK), and let `census` list towns with no
      country so the next one is seen.

No clean-up of what is stored now: the misses in Redis end within seven days, the retriever's file
goes with the deploy.

## Decisions

- Owner, 2026-12-30: step `retrieval`; fourth in line.
- Owner, 2026-12-30: with the map down, a night in a town the graph does not know is refused with
  "try again in a moment". Why: it would be stored an hour or more off, under a second town. Cost
  accepted: that promoter has to press publish again later.
