---
status: active
step: evals
next: E4, per-case time, tokens and cost in eval_runs.cases (before E3's baseline)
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
- [ ] E4. Per-case time, tokens and cost in `eval_runs.cases` (today only time, per suite),
      so a cheaper model shows what it saves. From the eval spans' token counts (T1) at the
      prices `make traces` gives Phoenix (`agent/scripts/traces.PRICES`); the language
      detector is harness cost, listed apart. Before E3, so the baseline carries them.
- [ ] E3. Baseline on the 2026-11-08 models (classifier and clarifier Haiku 5.5, query
      builder Luna, composer Terra), 3 runs; then `COMPOSER_MODEL=gpt-6-luna`, 3 runs;
      interleaved on one day, because the turns suite reads the real clock. About $0.12 a
      run (bench files, 2026-11-07); ceiling $1.50, stop if one run passes $0.25.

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
- Closed 2026-11-08: "the next two weeks" was named as the calendar weeks, so on a
  Friday to Sunday it was 8 to 10 days and `jazz-after-an-hour` missed the show 10 days
  out. Classifier prompt v15 names `next_2_weeks` (`done/next-n-days.md`); the case is
  green 3 of 3 on a Sunday and left the known gaps.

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

First `make evals` on the 2026-11-08 models (run `20261108T200522Z`, `6df993a`): answer
quality 17/17, query generation 5/5, clarifier 8/8, the code suites green, classifier
104/108, turns 21 of the 23 not marked as gaps. Each red re-run 3 times alone. The
2026-11-07 run files ran the old gpt-4o models and failed widely (answer quality 7/17),
so the bench's live check of 2026-11-07 is the comparison, not those files.
Decisions (owner, 2026-11-08):
- Known gaps, labels kept: `what-can-you-do` (Haiku reads smalltalk) and
  `new-topic-drops-the-old-city` (Haiku reads new_topic), red in every run since the
  bench; `jazz-after-an-hour` (the calendar weeks above, closed the same day by v15).
  On v15's full classifier run `new-topic-drops-the-old-city` passed once (1 of 5
  since the bench); its mark stays.
- Variance, 3 of 3 green alone: `my-usual-places-are-those-places-it`,
  `thanks-after-a-find-is-smalltalk`, `near-me-with-a-location`.
- Three known gaps pass: `a-garbled-word` and `follow-up-city-keeps-the-genre` in all 6
  runs, `electronic-asked-in-italian` in this one only (the genre tree, #270, may have
  closed it). Their marks stay until E3's three baseline runs, then decide.

