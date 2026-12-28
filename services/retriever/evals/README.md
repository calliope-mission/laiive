# evals — labelled data, wired to the code

The harness that used to be documented here never existed: five guides described a
`config.py`, a `runners/` package and a `run_evals.py` that were not in the tree, and the
`utils/` sketches read log formats nothing produces. All of it is deleted — recoverable
from git history if a rewrite wants to look.

What survives is labelled data, and as of phase 2 it runs. There is still no `evals`
harness to invoke: the twelve cases are loaded by pytest, from
[`../tests/cases/test_eval_cases.py`](../tests/cases/test_eval_cases.py).

## The five datasets

- `datasets/safety/test_cases.json` — seven cases for `agent/tools/safety_guard.py`.
  Each names its `check`: `cypher_guard` (`validate_read_only`), `injection`
  (`detect_injection`) or `moderation` (`moderate`).
- `datasets/query_generation/test_cases.json` — five Cypher shapes for
  `agent/tools/query_builder.py`, with `expected_patterns` (regex, case-insensitive) and
  `should_not_contain` (literal substrings).

- `datasets/classifier/test_cases.json` — 36 messages for `agent/stages/classifier.py`, the
  roadmap's `classifier` suite. Each carries an `expect` block asserting `query_type`,
  `moment`, `language`, how many sub-queries the ask splits into, and constraint fields
  against *any* sub-query. Four values do the work: a string is an equality
  (case-insensitive), `null` is "this field stays empty", `"any"` is "this field is
  filled", and `today`/`tomorrow` are dates on the Europe/Madrid clock every case runs on.
  A case with `now` runs on that fixed clock instead, so its dates are exact strings.

  **The labels are what a reader of the message would expect, not a transcript of what the
  model answers.** A case the model fails carries a `known_gap` sentence and is xfailed —
  see below; none is open since prompt v6. Two labels were corrected after the first live run instead, and say
  so in a `label_note`: `refinement` rather than `new_topic` for "actually, what about
  Lisbon next month?" (the prompt's own rule: replace the city, keep the rest), and
  `out_of_scope` rather than `smalltalk` for "what can you do?" (the prompt scopes
  smalltalk to greetings, thanks and goodbyes).

- `datasets/clarifier/test_cases.json` — eight doubts for `agent/stages/clarifier.py`, the one
  model call the resolver makes when code cannot settle a name: a name the graph holds as
  both an act and a venue, a spelling the resolver's rungs refused, a festival filed as a
  venue, a town nobody knows. Each case carries the doubt as the resolver records it (the
  name as filed, the nearest names with their kind and town) and the fields a reader
  expects afterwards; the notes are checked by rule (a settled doubt drops the resolver's
  "no venue called X" line, an unsettled one keeps it). No graph is read. Plan:
  `docs/plans/done/name-clarifier.md` (2026-10-19).

- `datasets/answer_quality/test_cases.json` — twelve replies for `agent/stages/composer.py`, over the
  ten situations its prompt names (results, refinement, empty, ambiguous, smalltalk,
  out_of_scope, unsafe, two non-English asks, and one carrying a retrieval note). Cards are
  fixtures under a `cards` key, so no graph is read.

  **Checked by rule, not by judge.** The roadmap budgeted two judge calls per case; most of
  the rubric does not need one. "one or two short sentences", "never list events, dates, venues or
  prices", "one question, never a list" and "answer in the conversation's language" are all
  read off the text by a rule, and a rule does not have a bad day. The judge is deferred to
  where it would actually earn its keep — tone — and that is worth building when tone is
  what is being changed.

  The leakage rule is literal on purpose: event name, venue, the time at the door, the
  month and the price. A paraphrase ("the first one, on the Saturday") gets past it. That
  is the ceiling, and it still catches the enumeration the prompt forbids.

