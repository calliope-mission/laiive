---
status: done
step: evals
next: none
---
# Model bench: the eval suites over many models, per role

Owner, 2026-11-07: for each LLM role, run the existing suites against many models through
OpenRouter, 3 repeats each, store the results, and show them in the admin console.

Overlap: this covers the last item of `model-routing.md` ("`python -m evals.run --suite x
--models a,b`; pick role models from a cost/quality table") for the three retriever roles,
but does not replace it. That item stays open: model-routing builds the production call
layer (`laiive_shared/llm.py`); this is a test-only harness that changes no production
call. It also gives `evals-and-monitoring.md` E3 its comparison view, and E4's per-case
cost and time for bench runs (not for `make evals`).

## What exists (read 2026-11-07)
- Python 3.13 everywhere, so `tomllib` (stdlib) reads the config.
- Every chat call goes through `agent.utils.llm_utils.get_openai_client()`, which builds
  `OpenAI(...)` at call time. Test files call it by name, so patching
  `agent.utils.llm_utils.OpenAI` reaches every caller.
- Calls per role: classifier and clarifier use `response_format=json_object`; the query
  builder does not; the composer streams (`stream=True`) and swallows any error into a
  "hit a snag" reply, so the wrapper must record the error itself.
- Suites: classifier 108 cases + clarifier 8, query generation 5 (two tests per case, the
  second needs the frozen graph), composer 17 (plus one language-check call per case, at
  `CLASSIFIER_MODEL`), turns 32 (only on the local branch `test/turn-cases`, not on develop).
- Admin copy is English only in `frontend/src/admin/strings.ts`, on purpose, not in
  `translations.ts`. The bench strings follow that.
- The AI tab draws with `Tile`, `Columns` (vertical bars), `Rows` (horizontal bars),
  `Line`, `Section` from `admin/ui.tsx`; no scatter exists. Data: one SQL function per tab,
  one gateway route behind `requireRole("admin")`, helpers in `admin/metrics.ts`.
- OpenRouter, checked 2026-11-07 (docs + the public `/api/v1/models`):
  - All 13 proposed slugs exist; none has an `expiration_date`; all list `response_format`.
  - Usage and `usage.cost` now come back on every reply. `usage: {include: true}` and
    `stream_options.include_usage` are deprecated no-ops: not sent. Fields:
    `usage.prompt_tokens`, `completion_tokens`, `completion_tokens_details.reasoning_tokens`,
    `prompt_tokens_details.cached_tokens`, `cost`.
  - `provider: {data_collection: "deny"}`; `reasoning: {effort: "none" | "low" | ...}`.
    A model with `reasoning.mandatory` rejects `"none"` (Gemini 3.8 Flash, Sonnet 5.5,
    GPT-6.1 Sol: all set to low, as proposed).
  - The serving provider sits under `openrouter_metadata` in the reply; exact path read
    off the smoke run's raw reply.
  - Five models drop `temperature` (Haiku 5.5, Sonnet 5.5, GPT-6.1 Terra, GPT-6.1 Sol,
    GPT-6 Luna): they run at their own default, not at the classifier's 0 or the composer's
    0.7. `require_parameters` is not sent, or those five would fail every call.

## Design
1. Config `services/retriever/evals/bench/models.toml`. `[defaults]` repeats = 3,
   data_collection = "deny". One `[[model]]` per entry: id, label, roles, reasoning (one
   word for every role, or a table per role), baseline, note. The 13 models as proposed.
   Plan size: classifier 6 models, query_builder 10, composer 11 = 27 pairs, 81 pytest runs.
2. Runner `agent/scripts/model_bench.py`, subcommands `run` (default) and `post`.
   - Flags: `--roles`, `--models`, `--repeats`, `--max-usd` (default 2.00), `--dry-run`,
     `--list`, `--resume`, `--with-turns`.
   - Per (role, model, repeat): one pytest subprocess with `sys.executable -m pytest`
     (the same venv Python as `uv run --no-sync python`, without a second uv) from
     services/retriever, `--bench`, the role's env var set to the slug, the other two
     `*_MODEL` vars removed from the child env so they fall back to `.env`/config.
     Suites: classifier -> classifier + clarifier files; query_builder ->
     `test_eval_cases.py -k generated_cypher`; composer -> `test_composer_cases.py`, plus
     `test_turn_cases.py` with `--with-turns`.
   - Preflight, free, before any spend: `GET /api/v1/models`; fail on a missing slug, a
     past `expiration_date`, `"none"` on a mandatory-reasoning model, a missing
     `OPENROUTER_API_KEY` (never printed), or the frozen graph down on 7689 when
     query_builder or turns are planned. Warn on no `response_format` for the classifier
     role and on an effort the model does not list. Print prices and the run count.
   - Budget: each run gets the budget left; the plugin stops the session (`pytest.exit`)
     once real cost passes it, the runner stops scheduling. A stopped run is written with
     `partial: true`. Running cost printed after each run.
   - `--resume`: reuse the newest `evals/bench/<stamp>/`, skip complete result files.
   - `make bench`: test-graph-up, run, post, test-graph-down, args as make variables
     (`make bench ROLES=composer MODELS=... REPEATS=1 MAX_USD=0.25`). Command-line make
     variables beat the `-include .env`, and the runner sets the model env itself.
3. Plugin `tests/bench_plugin.py`, registered by a `--bench` option in `tests/conftest.py`.
   - Patches `agent.utils.llm_utils.OpenAI` with a proxy client. A chat call whose model
     has a `/` (an OpenRouter slug, so the bench model) goes to OpenRouter with
     `OPENROUTER_API_KEY`; every other call (embeddings, moderation, and chat calls at the
     default models, like the composer suite's language check) stays on the real OpenAI
     client, as today. Reason: OpenRouter needs the `openai/` prefix, and the roles not under
     test must stay exactly as production runs them. Those harness calls are logged with
     tokens, no cost, and are outside the budget (about $0.001 per composer run).
   - Bench calls get `provider.data_collection`, and the model's `reasoning` effort for this
     role (nothing for "default"), merged into any `extra_body`.
   - Recorded per call: test id (contextvar set in a `runtest_call` hook), model, wall ms,
     time to first content token (streams), tokens in/out/reasoning/cached, `usage.cost`,
     provider, error, timeout, empty reply, invalid JSON (when `json_object` was asked).
     Streams pass each chunk through as it arrives; usage is read off the chunk that has it.
     Lines go to `BENCH_CALLS_FILE` (JSONL).
   - At session end: one result JSON per run in `evals/bench/<stamp>/`: role, model, label,
     reasoning, repeat, baseline, git sha, prompt versions, price in/out, counts (from the
     existing `Collector`), per case {id, outcome, ms, usd}, latency and TTFT p50/p95,
     token sums, cost, error/timeout/invalid counts, providers, partial. `evals/bench/` gets
     its own `.gitignore` (`*/`), so models.toml stays tracked and the root `.gitignore`,
     which has the owner's uncommitted edit, is not touched.
4. Storage: `supabase/migrations/20261107000035_model_bench_runs.sql`, table
   `model_bench_runs` (one row per run, the aggregates as columns, `cases jsonb`, unique on
   bench + role + model + repeat), RLS on, service role only, like `eval_runs`; function
   `admin_model_bench(p_days)` like `admin_ai`. SQL test in `supabase/tests/`, run in Docker.
   Not applied: the owner runs `supabase db push`.
   `model_bench.py post [--dry-run] [--dir]` posts the newest bench dir with
   `on_conflict` + ignore-duplicates, so a re-post is harmless and a refused post leaves the
   files for a retry. Reuses `agent.scripts.eval_runs.post` with a table argument.
5. Gateway `GET /api/admin/console/models` -> `admin_model_bench`, test in
   `test/admin.test.ts`.
6. Frontend: a seventh tab "Models" (`/admin/models`), `admin/ModelsTab.tsx`, the arithmetic
   in `admin/bench.ts` with `bench.test.ts`, `useModels` in `api/console.ts`, copy in
   `strings.ts`.
   - Role switch (3 buttons, like `WindowSwitch`); filters: the days window (`WindowSwitch`),
     git sha and prompt version (native `<select>`). Partial runs left out, counted on a line.
   - Table per model: price in/out, pass rate mean and min-max over repeats, flaky cases,
     latency p50/p95, TTFT p50/p95 (composer), tokens in/out/reasoning, cost per run, per 100
     cases, per passed case, error rate, deltas against the role's baseline.
   - Quality vs cost scatter: hand-rolled SVG, cost on a log axis (prices span 100x), the
     Pareto front as a line. Latency bars: the existing `Rows`.
   - Cases that differ from the baseline, each repeat's outcome as a mark.
   - Hint: "cheapest model within 2 points of baseline", labelled as a suggestion, with the
     case count beside it.
   - Pass rate counts a known gap as a miss, like the AI tab (decision 2026-10-29).

## Steps
- [x] 1. Branch `feat/model-bench`, this plan, models.toml, runner config + `--list` +
      `--dry-run` + preflight, with tests (fake models list).
      Done 2026-11-07: `--dry-run` prints 81 runs (27 pairs x 3); the warnings are the
      five temperature-less models and Ling's unlisted efforts.
- [x] 2. Plugin: proxy, wrapper, call log, result file; `--bench` in conftest;
      `OPENROUTER_API_KEY` optional in `config.py` and `.example.env`. Tests with fake
      clients: stream passthrough (chunks arrive one by one), TTFT, cost and token
      extraction, error and invalid-JSON records, budget stop, aggregator.
      Done 2026-11-07; also checked free with `--bench` on the corpus-shape tests.
- [x] 3. Runner loop: subprocess per run, budget, resume, `make bench`. Tests.
- [x] 4. Migration + SQL test, `post` subcommand, gateway route + test.
      Done 2026-11-07: `supabase/tests/model_bench.test.sql` passes in Docker.
- [x] 5. Models tab, `bench.ts` + tests, a Console test for the tab.
- [x] 6. `make check` green. Hand the owner `supabase db push`.
      Done 2026-11-07: `make check` exit 0 on `13ecd75` (retriever 447, gateway 137,
      frontend 357, graph tier 78). Migration 35 not applied.
- [x] 7. After "approved": one smoke run (`--roles composer --models
      inclusionai/ling-3.0-flash --repeats 1 --max-usd 0.25`: streams, so TTFT is tested;
      about $0.002), then `post --dry-run`, the tab fed from that file locally. Stop.
      Done 2026-11-07 (owner "go", $0.25 cap): 14 of 17 pass, 17 calls, 0 errors, $0.00018,
      p50 1247 ms, first token p50 1191 ms, every call served by Novita and costed. The 3
      misses are real: the reply leaked card names. The provider is the reply's top-level
      `provider` field. `post --dry-run` lists the one row.
- [x] 8. The full bench (owner, 2026-11-07: `--max-usd 8`, not 6), run by Claude without
      the post; owner: db push, the post, deploy gateway + frontend.
      2026-11-07: 81 runs in about 2 h 40 min, $1.53. 74 clean; 7 redone with
      `--resume` after three fixes (below): Mistral's 3 composer runs, Ling's classifier
      r2 and r3 (429s upstream), and two DeepSeek composer runs killed by a stalled stream.
      Redo: $0.15. Total spent with the smoke run: $1.68. 81 results in
      `evals/bench/20261107T132039Z/`, waiting for the post.
      Seen in the numbers (one bench, not a decision): the production query builder
      GPT-4o passes 3 of 5 on every repeat, missing qg_003 and qg_004 because it writes
      `(v:Venue)-[:HOSTED_AT]->(e:Event)`, the relation backwards; DeepSeek V4 Flash and
      GPT-6 Luna pass 5 of 5 at about 1/17 of the cost.
- [x] 9. Production models (owner, 2026-11-07, "performance", Anthropic credits): classifier
      and clarifier Claude Haiku 5.5 through the `anthropic` package (`llm_utils.AnthropicChat`,
      the one call shape the roles use), query builder GPT-6 Luna at reasoning low, composer
      GPT-6.1 Terra at reasoning none, both on OpenAI direct. Branch `feat/role-models`.
      Checked live, direct, 2026-11-07: classifier 114/116 (the misses are Haiku's bench
      misses), composer 17/17, query generation 10/10, turns 21-22 of 23 (`jazz-after-an-hour`
      fails on the old models too; `venue-split-in-two-words` failed once in 4).
      Owner: `flyctl secrets set -a laiive-retriever ANTHROPIC_API_KEY=...`, delete
      CLASSIFIER_MODEL, QUERY_BUILDER_MODEL, COMPOSER_MODEL from the root `.env`, deploy.
      Live on laiive-retriever v30 (2026-11-08).
- [x] 10. The pusher on GPT-6 Luna (owner, 2026-11-08) and `make models-rollback
      TO=luna|haiku` (owner's pick of the two). Branch `feat/pusher-luna`. Luna needs
      `reasoning_effort` "none" to take the pusher's temperatures (`PUSHER_REASONING`), and
      `max_completion_tokens` in `detect_language` (`max_tokens` is a 400); `sampling` moved
      to `laiive_shared.llm` for both services. `CLASSIFIER_REASONING` (empty; Claude ignores
      it) lets the classifier and clarifier run on Luna in a rollback.
      Checked live 2026-11-08, 11 promoter texts in en/es/it/ca with truth written beside
      them (dates incl. a wrong weekday, after midnight, tomorrow, a 3-event season, a price
      range, a festival), x2: Luna "none" matched every field gpt-4o got and copied the date
      wording exactly where gpt-4o added the time; both left the city empty in "Jazz Club
      Bergamo" (the text never names it apart). 1.7 s per extraction against 1.1 s. A poster
      image read right. Script: scratchpad, not kept.
      The rollback, all on Luna ("none"): classifier, clarifier and composer suites 151 of
      156. The classifier misses are `what-can-you-do` and `new-topic-drops-the-old-city`
      (Haiku's two too), a 14.99 price cap, 2 of 3 sub-queries, and "concert" as a genre.
      A fallback, not a pick.

## Estimates (my arithmetic from prompt sizes and listed prices, not measured)
- Classifier run: ~116 calls x ~2.7k tokens in, $0.03-0.10. Query builder run: 5 calls,
  under $0.10 even on Sonnet with reasoning. Composer run: 17 calls, $0.01-0.15.
- Full bench, no turns: about $4-6, so pass `--max-usd 6`; the default 2.00 stops it.
  About 2 hours, one call at a time.

## Ceilings
- Query generation has 5 cases: one miss is 6-7 points over 3 repeats, so its "2 points"
  hint means "same score". The tab shows the case count beside it.
- Latency and TTFT go through OpenRouter for every row, baseline included, so rows compare
  with each other, not with production (OpenAI direct).
- The classifier role is scored on the classifier and clarifier suites only; nothing
  scores `detect_language`, which shares that model in production.
- `data_collection: deny` may leave a model with no provider; its calls then fail and show
  as errors. Only a real call shows that.

## Decisions
- 2026-11-07 (owner): `feat/model-bench` is stacked on `test/turn-cases`, so
  `--with-turns` works now; the PR goes after that branch's.
- 2026-11-07 (owner): `.example.env` gets one line, committed alone; the owner's own edit
  there stays unstaged.
- 2026-11-07 (owner): a seventh tab, "Models", not a section of the AI tab.
- 2026-11-07: `usage.include` and `stream_options.include_usage` are not sent: OpenRouter's
  docs mark both as no-ops, usage and cost come on every reply.
- 2026-11-07: only a chat call naming a slug goes to OpenRouter; the roles not under test
  stay on OpenAI direct, as production runs them, and are logged as harness calls with
  tokens but no cost, outside the budget.
- 2026-11-07: the budget is checked between tests, so a run can overshoot by one test's
  calls. A stopped run is posted with `partial: true`; the tab counts it and leaves it out.
- 2026-11-07: the job travels in a JSON file (`BENCH_JOB`) beside `BENCH_CALLS_FILE`, not in
  a dozen env vars. Results, calls, job and pytest log sit together in
  `evals/bench/<stamp>/`, ignored by `evals/bench/.gitignore`.
- 2026-11-07: the poster reuses `agent.scripts.eval_runs.post` (a table and an
  `on_conflict` argument added), not a copy.
- 2026-11-07: the tab keeps its role and filters in local state: `useDays` rewrites the
  query string, which would drop them.
- 2026-11-07, from the full bench: a case whose model call failed is a miss, whatever its
  rule checks said. The composer's "hit a snag" fallback passed 7 of 17 checks on 17
  failed calls. Result files keep `error` per case.
- 2026-11-07: the OpenRouter client has its own 120 s timeout, under pytest's 180 s: a
  stalled stream killed two runs whole (no result file) before it.
- 2026-11-07: Mistral Large 4 composer runs at reasoning "low": OpenRouter lists "none",
  Mistral refuses it with a 400. The preflight cannot see that; only a call does.
- 2026-11-07 (owner): Haiku 5.5 / GPT-6 Luna / GPT-6.1 Terra in production, Haiku through
  the `anthropic` package on the owner's Anthropic credits, the OpenAI two on the OpenAI key.
  No OpenRouter in production: its key stays local, for the bench.
- 2026-11-07: Luna refuses `temperature` (400 on OpenAI direct; OpenRouter dropped it
  silently in the bench). `llm_utils.sampling` sends `reasoning_effort`, and the
  temperature only at effort "none" or with no effort. `*_REASONING` empty is the rollback
  to gpt-4o. The bench empties the role-under-test's `*_REASONING`: its slug's effort
  travels in the plugin's extra_body.
- 2026-11-07: `classifier.venue_name_is_not_a_filter`: Haiku read "paprica jazz club" as
  the venue plus genre jazz and type club, 3 of 3, which hid the club's events. A named
  venue drops its type, and a genre said only inside the name goes.
- 2026-11-07 (owner: "Phoenix should read other providers"): Claude calls are traced,
  `openinference-instrumentation-anthropic` beside the OpenAI one in laiive-shared
  (`register(auto_instrument=True)` picks up both). Phoenix had no price for any of the
  three new models, so they would cost $0: `make traces` adds the missing ones as custom
  models before the replay (`traces.PRICES`), checked live, each span costed at list price.
- 2026-11-07: the composer and turn suites check the reply language with a fixed
  gpt-4o-mini, not the classifier's model: the harness, not a model under test.
- 2026-11-07: `baseline` in models.toml is `true` or a list of roles; the three new
  production models are the baselines, the gpt-4o pair notes "until 2026-11-07".
- 2026-11-08: the pusher runs GPT-6 Luna at reasoning "none" for its conversation,
  extraction, vision and language calls; "low" read no better and was slower (2.4 s).
- 2026-11-08: language detection never reasons above "none": at "low" Luna spent the
  5-token budget reasoning, answered empty, and every reply would have gone English.
- 2026-11-08: the rollback is `make models-rollback TO=luna|haiku` (secrets only, the
  machines restart, no image build) and `make models-restore` (unset, back to config.py).
  The composer and the pusher cannot go on Haiku: `AnthropicChat` does not stream and the
  pusher has no Claude client, so both are Luna in either rollback.
- 2026-11-11 (owner): the composer moves from Terra to Luna at reasoning "none" (the
  `config.py` default). E3 of `evals-and-monitoring.md` found the two level on every suite
  and Luna 38% cheaper a run.
- 2026-11-11 (owner): plan closed. `feat/pusher-luna` merged as #277 on 2026-11-08, and the
  pusher was deployed the same day (Fly release v22). The pusher has no `OPENAI_MODEL` Fly
  secret, so production runs the Luna default. Owner, local runs only: if the root `.env`
  still sets `OPENAI_MODEL`, drop it (not checked here; `.env` is not readable).
