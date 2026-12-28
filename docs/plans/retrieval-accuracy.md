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
- [ ] Retire the model-written Cypher path (owner, 2026-12-17, `agentic-architecture.md`
      session 1). It replaces this item: "`QueryBuilderTool`: schema-aware few-shot, `EXPLAIN`
      before execute, one repair on error or zero rows, standard return shape, cache by
      question shape". First, `done/chat-and-voice-limits.md` step 1 counts the path's share of
      plans; if it is not rare, back to the owner. Goes: `needs_custom_cypher` (field, prompt
      line, classifier prompt v17), the router branch, `_execute_llm_cypher`,
      `flexible_rows_to_cards`, `query_builder.py` and its tests, `validate_read_only`,
      `get_schema`, the query-generation eval set (10 cases), the bench's `query_builder` role
      and the admin console's bench tabs: 33 files. Count and exclusion asks then get a plain
      search. Test: the unit suites, then `make evals` against that plan's baseline.
      Why: the word check misses a `//` inside a string (`safety_guard.py:64`), read mode was
      never tested on Aura, reads have no time limit, counts are dropped, and the
      query-generation set was flaky on develop (qg_002 and qg_003 failed in 4 of 7 runs,
      2026-10-20, `done/event-groups-and-scenarios.md`).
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
- [ ] A failed search is said as one (owner, 2026-12-17, `agentic-architecture.md` session 1).
      Today an embedding or query error, or one unreachable plan of two, goes to
      `result.errors`, which the composer never reads, so the reply says nothing is on
      (`pipeline.py:428-430, 506-513`, `composer.py:69-70`). The composer gets a note per
      failed search ("it could not be checked; never say nothing is on"). Failures reach the
      chat as codes it words in the reader's language, as `graph_unavailable` does; the
      classifier's and the composer's failures too (today an English toast and an English
      sentence). The 2026-10-08 rule stays: only connection errors skip the composer
      (`answers-and-direct-sweeps.md`). Test: a pipeline unit test (an embedding error reaches
      the notes), a composer eval case (a failed search is never "nothing on"), a frontend test
      per code.