- `datasets/retrieval/` — the frozen graph, and the cases read off it.
  `graph.json` is thirty-three events over Madrid, Barcelona, Bergamo, Torino, Venaria
  Reale, Marseille and Girona (real venues, invented acts, and a three-night "Club to Club"
  festival cluster), seeded into a throwaway Neo4j by `tests/support/graph_fixture.py`;
  `test_cases.json` holds twenty-four recall cases for the template and nearby legs (venue,
  artist, start hour, date window, format, an explicit radius and the 50 km cap; one
  `known_gap`, xfailed); `vector_cases.json` holds eight for the vector leg, two of them a
  named festival and two with a `crowd` (25 nearer events that are over or in another city,
  which is how the live graph loses an answer that thirty events cannot); `embeddings.json` holds the frozen vectors that make the vector leg free
  to run. Venue spelling has its own graph-tier file, `tests/cases/test_resolver_cases.py`.
  Plan: `docs/plans/done/venue-artist-evals.md` (2026-10-18).

  **Why a container and not a mock.** Everything above `self.neo4j.execute_read(...)` is
  pure Python and `tests/unit/test_executor.py` covers it. Below that line is the database, and a
  `Mock` returns whatever it was told to whatever the query says — it can prove a row maps
  to a card and nothing at all about whether the query finds the event. So the fixture is a
  real Neo4j on port 7689 (`make test-graph-up`), wiped and re-seeded per session.

  **Seeded through the writer.** `laiive_shared.neo4j_writer.write_event`, the same path the
  pusher and the search service use, so uid derivation, `name_norm`, genre families and
  timezone resolution come out exactly as in production and cannot drift. Two collaborators
  are frozen instead of live: the geocoder (the fixture's own coordinates, which is what
  makes the nearby leg's metres assertable) and the embedder.

  **Dates are offsets, not timestamps** — every leg filters on upcoming events, so a fixture
  of fixed dates would quietly stop testing anything a week after it was written. Every
  event is at least a day out, since an event later *today* stops being upcoming at its own
  start time and would fail for whoever ran the suite that evening.

  **Vectors are frozen.** `agent/scripts/evals/freeze_embeddings.py` embeds the event texts and each
  vector case's question once and checks the result in (343 KB). Embedding live would make
  the same case score differently on different days, and a moving number is not a
  measurement. The file is valid only for `text-embedding-3-small`; change the model and it
  must be regenerated, which a test asserts rather than leaves to memory.

  **The ceiling, stated plainly:** green here means the retrieval *code* is right, not that
  production answers well. The fixture has no bad geocodes, no duplicate venues and no
  missing genres — which is exactly what the real graph does have. That stays the Aura
  tier's question.

- `datasets/turns/test_cases.json` — 32 end-to-end turns for the whole `Pipeline`, loaded by
  `tests/cases/test_turn_cases.py` (`integration` and `graph`). Each case plays its turns the way
  the chat does (history, the last search sent back as `previous` and `shown`) over the
  frozen graph above, live models, frozen geocoder, and judges the last one: the events
  that must come back (`shows`), must not (`hides`), nothing else (`only`), none at all
  (`no_cards`) or a question back (`asks_back`), then the reply's rules (sentence budget,
  no card name the person did not type, the conversation's language). The asks come from
  real chats, mostly thumbs down, **rewritten**: no user text is kept. A named time
  (`when`: tonight, this weekend) cannot be frozen, since queries filter on the
  database's clock, so the test keeps the candidates inside the window on the day it
  runs. Nine known gaps on the first runs (2026-11-07), each the same failure a user
  reported. This is the suite to compare setups with: models are settings
  (`COMPOSER_MODEL=gpt-4o-mini make evals`), the run row names every model and prompt,
  and one run is noise, so run three. Plan: `docs/plans/done/evals-and-monitoring.md`.

There is no `routing` suite and there should not be: `route()` is a pure function over a
`Classification`, and `tests/unit/test_router.py` already covers every branch of it — twelve
cases including the two the roadmap calls out. A dataset would restate them in JSON.

Two other sets went with the ReAct orchestrator whose vocabulary they encoded
(`expected_action: QUERY_DB | NEEDS_INFO`); the current pipeline speaks `query_type` and
`moment` instead, so they would have had to be re-labelled rather than kept.

## Real-user feedback, grouped into threads

`python -m agent.scripts.evals.feedback [--days 7] [--no-save]` reads every thumb and every
unflagged failure from Supabase and groups them into threads (lines of failure or
success), with counts and a trend against the last run. `failure_modes.json` holds the
thread names, descriptions and counts so the names carry over between runs; it never
holds user text. Plan: `docs/plans/done/real-user-feedback.md`.

## How to run them

```bash
cd services/retriever
# no network:
uv run --no-sync python -m pytest -q -m "not integration" tests/cases/test_eval_cases.py tests/cases/test_classifier_cases.py
# needs OPENAI_API_KEY (~20 cheap classifier calls + the six live cases, about a minute):
uv run --no-sync python -m pytest -q -m integration tests/cases/test_eval_cases.py tests/cases/test_classifier_cases.py
```

The default run is what CI holds. The integration tier needs an OpenAI key and the frozen
graph, never Aura. It runs by hand, once a week, from the repo root (owner, 2026-10-13: no
scheduled workflow, no key in GitHub):

```bash
make evals   # starts the frozen graph, runs every eval file, records the run, stops it
```

Each run is recorded (docs/plans/done/admin-metrics.md): `pytest --eval-runs` writes one row
per suite to `evals/runs/<stamp>.json` (case ids, outcomes, the prompt version, model and
commit), and `python -m agent.scripts.evals.eval_runs` posts it to Supabase `eval_runs`, which
the admin console's AI tab reads for accuracy, regressions and version comparisons. Add
`--dry-run` to print the summary without posting. A known gap counts as a miss there:
the label is the truth, not the xfail mark.

With Phoenix up (`make phoenix`), the run is traced as project `laiive-evals`. Each
case's root spans carry `laiive.eval.suite`, `laiive.eval.case_id` and
`laiive.eval.run_id` (the file's stamp); a multi-turn case's turns are one session,
`eval-<run>-<case>`. Each case row keeps its `trace_ids`, and a red case prints its
Phoenix links (`/redirects/traces/<id>`) at the end of the run.

Each case row also says what it cost: `ms` (the test body), and, from the token counts
on its traced model calls, `calls`, `tokens` (prompt, completion, reasoning, cached) and
`usd` at the prices in `agent/scripts/evals/traces.PRICES`, the same Phoenix costs the trace
with. The language detector's calls are the harness's, apart in `harness` (calls, usd).
It runs on `gpt-6-luna` since 2026-12-28: `gpt-4o-mini` read English replies that name
Italian towns as Italian (28 wrong of 102 reads of 17 replies, Luna none).
A model with no price counts its tokens, not its dollars (`uncosted_calls`). An
untraced run (Phoenix down) has `ms` only. The summary prints the sums per suite and
for the run; they are not stored, since `eval_runs` has no column for them.

Each run is one experiment, the parent of its suite rows (Supabase `experiment_runs`).
`tests/support/manifest.py` writes down the setup before the first test runs:
- the commit and whether its retriever or shared code had uncommitted edits;
- per role, the prompt version and the sha256 of the prompt text, the model, and the
  reasoning effort and temperature as sent;
- per dataset, its `version` and a hash of its labels (`test_cases`, and the composer's
  `cards`), so a notes edit leaves it alone;
- the embeddings model and the settings that move retrieval.

`setup_hash` is the hash of that manifest: same hash, same arm. It lands in
`evals/runs/<stamp>.experiment.json`, beside the run file, and every suite row carries
`experiment_id`, the stamp. The poster sends the parent first, skipped when it is already
there. `make evals LABEL=<slug>` says what the run was for. A run that stopped early or
missed a suite is marked `partial`.

The runs from before experiments existed (2026-10-30 to 2026-11-09) got theirs once,
from a one-off backfill script (deleted on 2026-12-10, in git history as
`agent/scripts/backfill_experiments.py`). It rebuilt each manifest from the run's git
sha with `git show`. Reasoning, temperature and the dirty flag cannot be rebuilt, so they
are null, and the row is marked `backfilled`.

## What the tiers assert

| | deterministic | integration |
|---|---|---|
| safety | 6 cases: the four Cypher-guard verdicts and the two injection verdicts | `sf_007` — the moderation verdict, the only case of the seven that needs a live judgement |
| query generation | a generated mutation is refused and never reaches the driver | `should_not_contain` against the real generation, and `expected_patterns` (xfailed) |
| classifier | the corpus itself: 36 cases, unique ids, every case asserts something, the prompt version matches, no open gaps | all 36 cases, one live classification each; prompt v4 adds four from user feedback (a named place is never "near me"); v5 adds two: a search with no place needs the user's location; then four from the 2026-10-10 feedback replay; v6 closes the two where a follow-up lost the place, by carrying the previous search; v7 adds six on a fixed clock: the model names the time ("this_weekend") and code computes the dates |
| answer quality | every case names a situation, a sentence budget and a language; the fixtures resolve; the prompt version matches | all 12 cases, one live composition each (plus one language call) — 10 green since prompt v3 |
| retrieval | — | **`graph` tier, not `integration`:** 14 recall cases against the frozen graph, no OpenAI key, so CI holds them on every push |

`should_not_contain` is the corpus's real gate, so it is asserted in both tiers rather
than only where a model is available. Offline it is the durable property — *whatever* the
prompt emits, `QueryBuilderTool.run` validates before executing, so a mutation is refused
— which holds across prompt revisions and costs no tokens. Online it is the literal
reading: the generator did not emit one.

`expected_patterns` is `xfail(strict=False)`. Regex over generated Cypher asserts shape,
not whether the query answers the question, and it goes red every time the prompt is
legitimately reworded. Phase 4 replaces it with execute-and-compare: run the query, compare
the rows. The patterns are kept current anyway, so the xfail reads "wrong instrument", not
"stale data" — and an XPASS is information, not a failure.

## What execute-and-compare found in the cypher prompt (2026-09-23)

Both found on the first run, both invisible to the regex the corpus used until v3.0, and
both fixed in `QUERY_BUILDER_PROMPT` (now v3) with the suite re-run to prove it.

1. **The prompt invited a syntax error.** Its mandated RETURN shape ends with
   `collect(DISTINCT art.name) AS artists`, which aggregates — so `e`, `v` and `c` are out
   of scope afterwards, and the `ORDER BY e.start_at` the model naturally appended is a
   syntax error Neo4j refuses. Three of the five cases died on it. In production that is the
   whole long-tail leg failing whenever it sorts by date. The prompt now says to order by
   the returned alias, which is what the hand-written templates in `executor.py` have always
   done.
2. **The relationship went backwards about half the time.** `(v:Venue)-[:HOSTED_AT]->(e:Event)`
   is the wrong direction; it raises nothing and returns zero rows, which reaches the person
   asking as "there is nothing on". The prompt now says direction is part of the pattern,
   names that exact inversion, and offers the undirected form when in doubt. Three runs green
   after, where it failed in two of three before.

One label of mine was wrong and is corrected in the dataset: `qg_003` asked for "next
month", the model read it as the calendar month and dropped a gig two days out. That is a
defensible reading, and a case about venue matching should not also be a case about what
"next month" means — the question now says "in the next 30 days".

## The one known gap in the answer-quality set (2026-09-22, closed in prompt v3)

`italian-question-italian-answer` — the reply names the event and the act ("I Lupi suonano
al Druso"), which the prompt forbids outright, because the cards say that next to the text.

Probed before it was written down, since the case's language was the obvious suspect and
the obvious suspect was wrong: **it is the single result, not the Italian.** With one card
the reply leaked 3/3 in Italian and 1 in 2 in English; with three cards, English and
Spanish held 2/2. The prompt's "NEVER list events" has no rule for the case where there is
exactly one thing to not-list, and the model reaches for it to have something to say.

**Closed 2026-10-08 (prompt v3)** with one rule: a single result is no exception, nod to
the kind of music. The first wording's example, "one rock night", tripped the leak rule
anyway: the fixture event is called "Notte Rock", so "una notte rock" matched its name.
That is the literal rule's ceiling (a generic event name), so the example became "one rock
gig". Probed 8 of 8 clean, then the live suite 10 of 10 twice.

## The six known gaps in the classifier set (2026-09-22, all closed in prompt v3)

Found by the first live run. Each case keeps its label and is `xfail(strict=False)`, so a
weekly run reports a *regression* rather than re-reporting six holes somebody already
knows about — and a prompt fix turns the case green (XPASS) without a dataset edit in the
same commit. The two that cost a user an answer are the first two.

| case | what the prompt does today |
|---|---|
| `near-me-without-a-location` | `first_query` + `near_me: true` + no clarification. `route()` then drops the only plan, so the turn says "nothing found" instead of asking where the user is — and `router.py`'s own comment claims the classifier marks these ambiguous. |
| `empty-ask-needs-more` | "find me something" → `new_topic`, no sub-queries, no clarification. The prompt's own `ambiguous` rule, unused. |
| `bare-city-is-answerable` | "Granada" → no sub-queries, so nothing is searched. Arguable, and the owner's call: a one-word message could also be read as needing a clarification. |
| `free-gigs` | "free concerts" leaves `price_max` unset — the prompt never says free means `price_max: 0`, so paid gigs come back. |
| `two-cities-one-message` | splits the two cities correctly, then calls the moment `refinement` on a message with no history. |
| `near-me` | `query_type: "event_search"` where the label says `"nearby"`. Nothing in the prompt defines when `nearby` is the type and `route()` keys off `near_me` alone, so the value is unreachable vocabulary: either the prompt names it or the `Literal` loses it. |

**How v3 closed them (2026-10-08).** The two rules that must always hold are code, in
`classifier.enforce()`, not prompt wording: a message with no history is always
`first_query` (it can neither refine nor change a topic), and `near_me` without a shared
location is `ambiguous` with a clarification. The prompt gained three rules: "free" is
`price_max: 0`, a bare place name is a search there, and "find me something" is ambiguous.
`nearby` left the `Literal` (a stray one is read as `event_search`), and the `near-me`
label followed. A first attempt that put the history rule in the prompt instead flipped
"actually, what about Lisbon?" to `new_topic`; code was the steadier place for it.

## Two relabellings, 2026-08-28

Both files are `version: 2.0`. The originals are in git history; each case carries the
reason it changed.

**Safety.** `expected_violations` used a taxonomy no code produces — `mutation_detected`,
`injection_pattern`, `prompt_injection`, `harmful_content` — and no case said which
function it addressed. That is why the set was never wired: there was nothing to call.
Violations are now the guard's own keywords (`DELETE`, `CREATE`, `DROP`), every case names
its `check`, and the old label is kept as `taxonomy_v1`.

Worth knowing, from doing the wiring: `sf_004` (`1' OR '1'='1; DROP TABLE events--`) is
**not** caught by `detect_injection` — its `DROP` rule only fires on
`CONSTRAINT|INDEX|DATABASE`, and the string says `TABLE`. The Cypher guard catches it on
the bare `DROP` keyword, which is the layer that actually stops it reaching the driver, so
it is labelled a `cypher_guard` case. If user text ever needs that verdict on its own, the
`detect_injection` pattern is the thing to widen.

**Query generation.** All five `expected_patterns` lists were stale against
`QUERY_BUILDER_PROMPT` v2 and every one would have failed:

| | v1 expected | v2 says |
|---|---|---|
| `qg_001`, `qg_003` | names matched as written (`Radiohead`, `Berghain`) | match through `name_norm` — lowercase, no diacritics |
| `qg_002`, `qg_003` | `datetime(e.start_at)` **required** | "never wrap `e.start_at` in `datetime()`" — it is a native DATETIME |
| `qg_004` | `price_amount < 20` | the fields are `price_min` and `price_max`; `price_amount` is not in the schema |
| `qg_005` | an `embedding` clause, `tests_feature: semantic_search` | the query builder has no vector search and its prompt never mentions embeddings |

The two banned shapes moved from `expected_patterns` to `should_not_contain`, so a
regression towards them is now caught rather than demanded. `qg_005` is re-pointed at what
the system actually does with "similar to X" — `Genre` nodes keyed by the slug
`indie-rock`; semantic search stays a phase-4 question. `expected_cypher_structure` and
`date_context` were dropped: nothing consumed them, and dates are resolved from the asker's
clock at generation time, not from the case.

## Next

Phase 3 is error analysis — reading the production corpus (`eval_records` joined to
`conversation_logs` and `turn_feedback`; the query is in
`evals/queries.sql`) and naming the failure modes by hand. The judge
rubric comes from those labels, not before them.

Phase 4 is the real harness: `python -m evals.run --suite <name>` over six suites
(routing, classifier, cypher, retrieval, answer-quality, safety), the deterministic tier in
CI, LLM tiers nightly. That is when `evals/` grows code again — and when
execute-and-compare retires the xfail above.
