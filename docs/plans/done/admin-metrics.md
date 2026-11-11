---
status: done
step: evals
next: none
---
# Admin: AI engineering metrics and product analytics

Owner, 2026-10-29: two more tabs in the admin console, "AI" and "Product". AI system
quality, product performance, and opportunities backed by numbers. Reuse the console
(`docs/plans/admin-console.md`); share one telemetry store; never show an invented number.

## What exists (surveyed 2026-10-29)
- Console: `Tile`, `Columns`, `Rows`, `Section`, `Line`, `WindowSwitch` (7/30/90 days) in
  `frontend/src/admin/ui.tsx`; one SQL function per tab (`admin_usage`, `admin_problems`,
  `admin_homework`, migration 33); one gateway route per tab in `services/gateway/src/admin.ts`
  behind `requireRole("admin")`; fixed rules in `admin/triage.ts`. Admin turns are left out.
- Stores: `conversation_logs` (request, role, route, status, whole-stream duration, body),
  `eval_records` (answer, cyphers, query type, moment, row count, latency, errors, `asked`),
  `turn_feedback`, `eval_labels` (right/wrong per turn, failure mode, dataset), `push_records`
  (writer verdict, draft, latency), `saved_events`, `daily_costs` (from Phoenix via `make traces`),
  `search_reports`, graph stats (`/admin/graph-stats`).
- Evals: classifier 108 cases, composer 17, clarifier 8, query generation 5, safety 7,
  retrieval 29 + 6 vector; `make evals` runs the model tier by hand. Results go to pytest
  stdout only. Prompt versions are pinned per dataset; models sit in `config.py`.
- Not measured anywhere: browser events (card opens, outbound clicks, map vs list, first
  token), anonymous sessions, per-stage timings and tokens (only in spans, which production
  does not send yet: `production-tracing.md` step 3), the extracted draft before the human
  edited it, review time, retries.
- No labeled data for flyer/voice/document extraction or for dedup (the 52 rows in
  `services/pusher/evals/dedup_review.csv` have no verdicts).

## Design
- Routes `/admin/ai` and `/admin/product`, two more entries in the console's tab bar (six
  tabs: the bar scrolls sideways on the phone, like the org page's).
- Data: `admin_ai(p_days)` and `admin_product(p_days)`, same pattern as migration 33 (one
  JSON each, security definer, service role). Each returns the window and the previous
  window of the same length, so every tile shows its change. Gateway: `GET
  /api/admin/console/ai|product`. Percentiles in SQL (`percentile_cont`).
- Every metric the owner listed appears on its tab. One that cannot be computed shows "—"
  with one line saying why and what unlocks it (`A.ai.unavailable`, `A.product.unavailable`).
  Nothing is estimated or invented.
- Views: KPI tiles with deltas, `Columns` by day or week for trends, two `Columns` side by
  side for this window against the previous one, `Section` drill-downs that list the turns,
  cases or users behind a number (request ids link to the Homework label card). Filters:
  the days window; a role split (anonymous, signed in, pro) where it matters. No chart
  library (console decision).
- Opportunities: fixed rules in `admin/opportunities.ts`, the `triage.ts` way, no model
  call. Each finding names the metric, the number and the window, and points at the plan
  file that owns the fix. Examples: a suite's pass rate fell since the last run or a case
  that passed now fails; llm_cypher fallback over 20% of plans; empty rate up week over
  week; p95 over the previous window by a third; a failure mode's count grew; a city with
  asks and no upcoming events; D7 retention under 20%; publishes refused over 10%.
- AI accuracy comes from the labeled datasets, through a new `eval_runs` store written by
  `make evals`, never from live traffic. Live traffic gives rates (success, empty, error,
  latency); the owner's labels in `eval_labels` give the labeled live subset.
- Privacy: the anonymous session id is a random uuid in localStorage, sent as a header,
  never tied to an IP, a user agent or a person; it joins to `user_id` only after sign-in.
  `ui_events` stores allowlisted names, a request id, an event uid and milliseconds, never
  text or URLs. 90-day retention like the logs. Reads stay behind `requireRole("admin")`.

## Metrics, by source and phase
Source: T = today's tables, R = `eval_runs` (phase 1), I = new instrumentation (phase 2),
D = data the owner must produce (phase 3). "proxy" says the definition on the tile.

