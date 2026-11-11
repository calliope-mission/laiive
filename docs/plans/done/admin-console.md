---
status: done
step: evals
next: none
---
# Admin console

Owner, 2026-10-28: one console for the admin, in tabs, usable from the phone. Four tabs:
Usage, Problems, Homework, Mail. Most of it this session; email summary and chat
complaints later.

## What exists today
- `/admin` is the sweep review queue plus search stats. Both come from the search service,
  which runs only in local Docker, so from the phone (production) they answer 502.
- Supabase, service role only, 90-day retention (thumbs-down turns kept):
  `conversation_logs` (every chat, pro chat and publish request: user, role, status,
  duration, payload with the messages and the shared location), `eval_records` (answer,
  row count, errors, latency, query type), `turn_feedback` (thumbs and reason),
  `push_records` (pro creates and edits, writer verdict), `search_reports` (sweeps,
  Tavily credits), `user_roles`, `profiles`, `organizations`.
- Graph: an Event carries `source` and `owner_id`. Retriever `/health` checks Neo4j and
  OpenAI.
- Missing: no browser analytics, no session id on anonymous turns, and no record of what a
  turn asked for (city, genre, artist): `eval_records` keeps only the query type.
- Phoenix has a cost per trace, but only for what it traces: local runs (sweeps, evals,
  dev). Production never traces (decision 2026-10-16), and the Fly gateway cannot reach
  `localhost:6006`.

## Design
- Routes: `/admin` becomes the console; tabs are nested routes
  `/admin/usage|problems|homework|mail`, with a bottom tab bar on the phone. The old queue
  moves to `/admin/sweeps`, linked from Homework (works only on the local gateway).
- Sections are native `<details>` (expand and collapse, no script). Bars and tiles reuse
  `Tile` and `Columns` from `admin/AdminStats.tsx`. No chart library.
- Filter: one window switch per tab, 7 / 30 / 90 days (90 is the retention limit).
  A city filter only if the owner misses it.
- Data: one gateway file `services/gateway/src/admin.ts`, behind `requireRole("admin")`,
  one call per tab.
  - Supabase numbers: SQL functions in one migration (`admin_usage(days)`,
    `admin_problems(days)`, `admin_homework()`), service role only, each returns one JSON.
    Tradeoff: the owner runs `supabase db push`; the other way (pull rows and count in the
    gateway) needs no migration but breaks past the 1000-row page of the Supabase REST API.
  - Graph numbers: one retriever route `GET /admin/graph-stats` behind the internal key.
    The Cypher in `search/agent/stats.py:graph_summary` moves to `laiive_shared` so both
    services use the same queries.

## Tab 1: Usage
Owner, 2026-10-28: all eight base sections plus demand vs supply, missed asks, returning
users and the funnel. Time spent covers signed-in users only (anonymous turns stay counts).

A new `asked jsonb` column on `eval_records` (per sub-query: city, country, genre, artist,
venue, group, near me, dates; plus language) feeds sections 7, 9 and 10. Going forward
only; older turns fall back to the shared-location city.

1. Graph: events total, upcoming, added per week, by source (sweep, pro, admin); venues,
   artists; start time and price known (%).
2. Users: signed up (total, new per week), by role, pro users with their org, active
   users in 7 and 30 days.
3. Interactions: chat turns per day (anonymous and signed in), pro chat turns, publishes,
   thumbs up and down, saved events.
4. Searches by user: top users by turns, last seen.
5. Time spent: sessions (turns less than 30 minutes apart) per signed-in user; median
   length, turns per session.
6. Events published by users: per pro and org, created and refused.
7. Activity by location: turns by city, next to upcoming events in that city and its
   empty-answer rate.
8. Costs: model costs per project and day from `daily_costs` (written by `make traces`
   from Phoenix, see `docs/plans/production-tracing.md`; the section says how old the
   numbers are), Tavily credits this month (from `search_reports`), fixed costs against
   the $30-50 budget.
9. Demand vs supply: per asked city, asks, upcoming events and empty-answer rate.
10. Missed asks: empty answers grouped by the artist, genre, venue or place asked for.
11. Returning users: of the signed-in users active in a week, how many came back the next.
12. Funnel: anonymous turns, sign-ups, pro users, first publish.