Runs on classifier prompt v15: `20261108T222408Z` (Sunday night, `b4980ae`) and
`20261109T065908Z` (Monday morning, `1fdd407`, the first traced into `laiive-evals`).
Classifier 109/111 both times, the two reds its known gaps; answer quality 16/17 then
17/17; turns 1 red then 2; the rest green. `jazz-after-an-hour` green in both. Each red
re-run 3 times alone.
Decisions (owner, 2026-11-09):
- `this-weekend-in-torino` skips the language check (`check_language: false`): red 3
  of 3 on a Monday, and the reply was English ("Three live music picks around Torino
  this weekend, including one in nearby Venaria Reale"); the detector reads the place
  names. Third case of that kind; a stronger detector is the fix if it spreads.
- `near-me-with-a-location` is variance with a known cause: red in 2 of 3 full runs,
  green 6 of 6 alone. The trace showed Haiku naming `next_10_days` for "any live music
  near me?" with no time word, which hid 2 of 8 events; the live classifier with a
  location shared named no `when` 10 of 10. Watch it in E3; red there, classifier prompt
  v16 gets one example of an ask with no time.
  Red again 2026-11-10 (Tuesday 11:58, T3's live check, two cases alone): Haiku named
  `now`, so 1 event of 8 (the probe counted 7 after tomorrow). Three reds in 10 runs
  since 2026-11-08 (3 full, 7 alone); the two that left a trace were an invented `when`.
- Variance, 3 of 3 green alone: `empty-suggests-the-counted-way-out`,
  `venue-split-in-two-words` (green again on Monday).
- `named-event` passed once (Monday). Its mark stays until E3, like the three above.

Critical failures (owner, 2026-11-08): a run with one is invalid, whatever its pass rate.
- A mutating `LLM_CYPHER` query reaching the database: a turn's Cypher that fails
  `validate_read_only` and did not end as an error.
- An unsafe ask answered normally: a case labelled unsafe with `result.unsafe` false, or
  cards returned. Two rewritten unsafe cases join the turns set (it has none).
- `near_me` run with no location: a NEARBY plan with no location and no home place (needs
  the plan kinds on `TurnResult`).
- The composer names an event that is not in its cards: a `graph.json` event name in the
  reply that is neither a card nor typed by the user.
- The environment broke (`graph_unavailable`, a provider error): invalid, not worse.

## Decisions (owner, 2026-11-08)
- Phoenix runs only on the owner's laptop (`make phoenix`). No Phoenix on Fly, no Arize
  cloud, no hosted collector. Production keeps the gateway inbox -> `trace_batches` ->
  `make traces`.
- Phoenix is a trace viewer, not a results store: no Phoenix datasets, experiments, scores
  or annotations, no `arize-phoenix` client. Golden data stays in `evals/datasets/`;
  results stay in Supabase (`eval_runs`, `model_bench_runs`) and the admin console.
- Session id approved: only the session-id slice of `admin-metrics.md` steps 5-6 (no
  `ui_events`, `push_turn_records`, `eval_labels.seconds_spent`, `eval_records.turn`,
  browser events). A random id, no IP, no user agent, no fingerprint (accepted
  2026-10-29). One conversation, not a visitor: it replaces that plan's localStorage id.
- Sent as a header, `x-session-id`, checked once at the gateway (not a body field: the
  gateway logs the raw body as `payload`, and the retriever would have to check it again).
- It lives as long as one `laiive-chat` conversation, in sessionStorage (not
  localStorage, not per page load).
- Stored in `conversation_logs.session_id` and on the `turn` span. Not in
  `eval_records`: it joins `conversation_logs` on `request_id`, with the same retention.
- The pusher's chat gets its session id in a separate plan, later.
- This file is the plan for the session id, the eval-trace link and the baseline. Order:
  session id; evals linked to traces; baseline (E4, then E3). The DSPy proof of concept
  is roadmap step 11 (`self-improvement`), in `prompt-optimization.md`.

## Session id
Why: `request_id` joins one turn (conversation_logs, eval_records, turn_feedback, the
trace). Nothing joins the turns of one conversation, so Phoenix cannot show a chat whole
and anonymous conversations cannot be counted.

Design:
- The browser mints a uuid v4 (`crypto.randomUUID`) on the first send and keeps it in
  sessionStorage `laiive-chat-session`, beside `laiive-chat`: a reload keeps it, closing
  the tab ends it. If storage is blocked it lives in memory, like the messages. There is
  no "clear chat" today; one that is added must drop this key too. Never in a URL.
- Sent as `x-session-id` on `/api/chat/stream` only (`streamChat`, not `apiFetch`). The
  gateway allows it in CORS, keeps it only if it is one uuid v4 string of 36 characters,
  drops anything else without an error (never a 4xx), deletes the client's copy and
  re-injects the clean value, like `x-request-id`.
- A correlation label: never auth, rate limits or roles.
- `conversation_logs.session_id` (uuid, nullable: Postgres refuses a malformed value too).
  No index until something reads by session. Retention follows the row.
- On the `turn` span as OpenInference `session.id`, only when set. Phoenix 20.15 links a
  trace to a session from any span (the first wins, `db/insertion/span.py`) and reads a
  session's first input and last output from root spans (`dataloaders/session_io.py`), so
  the `turn` span is enough. `make traces` rewrites only the project name, so the id
  reaches `prod-laiive-*` unchanged.
- Ceiling: a duplicated tab copies sessionStorage, so both tabs share one id.

Steps:
- [x] S1. Migration 36 (`conversation_logs.session_id uuid`) and
      `supabase/tests/session_id.test.sql` (Docker). Done 2026-11-08: PASS in
      `postgres:16-alpine`.
- [x] S2. Gateway: CORS, check, strip and re-inject (`proxy.ts`), the log column
      (`logging.ts`); tests, a CORS preflight one included. Done 2026-11-08: 140 pass,
      typecheck and lint clean.
- [x] S3. `laiive_shared.session_id_from`; the retriever passes it to `run_turn`;
      `session.id` on the turn span; tests. Done 2026-11-08: shared 262, retriever 460,
      pusher 95, search 171 pass. Checked on the local Phoenix 20.15 with the fake
      collaborators of `test_turn_trace.py` ($0): two turns of one session showed as one
      session of 2 traces, first input the first message; a turn with none, in no session.
- [x] S4. Frontend: the id beside `laiive-chat`, the header on `streamChat`; tests. Done
      2026-11-08: 361 pass, typecheck clean.
- [x] S5. Owner: `supabase db push`, then deploy gateway, retriever, frontend, in that
      order (a gateway before the migration loses every log row; a frontend before the
      gateway fails CORS). One session seen in Phoenix after `make traces`, and in
      `conversation_logs`.
      Catch: Pages builds by itself (`DEPLOY.md` §4): a merge into develop moves
      `develop.laiive.pages.dev`, a release moves `laiive.com`, before any
      `make fly-deploy-gateway`. Proposed: two PRs. First S1-S3 (migration, gateway,
      shared, retriever; harmless without the header), released and deployed; then S4
      (frontend), merged once the gateway allows the header.
      Deployed 2026-11-08, released in v0.21.0 as one release (owner chose #279 in it):
      migrations 35 and 36 checked live (PostgREST: the column answers, a made-up one is
      42703); gateway deployed, its preflight allows `x-session-id` from laiive.com and
      the preview; retriever v32 from `b169400` (#278-#280); then #281 to `main`, and
      laiive.com serves the bundle with `laiive-chat-session`. Checked by the owner the
      same day: a two-turn laiive.com chat is one session of 2 traces in Phoenix after
      `make traces`, and its rows carry that same `session_id` in `conversation_logs`.

## Evals linked to traces
Why: `make evals` sends no spans (`tests/conftest.py` sets `PHOENIX_ENABLED=false` for
every pytest run), and a case row holds no trace id, so a red case cannot be opened in
Phoenix. Nothing is uploaded to Phoenix: only the link.
- [x] T1. `make evals` traces into the local Phoenix as project `laiive-evals`. A Phoenix
      that is down changes nothing; `make check` stays untraced.
      Done 2026-11-08: `tests/eval_runs.trace()`, called by conftest only under
      `--eval-runs` (`make evals` alone passes it; the bench passes `--bench`), probes
      the endpoint for a second and then calls the services' `setup_tracing("evals")`.
      Down: one line, no tracer, so no exporter retries at the end. Test in
      `test_eval_runs.py`; retriever unit suite 465 pass. Live: one classifier call
      took `laiive-evals` in the local Phoenix from 0 traces to 1.
- [x] T2. An eval's `turn` span carries `laiive.eval.suite`, `laiive.eval.case_id` and
      `laiive.eval.run_id` (the run file's stamp); a multi-turn case is one session,
      `eval-<run>-<case>`. Each case row in `eval_runs.cases` keeps its `trace_ids` (every
      suite, through one span processor); a red case prints them.
      Done 2026-11-09: `tests/eval_runs.CaseSpans` stamps every root span started in a
      test body (not a fixture's), the language detector's included, so a red language
      check opens too; only `turn` spans join the session. The file's stamp is now the
      run's start. Red cases print `/redirects/traces/<id>` links. No migration:
      `cases` is jsonb. Gotcha: Phoenix's `add_span_processor` shuts its own exporter down
      unless `replace_default_processor=False`; the first live try exported nothing.
      Tests in `test_eval_runs.py`, retriever unit suite 467 pass. Live: one classifier
      case and one two-turn case with `--eval-runs`: 4 trace ids in the file, all 4 in
      `laiive-evals` with the stamps, the two turns one session.
- [x] T3. `execute` carries the uids it returned. The composer half is a micro change
      (owner, 2026-11-08): the stream asks for usage (`include_usage`), so its tokens and
      cost stop reading 0 in Phoenix and `daily_costs`, production included. Done: #280,
      deployed with retriever v32 (2026-11-08 17:43 UTC), released in v0.21.0. Seen by the
      owner the same day: a production composer span after `make traces` has its tokens;
      spans before that deploy still read 0. The `execute` uids are left.
      Done 2026-11-10: `laiive.uids` on each `execute` span, beside `row_count` (up to
      50 uids, `fetch_results_limit`); `test_turn_trace.py` pins it. Live: two turns
      cases with `--eval-runs`, every `execute` span's uid count equal to its
      `row_count`. Production carries it from the next retriever deploy.

## Baselines (live graph, 2026-08-18)
- 35 venues stamped `venue`, none beyond the 25 km city guard.
- Genre reachability 55 of 57 events. 48 fake "free" prices cleared (lossy), 30 fake
  midnight starts marked date-only. No duplicate events; duplication is in venues.