AI tab, retriever
| metric | how | phase |
|---|---|---|
| task success rate | T: event_search turns with results and no error (proxy); labeled: `eval_labels` right/wrong | 1 |
| intent classification accuracy | R: classifier suite pass rate, by prompt version and model | 1 |
| entity extraction P/R/F1 | R: per case in phase 1; per field once the classifier test records field outcomes | 1, 2 |
| query selection and parameter accuracy | R: retrieval suite pass rate; I: live plan kinds per turn, llm_cypher fallback share | 1, 2 |
| multi-turn constraint preservation | R: classifier cases with history (moment refinement) | 1 |
| clarification accuracy | R: clarifier suite; T: live clarification rate (moment ambiguous, proxy) | 1 |
| grounded answer accuracy | R: composer suite (`invents_nothing`, `no_leakage`); T: labeled turns | 1 |
| query template coverage | R: retrieval cases per template; I: live share of turns per plan kind | 1, 2 |

AI tab, publisher
| metric | how | phase |
|---|---|---|
| multimodal extraction F1 | D: a labeled set of flyers, voice notes and documents does not exist | 3 |
| field-level accuracy | I: extracted draft kept per turn (`push_turn_records`), joined to the published draft | 2 |
| entity resolution F1 | R: resolver and clarifier cases (graph tier) | 1 |
| deduplication P/R/F1 | D: the 52 dedup rows need the owner's verdicts, then a dataset | 3 |
| human correction and rejection rates | T: rejections from `push_records` verdicts; I: corrections from the draft join | 1, 2 |
| first-pass acceptance rate | I: published with no field edited and verdict created | 2 |
| publication success rate | T: created + adopted over create attempts; by verdict | 1 |

AI tab, reliability and efficiency
| metric | how | phase |
|---|---|---|
| workflow and tool success rates | T: turns and publishes by outcome; I: per plan kind, per ingest kind | 1, 2 |
| error, retry and timeout rates | T: `errors`, HTTP status, timeouts in error text; I: the classifier's own retry count (SDK and driver retries are not visible, said on the tile) | 1, 2 |
| p50/p95/p99 latency | T: retriever `latency_ms`, gateway `duration_ms`, writer `latency_ms` | 1 |
| tokens and cost per successful task | T: `daily_costs` over successful turns per day; empty until the owner sets the tracing secrets | 1 |
| human review time | I: `eval_labels.seconds_spent` from the Homework card | 2 |
| evaluation results and regression rates | R: last run per suite, pass rate over runs, cases that flipped | 1 |
| compare model, prompt and workflow versions | R: runs grouped by suite, prompt version, model, git sha | 1 |

Product tab
| metric | how | phase |
|---|---|---|
| new users, DAU/WAU/MAU | T: signed-in users; I: anonymous sessions by day | 1, 2 |
| activation rate | T: signed up and one turn with results within 7 days | 1 |
| D1/D7/D30 retention, cohorts | T: signed-in, by sign-up week | 1 |
| returning users | T: already in Usage; linked, not repeated | 1 |
| feature adoption | T: save, thumbs; I: map view, share, card open, ticket, source, directions | 1, 2 |
| successful event discoveries | T: turns with results (proxy); I: a card opened or saved after a turn | 1, 2 |
| discovery funnel | T: turns, with results, saved; I: card open, outbound click | 1, 2 |
| zero-result rate | T: by day and by query kind | 1 |
| event detail views and outbound clicks | I: `ui_events` | 2 |
| map and conversational search usage | I: `ui_events` view switches | 2 |
| search abandonment and reformulation | T: signed-in sessions (30-minute split, as Usage does); I: anonymous | 1, 2 |
| turns to successful discovery | T: signed-in sessions; I: anonymous | 1, 2 |
| time to first token, time to first useful result | I: measured in `Chat.tsx`, posted as `ui_events` | 2 |
| tokens per second | I: composer usage (`include_usage`) and compose stage time in `eval_records.turn` | 2 |
| p50/p95/p99 response latency | T: gateway `duration_ms` | 1 |
| conversation abandonment | T: signed-in sessions ending on an empty or failed turn; I: anonymous | 1, 2 |
| clarifications per conversation | T: moment ambiguous per session (proxy); I: `clarified` flag | 1, 2 |
| frontend and API errors | T: HTTP status by route; I: `ui_events` error | 1, 2 |
| new and active publishers, publisher retention | T: `user_roles`, pro turns, `push_records` | 1 |
| submissions and publications, completion rate | T: pro chat sessions against publishes | 1 |
| active upcoming events | T: graph stats | 1 |
| coverage by category and location | T: by city exists; one Cypher line adds by genre family | 1 |
| demand vs supply | T: already in Usage; linked, not repeated | 1 |

## Steps
Phase 1: everything "T" and "R", no new browser code.
- [x] 1. Migration 20261029000034: `admin_ai(p_days)`, `admin_product(p_days)`, table
      `eval_runs` (ran_at, suite, prompt_version, model, git_sha, passed, failed, xfailed,
      skipped, cases jsonb, duration_ms; service role only, no retention). Checked in Docker
      with `supabase/tests/admin_metrics.test.sql` (all pass, 2026-10-29; migration 33's
      test still passes on top).
