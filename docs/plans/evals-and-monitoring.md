---
status: active
step: evals
next: E3, the baseline: `make evals` three times on today's models, then once more setup three times
---
# Evals and monitoring (program phase 3)

Evals come before optimisation: accuracy, cost and voice work are claims until a suite
can tell whether a change helped.

## Done
- Tracing on Arize Phoenix (`laiive_shared/tracing.py`): one `turn` span per request with
  `moderate -> classify -> route -> execute -> compose`, carrying the gateway request id.
  `run_turn` is a sync generator, so parenting is passed explicitly (`stage`/`start_child`).
- Response capture in `eval_records` (retriever) and `push_records` (pusher). The gateway
  logs requests only, on purpose.
- Suites: classifier (36 cases), cypher (execute-and-compare), retrieval (14 cases on a
  throwaway Neo4j, every push), answer quality (12 cases), safety (7). The model tier runs
  by hand, weekly: `make evals` (owner, 2026-10-13: no scheduled workflow and no OpenAI key
  in GitHub; the workflow was removed). First batch 2026-10-13: 57 of 59, one real bug
  ("other towns near X" lost its radius, fixed in #159), one flaky composer case.
  Routing suite dropped: `tests/test_router.py` covers it.

## Steps
- [x] Before deploy: `supabase db push` (table `push_records` missing live); pusher needs
      `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` Fly secrets. Merge PR #128.
      Done 2026-10-08: migration pushed, secrets set (digests match the retriever's),
      all four services deployed, shipped in v0.7.0.
- [x] PR the local branch `chore/one-fake-neo4j-session` (`88d8fad`), stacked on #128.
      Rebased onto develop 2026-10-08 (now `9193382`, clean); shared 224, pusher 91,
      search 142 pass.
- [x] Fix the 6 classifier gaps xfailed in `services/retriever/evals/README.md`.
      Prompt v3, 2026-10-08: live run 20 of 20 green. How each closed: README section.
      Decision: rules that must always hold (no history means first_query; near me with no
      location asks where) live in `classifier.enforce()`, not the prompt. `nearby` left the
      query_type list, since the router reads `near_me` alone.
- [x] Composer names the event and act when there is one result. Prompt v3, 2026-10-08:
      one rule; live answer-quality suite 10 of 10, twice.
- [ ] `python -m evals.run --models a,b` CLI: deferred to model-routing.

## End-to-end suite (owner, 2026-11-07)
Why: every suite tests one stage alone. Nothing runs a real ask through the whole turn
and checks which events the person gets. That is the number that moves when a model or a
prompt changes, so it comes before model comparison and before DSPy.

Design:
- One test file, `tests/test_turn_cases.py`, marked `integration` and `graph`. It builds
  the real `Pipeline` over the frozen graph (`frozen_graph` fixture) and runs
  `run_turn` per case. The geocoders are swapped for `_FrozenGeocoder`; OpenAI is live.
- Cases in `evals/datasets/turns/test_cases.json`: the message, optional history,
  location and timezone, and what a reader expects: `must_show` / `must_not_show`
  (the fixture's `uid_hint`s), or `asks_back: true` when the turn should ask a question.
  The reply also passes the composer suite's rules (sentence budget, language, no leak).
- Asks come from real chats (`conversation_logs`, thumbs down first), rewritten in our
  own words: no user text in the repo, the same rule as `failure_modes.json`. A real ask
  naming a place the fixture lacks gets events added to `graph.json`, then
  `freeze_embeddings.py` re-run.
- Score per case: share of `must_show` found, any `must_not_show` is a fail. Recorded as
  a new `turns` suite in `tests/eval_runs.py`, so `eval_runs` and the console see it.
- Model comparison needs no new code for OpenAI models: `CLASSIFIER_MODEL`,
  `COMPOSER_MODEL` and `QUERY_BUILDER_MODEL` are settings, and each run records the
  model. Run a setup 3 times and compare the runs; one run is noise.
- Ceiling: the fixture is clean, so this measures the chat flow, not the live graph's
  mess (duplicate venues, bad pins). A frozen copy of Aura is a later, separate tier.

Steps:
- [x] E1. Pick about 30 asks from `conversation_logs` + `turn_feedback`; write them as
      cases; add the events they need to `graph.json`; re-freeze embeddings. Check the
      existing retrieval cases still pass with the new events.
      Done 2026-11-07: 32 cases from 549 turns (62 rated, 59 down). Seven events at the
      Bergamo venues users asked about (coordinates read from Aura), two towns 7-8 km
      out, one bar on two branches. Three retrieval cases followed: price and Italy gained
      the new events; near-me-from-bergamo now stops at the 3 km ring
      (`near-me-from-bergamo-stays-in-town`) and its cap check moved to a Girona case.
- [x] E2. `tests/test_turn_cases.py` + the `turns` row in `eval_runs.py` + `make evals`.
      Done 2026-11-07, run 4 to 7 times: 23 of 32 pass, 9 known gaps (below).
- [ ] E3. First baseline: 3 runs on today's models. Then one cheaper setup (for example
      `gpt-4o-mini` as composer), 3 runs, compared in the console.
- [ ] E4. Per-case cost and time in the run record (today only per suite), so a cheaper
      model shows what it saves.

Known gaps found by the first runs (each one a user reported; not fixed here, each fix
is its own plan once the owner orders them):
- "dieci 10" read as ten o'clock, so the bar Dieci10 is lost.
- An event asked by its own name (the Candlelight Morricone night) is not found.
- "Not Bergamo itself" is not kept when widening to the towns around.
- A follow-up city change sometimes narrows to "right now" (3 of 7).
- Leaving a genre out ("not rock") finds nothing.
- The genre stays in the user's words: "elettronica" and "dj" match nothing.
- "Clubbing" brings a rock gig at a venue typed club.
- A one-word typo is answered in German.

Decisions (2026-11-07):
- A red that is the model's fair reading is a label error, fixed by rewording the ask
  and a `label_note`: "after 10pm" and "DJs playing" both read as tonight.
- The language detector misreads short replies full of foreign place names; those two
  cases skip that check (`check_language: false`), as the composer suite does.
- Variance seen in 1-2 of 7 runs, not gaps: `everything-in-bergamo` (language),
  `follow-up-city-in-spanish`, `venue-split-in-two-words`; also `qg_003` in the
  query-generation suite (1 of 4).
- A frozen copy of Aura was not built: the Aura read showed the live mess (three
  ChorusLife Arena venues, two Daste), which the dedup plan owns.

## Baselines (live graph, 2026-08-18)
- 35 venues stamped `venue`, none beyond the 25 km city guard.
- Genre reachability 55 of 57 events. 48 fake "free" prices cleared (lossy), 30 fake
  midnight starts marked date-only. No duplicate events; duplication is in venues.