## Tab 2: Problems
- At the top, an "Urgent" and an "Important" card. Fixed rules in code:
  - Urgent: a health check fails (retriever, pusher, Neo4j paused, OpenAI); any 5xx in the
    last 24 hours; a pro publish refused or failed in the last 24 hours.
  - Important: thumbs-down in the last 7 days; empty-answer rate over 40% in the window;
    turns with pipeline errors; failed sweeps.
- Sections: service health; thumbs down (question, answer, reason, a link to label it);
  pipeline errors; HTTP failures by status and route (429 apart); empty answers by city
  and query type; slow turns (p95 latency); failed publishes; failed sweeps.
- Not here: Fly logs. Nothing stores them; the tab links to the Fly dashboard. Shipping
  logs somewhere is a later decision.

## Tab 3: Homework
- v1 has one task kind: label a turn.
  - Queue: thumbs-down turns first, then unflagged failures (error, empty answer,
    HTTP >= 400) that have no label yet. Newest first.
  - Form: verdict (right or wrong), failure mode (the owner's list in
    `services/retriever/evals/failure_modes.json`, bundled at build), what it should have
    said, target dataset (classifier, answer quality, retrieval, none), note. Save or skip.
  - Store: new table `eval_labels` (request_id, verdict, failure_mode, dataset, expected,
    note, labeled_by, created_at), service role only. The retention jobs keep labeled turns.
- Also listed with a count: sweep reports waiting (link to `/admin/sweeps`).
- Later, to discuss (self-improvement step): a script the owner runs that turns new labels
  into dataset cases with `source: user`; a label count that starts the self-improvement
  loop or updates a plan; the dedup CSV and the inkclub verdicts moved into this queue.

## Tab 4: Mail
- A button to https://correo.piensasolutions.com/ (opens a new tab).
- Later: an email summary (needs mailbox access and a model call) and urgent chat
  complaints (pro chat first, then user chat).

## Steps
- [x] 1. Shell: `/admin` tabs and bottom bar, `/admin/sweeps` keeps the old queue, Mail tab.
- [x] 2. Migration 20261028000033: the three functions, `eval_labels`, `eval_records.asked`,
      `trace_batches`, `daily_costs`, retention update. Checked in Docker with
      `supabase/tests/admin_console.test.sql` (all pass, 2026-10-28).
- [x] 3. Retriever `GET /admin/graph-stats` (checked read-only on the live graph: 1056 events,
      484 upcoming) and `eval_records.asked`; gateway `src/admin.ts` with tests.
- [x] 4. Usage tab.
- [x] 5. Problems tab, its urgent and important rules in `admin/triage.ts`.
- [x] 6. Homework tab (label form, save, skip).
- [x] 7. Owner: `supabase db push`, then deploy gateway, retriever, frontend; open `/admin`
      on the phone. The retriever must go after the migration: before it, the `asked`
      column is missing and every eval record insert fails.
      Done: deployed in v0.18.0, and a Homework label was saved on 2026-10-29 at 09:17
      (Supabase `eval_labels`, read 2026-11-11).
- Later, not built, moved when the plan closed (2026-11-11):
  - labels into datasets and a label count that starts the loop:
    `self-improvement-loop.md`;
  - the dedup CSV and the inkclub verdicts: they stay with `dedup.md` and
    `inkclub-music-rule.md`;
  - email summary, chat complaints, log shipping: no plan until the owner orders one.

## Decisions
- 2026-10-28: step `evals`; Usage gets the four extra sections; time spent covers
  signed-in users only.
- 2026-10-28: costs come from Phoenix, never from the OpenAI billing API (owner). Phoenix
  must see production first: `docs/plans/production-tracing.md`.
- 2026-10-28: build the console now; the cost section fills in once tracing lands (owner).
- 2026-10-28: the console's counts leave out admin turns (the owner testing, and the local
  gateway writes to the same Supabase). Labels are appended, never updated; the latest row
  per request is the verdict. Failure modes come from `failure_modes.json` at build time
  (`@evals` alias), so a new mode there needs a frontend deploy.
- 2026-10-29: migration 33 pushed (owner); gateway and retriever deployed from `develop`, then released as v0.18.0. Step 7 is down to the phone check.
- 2026-11-11 (owner): plan closed.