- [x] 2. `make evals` runs every eval file with `--eval-runs` (hooks in the retriever's
      `tests/conftest.py`, logic in `tests/eval_runs.py`), which writes
      `evals/runs/<stamp>.json` (gitignored); `agent.scripts.eval_runs` posts it. Checked
      on the offline safety cases (6 cases, one row). `graph-stats` gains
      `upcoming_by_genre`.
- [x] 3. Gateway `GET /api/admin/console/ai|product` with tests. Frontend: `AiTab`,
      `ProductTab`, the six-tab bar, `Pairs`, `Findings` and `Unavailable` in `admin/ui.tsx`,
      the helpers and the "what to improve" rules in `admin/metrics.ts` with tests.
- [x] 4. Owner: `supabase db push`, deploy gateway and retriever, run `make evals` once,
      open the tabs on the phone. Order: the migration before the gateway (else the two
      tabs answer 500); the retriever only adds the genre families (the tab says so
      until then).
      Done: migration 34 pushed and deployed (v0.18.0, v0.19.0); `eval_runs` has rows
      from every `make evals` since 2026-10-30.

Phase 2: instrumentation, one migration, small code in each service. Closed 2026-11-11
with steps 5-9 not built. The owner approved only the session id (2026-11-08), which
`evals-and-monitoring.md` built. Per-case time, calls and cost came with that plan's E4.
- [ ] 5. Migration: `conversation_logs.session_id`, `eval_records.turn jsonb` (plan kinds,
      stage ms, tokens, clarified, carried, retries), `ui_events`, `push_turn_records`,
      `eval_labels.seconds_spent`; retention for the new rows.
- [ ] 6. Frontend: session id header, `ui_events` posts (view switch, card open, ticket,
      source, directions, share, first token, first result, done, error), review seconds.
      Gateway: `POST /api/ui/events` (allowlisted names, anonymous allowed, rate limited),
      session id on the logs, ingest requests logged.
- [ ] 7. Retriever: `turn` facts from the pipeline (stage times, plan kinds, tokens with
      `include_usage`, clarified, carried fields, classifier retries). Pusher:
      `push_turn_records` per chat turn; the publish body carries the turn's request id.
- [ ] 8. Classifier test records per-field outcomes, so extraction P/R/F1 is per field.
      Moved to `self-improvement-loop.md`: the shared scorer there can carry it.
- [ ] 9. Owner: push, deploy, check the new numbers fill in.

Phase 3: data only the owner can make. Moved when the plan closed (2026-11-11).
- [ ] 10. Dedup verdicts (`dedup.md`), then a dataset and its suite row in `eval_runs`.
      Moved: `dedup.md` (its acceptance suite gets a row like any eval file).
- [ ] 11. A labeled extraction set (about 20 flyers, voice notes and documents with the
      true fields), then a pusher suite and its row. Moved: `self-improvement-loop.md`.
- [x] 12. Tracing secrets on Fly (`production-tracing.md`), so cost per task fills in.
      Done 2026-11-07 (`production-tracing.md` step 3).

## Decisions
- 2026-10-29 (owner): step `evals`; phase 1 now, then stop; the anonymous session id and
  browser events of phase 2 are acceptable (random id, no IP, no user agent).
- 2026-10-29: `make evals` now runs every eval file without a marker filter (the offline
  safety cases and the graph-tier retrieval and resolver cases too), so one run carries
  every suite. Same model calls as before.
- 2026-10-29: a known gap counts as a miss in the pass rate: the dataset's label is the
  truth, the xfail mark only keeps the weekly run readable.
- 2026-10-29: retention cohorts count only users whose 1, 7 or 30 days are over, so a young
  cohort reads "—" instead of a low rate.
- 2026-10-29: cost per successful task uses the `prod-` projects only: evals, sweeps and
  local runs cost money but are nobody's task.
- 2026-10-29: the rules live in `admin/metrics.ts` beside the arithmetic they share with the
  tabs, not in a separate `opportunities.ts`. The role filter is left out of phase 1: the
  role split already shows where it matters (anonymous turns, pros), add it if missed.
- Accuracy numbers come only from labeled datasets (`eval_runs`) and the owner's labels;
  live traffic gives rates, marked as proxies on the tile.
- No model call in the opportunities: fixed rules with the evidence on the line.
- No new dependency: no chart library, percentiles in SQL, the pytest hook is stdlib.
- 2026-11-08 (owner): the session id of steps 5-6 is built in `evals-and-monitoring.md` ("Session id"): one conversation in sessionStorage, not the localStorage id of the Design above.
- 2026-11-11 (owner): plan closed. Phase 1 is live; what phase 2 and 3 left is marked on
  its step.
