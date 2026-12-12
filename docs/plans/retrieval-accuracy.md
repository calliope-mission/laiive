---
status: todo
step: retrieval
next: run sub-queries in parallel and fuse with reciprocal rank fusion
---
# Retrieval accuracy (program phase 5)

No change ships without a recall or precision number from the evals step.

- [ ] `pipeline.run_turn` runs sub-queries serially. Run them in a thread pool (never
      `async def` around blocking work) and fuse with reciprocal rank fusion over time,
      distance, geocode precision, text and vector score.
- [ ] `router.route` picks one leg, and `free_text` beats structured constraints. A plan should
      carry several legs whose results fuse.
- [ ] Full-text index over event name/description and artist names, as its own leg.
- [ ] `QueryBuilderTool`: schema-aware few-shot, `EXPLAIN` before execute, one repair on
      error or zero rows, standard return shape (then delete `flexible_rows_to_cards`),
      cache by question shape.
      Found 2026-10-20 (docs/plans/done/event-groups-and-scenarios.md): the query-generation set is
      flaky on develop. qg_002 invents `datetime().plusDays(14)` and qg_003 writes
      `(v:Venue)-[:HOSTED_AT]->(e)` backwards; one of the two failed in 4 of 7 develop runs.
      `EXPLAIN` plus one repair would catch the first; the second returns zero rows, so the
      zero-row repair would catch it.
- [ ] Empty-result ladder: drop the weakest constraint, widen dates, widen radius; report each
      rung through `Outcome.note`.
      First rung done 2026-10-14 in `conversation-improvements.md` step 3: a thin answer
      counts each constraint dropped on its own (`Executor.alternatives`) and the reply
      suggests the one with events, with its count. Still open: running the best rung as
      the answer itself, and combining rungs.
      Owner, 2026-10-10: when nothing matches, the reply says so plainly and suggests a
      concrete way to widen, from what the ladder found ("no rock in Torino this week;
      3 next week"). The replay's "rock in Torino" and "DJ in Bergamo" turns had no
      entries in the graph; today's reply says "none" but suggests blindly.
