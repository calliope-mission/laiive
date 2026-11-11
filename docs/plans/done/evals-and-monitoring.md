---
status: done
step: evals
next: none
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
- [x] E4. Per-case time, tokens and cost in `eval_runs.cases` (today only time, per suite),
      so a cheaper model shows what it saves. From the eval spans' token counts (T1) at the
      prices `make traces` gives Phoenix (`agent/scripts/traces.PRICES`); the language
      detector is harness cost, listed apart. Before E3, so the baseline carries them.
      Done 2026-11-10 (owner chose the spans over the bench's client wrapper: no
      production change, and `AnthropicChat` drops Claude's usage): `CaseSpans.on_end`
      adds each model call in a case's traces to the case. Each case row gains `ms` (the
      test body), and when traced `calls`, `tokens` {prompt, completion, reasoning,
      cached}, `usd`, `uncosted_calls` for a model with no price, and `harness` {calls,
      usd} for the detector (`tests/eval_runs.DETECTOR`, now named once). `PRICES` gains
      the detector and `text-embedding-3-small` at OpenAI's list price; Phoenix had the
      first, and `make traces` adds the second. The suite and run sums are printed in
      the summary, not stored (owner): `eval_runs` has no column for them, so X1's
      `admin_experiments` must add them up from `cases` in SQL, or migration 37 adds the
      columns. Untraced, a case has `ms` only and the summary says so. Fixture calls are
      in no case (the query-generation fixture's 5, about $0.001). Cached tokens are
      priced as plain input. Tests in `test_eval_runs.py`; retriever unit suite 469 pass.
      Live (Tuesday 13:34, clarifier suite only): 8 of 8, 8 Haiku calls, 4,939 tokens in
      and 363 out, $0.0007 in all, $0.00007-$0.00009 a case, each equal to Phoenix's
      own cost for that case's trace; 8.8 s of test bodies.
- [x] E3. Baseline on the 2026-11-08 models (classifier and clarifier Haiku 5.5, query
      builder Luna, composer Terra), 3 runs; then `COMPOSER_MODEL=gpt-6-luna`, 3 runs;
      interleaved on one day, because the turns suite reads the real clock. About $0.12 a
      run (bench files, 2026-11-07); ceiling $1.50, stop if one run passes $0.25.
      Done Wednesday 2026-11-11, 09:03-09:46 Madrid, in the `laiive-x1` worktree at
      `a74097e` (v0.22.0), clean. A scratch driver ran `make evals LABEL=baseline` and
      `LABEL=composer-luna` in turn, with the two cost stops and no start after 17:05.
      - **The runs** (numbered in the order they ran):
        - baseline 1, 3, 5: `20261111T080359Z`, `081800Z`, `083137Z`, setup
          `4c7914234210`, the same as X5's smoke run;
        - composer-luna 2, 4, 6: `081120Z`, `082452Z`, `083907Z`, setup `bdff3cc8bc2a`.
        All six have 9 suites, none dirty or partial. $0.5846 in all.
      - **Per arm.** The pass rate is counted as the console counts it: a known gap counts
        against, out of 245 judged cases a run.
        - baseline: 236, 236, 237 passed (96.5% mean), $0.120 a run, 337 s of test
          bodies, 217 calls;
        - composer-luna: 236, 239, 236 (96.7%), $0.074 a run, 320 s, 218 calls.
        The arms differ by less than one case; one arm's runs differ by one to three. On
        what the suites check (the right events, the language, the rules, answer
        quality's 17 of 17 in every run), Luna composes as well as Terra for 38% less a
        run. The $0.046 saved is all composer: turns $0.055 to $0.021, answer quality
        $0.013 to $0.001. How well a reply reads is not checked.
      - **Reds:**
        - `near-me-with-a-location`: runs 2, 3 and 6, so both arms. In each red trace
          Haiku names `when: "now"` for "any live music near me?"; in a green one it
          names no `when`. So it is not the clock X5 guessed (these ran at 09:10, 09:17,
          09:38). Per the 2026-11-09 decision, classifier v16 gets one example of an
          ask with no time.
        - classifier `my-usual-places-are-those-places-it`: runs 1 and 2,
          `sub_queries: 4 != 3`. Called variance on 2026-11-08 (3 of 3 green alone);
          red in two runs is now the known-gap rule's line.
        - `follow-up-genre-keeps-the-city`: run 5, `bgm-rock-1` missing. Variance.
        - `everything-in-bergamo`, X5's other red, is green in all six: the detector's
          one-off.
      - **Known gaps that pass,** counting X5's smoke run (7 runs):
        - 7 of 7: classifier `near-me-has-no-radius-of-its-own` and
          `venue-with-an-elided-article-it`; turns `electronic-asked-in-italian` and
          `follow-up-city-keeps-the-genre` (also 6 of 6 on 2026-11-08).
        - `a-garbled-word` 6 of 7 (6 of 6 on 2026-11-08); `named-event` 3 of 7.
        - classifier `new-topic-drops-the-old-city` 3 of 6, in the three luna runs only.
          The classifier never sees the composer, so that is chance: three passes in six
          line up with one arm 1 time in 10.
      - **Decisions (owner, 2026-11-11):**
        - The composer moves to Luna, at reasoning "none" and 0.7 as in E3. It is the
          `config.py` default. Live Wednesday 2026-11-11 in v0.23.0: retriever v37 (rollback
          v36), `livez` passing. Only the retriever's image changed, so only it was
          deployed.
        - The four 7-of-7 cases leave the known gaps. The other three marks stay.
        - `my-usual-places-are-those-places-it` becomes a known gap, label kept: in both
          red traces Haiku put a leg with no city in front of the three towns.
- [x] E5. Classifier prompt v16, per the 2026-11-09 decision: the `when` rule gets one
      example of an ask with no time ("any concerts around here?", "¿hay jazz en
      Girona?"), not even "now". The examples are not the eval's own ask.
      Done Wednesday 2026-11-11, on `develop` after v0.23.0.
      - **The target:** E3's red classifier input (run 3, "any live music near me?",
        09:24, location shared) replayed as recorded, 20 times on each prompt,
        alternating. v15 named `now` 9 of 20. v16 named no `when` 20 of 20.
      - **The whole classifier set,** live once on v16: 107 of 108 pass, plus the three
        known gaps as xfails. The one red is `thanks-after-a-find-is-smalltalk`
        ("perfetto!!" after a find). It was red again 1 of 3 alone.
      - **Not v16's doing:** the case called 15 times on each prompt, as the test calls
        it: v15 wrong 5 of 15, v16 1 of 15. Each prompt got prose instead of JSON 11
        times in its 15 classifications, retries included ("Non riesco a sapere con ... restituisco i risultati"). The
        retry then gives JSON, or the fallback makes it a search. So a thanks
        sometimes runs a search in production too. That is the owner's call; not fixed
        here.
      - Not run: the turns suite. The next `make evals` reads `near-me-with-a-location`
        end to end.
- [x] E6. Claude always answers JSON (owner, 2026-11-11: a code fix for "perfetto!!").
      `AnthropicChat` turns `response_format` into a forced call of one tool,
      `answer`, whose single field `json` is the object the prompt asks for. A tool
      call is always a JSON object, so the prose path is gone for the classifier and
      the clarifier, the two roles on Haiku. The OpenAI path (the Luna rollback) is
      unchanged.
      - **Why not the other ways:** an answer prefill is a 400 on Haiku 5.5.
        Structured outputs refuse an open object ("additionalProperties must be
        explicitly set to false") and call the full `Classification` schema "too
        complex". A tool with no field at all made Haiku wrap the answer in a made-up
        key (`{"$PARAMETER_NAME": {...}}`), which broke 2 of the 8 clarifier cases.
      - **Measured:**
        - "perfetto!!" classified 15 times on each prompt: smalltalk 30 of 30, no invalid
          reply (before: wrong 6 of 30, and 22 prose replies, retries included).
        - "any live music near me?" on E3's clock: no `when` 10 of 10.
        - The whole classifier and clarifier sets (119 cases), live twice: 116 passed
          and nothing red, both times. The known gaps `what-can-you-do` (red in every run since the bench) and
          `my-usual-places-are-those-places-it` passed both times;
          `new-topic-drops-the-old-city` still fails. Their marks stay until a
          `make evals` run confirms.
      - **Cost:** about 500 more input tokens a call for the tool, on Haiku's $0.10
        per million: under $0.0001 a turn, about $0.006 a full eval run.

Known gaps found by the first runs (each one a user reported; not fixed here, each fix
is its own plan once the owner orders them):
- "dieci 10" read as ten o'clock, so the bar Dieci10 is lost.
- An event asked by its own name (the Candlelight Morricone night) is not found.
- "Not Bergamo itself" is not kept when widening to the towns around.
- Leaving a genre out ("not rock") finds nothing.
- The genre stays in the user's words: "dj" matches nothing.
- "Clubbing" brings a rock gig at a venue typed club.
- A one-word typo is answered in German.
- Closed 2026-11-08: "the next two weeks" was named as the calendar weeks, so on a
  Friday to Sunday it was 8 to 10 days and `jazz-after-an-hour` missed the show 10 days
  out. Classifier prompt v15 names `next_2_weeks` (`done/next-n-days.md`); the case is
  green 3 of 3 on a Sunday and left the known gaps.
- Closed 2026-11-11, green in all 7 runs of X5 and E3, so the cases left the known gaps:
  - a follow-up city change narrowing to "right now" (`follow-up-city-keeps-the-genre`,
    also 6 of 6 on 2026-11-08);
  - "elettronica" matching nothing (`electronic-asked-in-italian`), likely closed by the
    genre tree (#270).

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
  is roadmap step 11 (`self-improvement`), in `self-improvement-loop.md` (it was
  `prompt-optimization.md` until 2026-11-11).
- 2026-11-11 (owner): plan closed after E6. v16 and the JSON tool ship with the release
  that follows the close. The `python -m evals.run --models a,b` CLI stays deferred to
  `model-routing.md`. The known gaps listed above wait for the owner to order their fixes.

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


## Experiments (owner, 2026-11-10)
Why: a run row says prompt version, model name and git sha, and no more. It does not say
the reasoning effort, the dataset version, whether the tree was dirty or what the run was
for; the `turns` row folds three models into one string. E3's three baseline runs are what
every later change is read against, so they must still be comparable months on, and
nothing today draws pass rate over time with the version changes marked.

Decisions (owner, 2026-11-10):
- One `experiment_runs` row per `make evals` (and, later, per `make bench`), the parent of
  its suite rows. Its id is the run stamp (`20261109T065908Z`), the key the spans
  (`laiive.eval.run_id`) and the run file already carry. No uuid.
- The manifest is built by code, never by hand: git sha and a dirty flag; per role the
  prompt version and a sha256 of the prompt text; per role model, reasoning and
  temperature, plus the embeddings model; per dataset its `version` and a sha256 of
  `test_cases` alone (notes may change without the labels changing), plus `graph.json`
  and `embeddings.json`; an allowlist of the settings that move retrieval
  (`fetch_results_limit`, `location_min_events`, `vector_k`, `vector_score_threshold`,
  the ring steps). Never the whole `settings`: it holds keys. `setup_hash` is the sha256
  of that manifest: same hash, same arm.
- Version and hash both: the version says a reviewed change happened, the hash catches an
  edit nobody bumped. No hand versions for code (router, resolver, builders,
  `enforce()`): the git sha is their version.
- A dirty tree runs and is marked. A baseline run (E3) must be clean, and its three runs
  must share one `setup_hash`.
- `LABEL=<slug>` on `make evals`, optional. The hypothesis and the reading go in this
  file, beside the stamp. A missing label never blocks a measurement.
- The Models tab becomes the Experiments tab. Its first view is a timeline per suite:
  pass rate per experiment, a marker where the manifest changed from the previous one
  (M model, P prompt, C code), a background band per dataset version, repeats (same
  label, same hash) drawn as a cluster with their mean. Latency and cost join the
  timeline once E4 has filled them. The bench keeps its section inside the tab.
- Old runs are kept: the nine run files in `evals/runs/` (2026-10-30 to 2026-11-09) and
  their `eval_runs` rows get a manifest rebuilt from their git sha (the prompt constants,
  the dataset files and the config defaults at that commit; the row's own `model`;
  reasoning unknown, null), marked `backfilled: true`. They are points, with markers where
  the rebuilt manifests differ, so the timeline starts on 2026-10-30, not at E3.
- Phoenix stays the trace viewer (2026-11-08). `experiment_runs` gets no retention: it is
  the record every later change is read against.

Steps (after E4, before E3):
- [x] X1. Migration 37: `experiment_runs` (id text primary key, started_at, kind
      eval|bench, label, setup_hash, manifest jsonb, git_sha, dirty, partial, backfilled),
      `experiment_id text` on `eval_runs` and `model_bench_runs`, `admin_experiments(p_days)`
      (the experiments in the window with their suite rows without `cases`, and the bench
      runs) and `admin_experiment(p_id)` (one, with `cases`). SQL test in Docker. Owner:
      `supabase db push`.
      Done 2026-11-10 as migration 38 (`20261110000038_experiment_runs.sql`): 37 was
      already taken by the discovery pipeline on its own branch. `experiment_id` is a
      foreign key, null on the rows from before, so X2's poster must send the parent
      first. `dirty` is nullable (a backfilled run cannot rebuild it); `setup_hash` and
      `manifest` are not. `admin_experiments` adds up each suite's `ms`, `calls`,
      `uncosted_calls` and `usd` from its cases (E4's sums; null when no case carries
      them, so a pre-E4 row has none and an untraced one `ms` only); the harness is left
      out. Its bench list is `admin_model_bench`'s, so X4 can drop `/models` and that
      function. `admin_experiment` also returns the bench rows of a bench experiment,
      null for an unknown id. Test: `supabase/tests/experiment_runs.test.sql`, green in
      Docker. If 38 reaches Supabase before 37, pushing 37 needs
      `supabase db push --include-all`.
- [x] X2. `tests/manifest.py`: the manifest and its hash, with tests (a prompt edit with no
      bump changes the hash; a notes edit in a dataset does not). conftest builds it in
      `pytest_configure`, writes `evals/runs/<stamp>.experiment.json` beside the run file
      in `pytest_sessionfinish`, and every suite row carries `experiment_id`.
      `agent.scripts.eval_runs` posts the parent first; a refused post leaves both files.
      `make evals LABEL=...`.
      Done 2026-11-10. `manifest.build` takes plain values (X3 feeds it `git show`), and
      `current()` reads this tree. Choices made:
      - The four roles: classifier, clarifier, query_builder, composer. The classifier's
        prompt hash covers the shared `DETECTION_RULE` pasted into it.
      - Reasoning and temperature are what `sampling()` sends, so a reasoning model's
        temperature is null.
      - Datasets: every `evals/datasets/*/*.json`. A case file is hashed on `test_cases`
        plus the composer's `cards`; `graph.json` and `embeddings.json` on everything but
        `notes`. Parsed JSON, keys sorted, so a CRLF checkout hashes like `git show`.
      - `dirty`: uncommitted edits to tracked files under `services/retriever` and
        `services/shared` only, since untracked files and the rest of the repo cannot
        move a suite.
      - The git sha is in the manifest, so it is in `setup_hash`: a new commit is a new
        arm, as decided.
      - `partial`: stopped early, or fewer than the nine suites ran.
      Five of the eight case files have no `version` (classifier, clarifier,
      answer_quality, the two retrieval case files), nor do the two fixture files: they
      say null, and the hash still catches their edits. `--eval-label` on pytest, `LABEL=` on `make evals`. Tests in
      `test_manifest.py` and `test_eval_runs.py`; retriever unit suite 476 pass. Checked
      by hand on the Cypher-guard cases with `--eval-runs` and the poster's `--dry-run`:
      both files written, the row's `experiment_id` set, the summary line printed.
- [x] X3. Backfill, once (`agent/scripts/backfill_experiments.py`): a manifest per old run
      from `git show <sha>:<path>`, posted with `backfilled: true`; the `eval_runs` rows
      get their `experiment_id` (the file whose stamp matches their `ran_at`, or a stamp
      made from `ran_at` when no file is left). Dry run first; the owner approves the post.
      Done 2026-11-10 (PR #294; the owner ran `--post` that evening): 9 experiments posted,
      72 rows linked and 2026-10-30's 8 posted. A second dry run finds 0 of 80 rows left,
      and `admin_experiments(30)` gives back all 9, each with its suites (207 to 236
      passed across them).
      - How it works: the prompt constants are read off `git show` with `ast` (never
        run), with the config defaults, the datasets at that sha and each suite row's
        own model. `manifest.PROMPTS` is now the one table this and the live manifest
        share, and a test checks that both readers give the same manifest at the same
        commit.
      - `partial` is judged against the suites `make evals` had at that sha, so
        2026-10-30's eight suites, from before the turns suite, count as whole.
      - The 2026-10-30 file's rows never reached `eval_runs`. The backfill posts them
        with their experiment, so the timeline starts there as decided; the dry run
        names it.
      - Re-running is safe: linked rows are left alone, and a posted file is no longer
        unposted.
      Dry run, read-only, Tuesday 18:05: 72 rows in 8 runs plus that file, 9
      experiments:
      - 2026-10-30, first;
      - 2026-11-07: C, M composer, D graph, embeddings, retrieval cases, turns (new),
        then four repeats, same setup;
      - 2026-11-08 20:05: C, M all four roles (the 2026-11-08 models);
      - 2026-11-08 22:24: C, P classifier v14>v15, D classifier;
      - 2026-11-09: C.
      No prompt changed without a bump.
- [x] X4. Gateway: `/api/admin/console/experiments` and `/experiments/:id`, tests;
      `/models` and `admin_model_bench` go in the same PR (nothing else reads them).
      Frontend: `ExperimentsTab.tsx` (the timeline, the list, a compare of two
      experiments: setup diff and the cases that flipped, the bench section), the
      arithmetic in `admin/experiments.ts` with tests (markers, bands, repeats),
      `useExperiments` and `useExperiment`, copy in `strings.ts`, the Console test.
      Done 2026-11-10. Choices made:
      - A marker names only what the suite exercises. Classifier and clarifier: their
        own role. Query generation: the query builder. Answer quality: the composer.
        Turns: all four. The vector suite's M is the embeddings model. Retrieval,
        resolver and safety get C alone. So a composer swap leaves the classifier's
        timeline with just its C.
      - A column is a setup (label + `setup_hash`); its repeats stack, the bar is their
        mean. A column sits at its first run, so E3's interleaved day reads as two
        columns.
      - A band is a run of columns on one dataset hash (the suite's case file), named
        by its version; most say "dataset", since five case files carry no version.
      - The compare flattens both manifests to dotted lines and lists those that
        differ, then reuses `metrics.flips` per suite. The two picks are ordered by
        time.
      - Cost and time show for the latest column once a run has them (none yet: every
        stored run is from before E4).
      - The gateway refuses an id that is not a stamp (400) and an unknown one is a 404.
      - `/admin/models` redirects to `/admin/experiments`.
      - The bench section is the old tab's report, fed by `admin_experiments.bench`
        (`BenchSection.tsx`).
      - Migration 39 drops `admin_model_bench`. Deploy the gateway and frontend first,
        then `supabase db push`.
      Released 2026-11-10 as v0.22.0:
      - Retriever v36 and gateway v40 from `develop`, before the merge. The retriever
        went too, since the classifier's v15 "next N days" fix and T3's uids had moved
        its source.
      - Release PR #297; the Pages build of `main` succeeded and laiive.com serves the
        bundle that calls `experiments`.
      - Then migration 39, pushed by the owner. `admin_model_bench` now answers 404
        and `admin_experiments` 200.
      Tests: `experiments.test.ts` (8), the Console test (two cases: timeline and
      compare, the bench inside), gateway `admin.test.ts` (14), and
      `experiment_runs.test.sql` now applies 39. Not looked at in a browser: the SVG is
      asserted through its label in the tests, so the first look is after deploy.
- [x] X5. One `make evals LABEL=smoke` on a clean tree: the row, the manifest, the point on
      the timeline. Then E3.
      Done Tuesday 2026-11-10, 22:33 Madrid. The owner ran it in the `laiive-x1` worktree
      on `develop` at `a74097e` (v0.22.0), with the root `.env` copied in.
      - **The run:** experiment `20261110T213341Z` (smoke), setup `4c7914234210`. Not
        dirty, not partial, not backfilled; the parent was posted before its 9 suite rows.
        220 model calls, 641,231 tokens in and 17,164 out, $0.1197 plus $0.0019 of harness,
        350 s of test bodies. 169 cases carry trace ids.
      - **By suite:** turns $0.056 in 142 s, classifier $0.049 in 121 s, answer quality
        $0.013, clarifier $0.0007. Query generation shows no calls: its fixture's, as E4
        says.
      - **The manifest** names what each role was sent: Luna `low` with no temperature,
        Terra `none` at 0.7, Haiku at 0.
      - **The timeline mark:** against the 2026-11-09 run, only the commit and the turns
        dataset's hash moved (its cases changed with no version bump: the hash caught
        it). So the turns timeline shows C and a new band. No prompt hash moved, so the
        backfill rebuilt the old prompts exactly.
      - **Two reds, turns, not yet read three times:**
        - `everything-in-bergamo`: the reply "Eight live music events waiting for you in
          Bergamo." is English, and the detector (gpt-4o-mini) called it Italian. A
          harness misread.
        - `near-me-with-a-location`: one event "within 50 km" and "seven more after
          tomorrow". The run was at 22:40, so it is probably the clock (the suite reads
          the real time). E3 showed it is not: Haiku names `now` (see E3).
      - **Six known gaps passed:**
        - classifier `near-me-has-no-radius-of-its-own`, `venue-with-an-elided-article-it`;
        - turns `a-garbled-word`, `electronic-asked-in-italian`,
          `follow-up-city-keeps-the-genre`, `named-event`.
        Per the rule they leave the pinned lists only after green re-runs, which E3's runs
        give.

Ceilings:
- An old run's reasoning effort and temperature are unknown, and its dirty flag cannot be
  rebuilt: a backfilled manifest says null and is drawn as clean.
- A provider's model name is not a weights pin (`config.py` says so for the two OpenAI
  models): the manifest records the name, not a guarantee.
- Trace ids outlive the Phoenix volume they point at (`:latest`, SQLite): the Supabase
  rows are the record, the links a convenience.
- The bench posts its experiment row when it next runs (its plugin already has a `bench`
  stamp); not in these steps.

## Baselines (live graph, 2026-08-18)
- 35 venues stamped `venue`, none beyond the 25 km city guard.
- Genre reachability 55 of 57 events. 48 fake "free" prices cleared (lossy), 30 fake
  midnight starts marked date-only. No duplicate events; duplication is in venues.
