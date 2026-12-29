---
status: active
step: foundation
next: owner unsets the retriever's LANGFUSE_* Fly secrets (phase 3); then the one-by-one list after phase 6
---
# Repo cleanup

The owner asked on 2026-10-20 to cut old docs, dead code, old folders, the `.agents` skills
and caches. A survey that day found the production code mostly clean: the weight is local
junk, old branches, handoff docs and a few dead files.

## Phase 1: local only, nothing in git (owner runs it)
All of these are git-ignored, so deleting them changes no commit. Auto mode blocks local
deletes, so the owner ran them, on 2026-10-23.
- [x] `.agents/` (eval-audit, langfuse, supabase, supabase-postgres-best-practices) and `skills-lock.json`.
- [x] `audit-report.json`, `audit-report-after.json`, `audit-baseline.json` (~2 MB of old aisg output).
- [x] `desktop.ini`, `.playwright-mcp/`, `services/retriever/logs/`. `supabase/.temp/` stays: it
      holds the CLI's link to the project, which `npx supabase db push` needs.
- [x] Caches (`.ruff_cache`, `.pytest_cache`, `.mypy_cache`, `__pycache__`): left alone. They come
      back on the next run, so deleting them only reclaims disk for a while.
- [x] Root `.venv/` (from 2026-08-14). Checked: the git hooks run pre-commit from the uv tool
      env, and each service has its own `.venv`. The shell's `VIRTUAL_ENV` points at it, which is
      only the harmless `uv run` warning `docs/dev-box.md` already names.
- [x] Worktree `.claude/worktrees/agent-a5fb3a4f44bc69b84` (branch `docs/explain-eval-layer`,
      merged, clean): git no longer listed it, so the folder went by hand.
- [x] Untracked `frontend/vite.screens.config.ts` and `docs/2609.24972v3.pdf`.
- [x] `.history/`: kept (owner, 2026-10-20). Never read.

## Phase 2: git branches (owner runs it)
- [x] Delete the local branches merged into `develop` (keep `develop`, `main`,
      `legacy/pre-refactor`, `experiment/k3s`): about 125, on 2026-10-23.
- [x] Drop the 6 unmerged local branches and the stash (`handoff.md` from 2026-09-20).
      Four are already in `develop` under other hashes. Two are not:
      `feat/type-scale-at-owner-size` (1 commit, 19 frontend files) and `fix/placeless-events`
      (5 commits, the Girona sweep and its reports). Already gone on 2026-10-23.
- [x] Delete the merged branches on `origin`: none left on 2026-10-23 (GitHub deletes a merged
      PR's branch); `legacy/pre-refactor` stays as an archive.
- [x] Two unmerged branches were still on `origin` and are deleted (owner, 2026-12-11):
      `feat/type-scale-at-owner-size`, whose local copy went on 2026-10-23, and
      `docs/model-bench-done`, with its local copy. `repo-structure.md` (Stage 4) says what each held.
- [x] Six more old branches held commits that were not in `develop`, and are deleted (owner,
      2026-12-11). Four were already in `develop` under other hashes: `feat/girona-sweep`,
      `fix/fires-group-aliases` and `test/known-gaps-2026-11-08` (local), and
      `feat/promoter-onboarding-and-surface` (on `origin`). `docs/plan-retriever-deployed`
      (local) was the first two commits of `fix/ink-club-dates`, below. `fix/placeless-events`
      (on `origin`, tip `7b81e8f`, five commits) was the first Girona sweep; the sweep that
      merged later replaced it (`done/girona-sweep.md`), and its local copy went on 2026-10-23.
- [x] `fix/ink-club-dates` (local only, tip `d626556`, five commits) is deleted too (owner,
      2026-12-11). It was held back for a second word, because it held the finished fix for Ink
      Club's dating gap (`9382f39`, search code and tests), which `develop` does not have and
      which `fix-event-dates.md` lists as the first root cause to fix, and plan notes of
      2026-10-23 and 2026-10-24 that the plan in `develop` lacks. The owner said to drop it
      knowing that. It was never on `origin`, so that fix has to be written again.

## Phase 3: docs and assets (branch `chore/repo-cleanup`)
- [x] `prefect.yaml`: dead. `serve.py` does the scheduling; its deployment names are stale and its
      packages miss `python-dotenv`. Dropped the "move prefect.yaml" line in `scheduler.md`.
- [x] Langfuse comments rewritten in present tense (pusher, retriever, shared, `.env.example`).
- [ ] Owner runs `flyctl secrets unset` for the retriever's `LANGFUSE_*`, then the Decisions line
      in `CLAUDE.md` about them goes.
- [x] `assets/brand/live-accents/` (handoff spec; the frontend has its own edited copies) and
      `assets/brand/reference-screens.html`. Doc lines that pointed at them fixed.
- [x] `assets/Laiive_Portfolio_Banner.pdf` and `.jpg`.
- [x] `docs/explain/*.html` and the `explain-doc` skill. Links in `retriever/evals` fixed.
- [x] `docs/references.md`, and its link in `docs/deploy.md`.
- [x] `docs/plans/done/`: kept.
- [x] `frontend/README.md:3`: stale list of gateway routes.

## Phase 4: dead code (same branch, own commit)
- [x] `frontend/src/components/EventMap.tsx` and its test: only the test imported it.
- [x] `frontend/public/brand/mask-saved.svg` (unused) and `icons.svg` (off the render path, the
      sprite reads `@brand/icons.svg`). Comments that named the copy fixed.
- [x] `frontend/tailwind.config.ts` `darkMode`: no `dark:` class anywhere.
- [x] `translations.ts`: `menu.account` and `cards.tickets`, in the type and all five languages.
      The test that checks the tickets pill is gone now matches `/tickets/i`.
- [x] `retriever/agent/pipeline.py`: `used_query` and `needs_more_info`, never read.
- [x] `retriever/agent/scripts/seed.py`: replaced by the frozen graph; bypassed `neo4j_writer`.
- [x] `retriever/agent/scripts/ops/backfill_group.py`: kept (owner).
- [x] `retriever/tests/test_llm_api.py`: "is OpenAI up" smoke test on gpt-4o; nothing ran it.
- [x] Frontend typecheck + 302 tests, retriever 401 unit tests: green.
- [x] `make check` green (the pre-push hook runs it), then the PR to `develop`: #216, merged
      2026-10-20.

## Phase 5: close the direct write route (same branch, own commit)
The gateway proxied `/api/push/validate-event` straight to the pusher's write. The frontend
moved to `/api/publish` (`gateway/src/routes/orgs.ts`), which checks the org seat, calls the same
pusher endpoint over the private network, then records ownership. The old proxy stayed open,
so a pro could write an event with no owner, which nothing repairs later.
- [x] Drop the proxy in `gateway/src/proxy.ts`. The pusher's `/validate-event` stays: `/api/publish`
      calls it.
- [x] Drop it from the kill switch (`server.ts`) and the conversation log (`logging.ts`).
- [x] Auth tests use `/api/push/ingest` for the role gate; a new test pins the old route at 404
      with nothing reaching the pusher. `docs/deploy.md` kill-switch list fixed.
- [x] Gateway: 119 tests, typecheck, lint green.
- [x] `make check` green (the pre-push hook runs it), then a second PR to `develop`: #217, merged
      2026-10-21.

## Phase 6: over-engineering cuts (branch `refactor/cleanup-phase-6`, one commit per service)
A whole-repo audit on 2026-10-21 found about 1,280 lines and 9 dependencies that could go. This
phase takes the cuts that change no behaviour, about 550 lines. The rest come after it, one by one.
- [x] Python `/readyz`: the readiness cache and `ready_check` in `shared/health.py`, the
      `verify_connectivity` it alone called, `/readyz` in `EXEMPT_PATHS`, their tests. Fly and
      compose probe only `/livez`; `/readyz` was for the k3s kubelet. Rides with the shared commit,
      call sites included, so every commit stays green.
- [x] Shared: one helper for the `neo4j_writer` venue clock; knobs nobody sets become constants
      (geocoder `timeout_s`, `max_km`, `UVICORN_BIN`, the `transcribe` defaults, `"/"` in
      `EXEMPT_PATHS`); `get_tracer` and `language_name` inlined; `_timezone_finder` becomes
      `functools.cache`; `neo4j` leaves shared's `pyproject.toml` (shared never imports it).
      Shared 253, retriever 401, pusher 95, search 161 green.
- [x] Retriever: the `neo4j_client.py` setup (bare driver call, one `isinstance` for dates);
      `api.py`'s one-caller wrappers; `census.py` reuses `genre_tree`'s `driver()`; `WEEKDAYS`,
      `_wanted_uids`, `setup_schema.setup()`, the status filter inside `_constraint_clauses`,
      `location_max_radius_km`, `cosine` through `math.sumprod`. 401 unit and 77 graph tests
      green; the five builders' Cypher is byte-identical before and after.
- [x] Pusher: one PATCH handler and one update helper for events, venues and artists; one walk
      model; one `_ask_json`; `write_event`'s `source` and `_write_once`; `PusherTurn.truncated`.
      95 tests green. The handler sits on three named paths, not `/{collection}/{uid}`: a
      catch-all answered 405 or 422 on other two-segment paths, where 404 is right.
- [x] Search: `preparse.MONTHS` in place of `_ITALIAN_MONTHS`; report and stats parameters no
      caller varies; one 404 and one 409 check for approve and dismiss; `SearchHit.score`;
      `QUERY_TEMPLATES[4]`, which can never run. 160 tests green (the `italian_month_year` test
      went with it; its check moved into the Italian-queries test). A before-and-after snapshot
      of every Tavily body, store call, report row and route answer is byte-identical.
- [x] Gateway: `/readyz`; the `x-login-upsell` header and the CORS exposure of it and of
      `x-ratelimit-*`; supabaseAdmin `patch` and `del` ask for `return=minimal`. 118 tests green
      (the one `/readyz` test went); `e2e-live.mjs` lost its two upsell checks.
- [x] Frontend: `formatWhen`, `LiveAccent`, the twice-written lookups in `organizations.ts`, one
      admin date formatter, the EventMap leftovers (MapView `still`/`label`, `map.of`), the org
      label maps built once, `ApiError.loginUpsell`, `sse.ts` reads `SSE_EVENTS` (the CLAUDE.md
      protocol rule), 8 admin strings and 4 Tailwind tokens nothing uses, `lib/edge.ts` and
      `lib/splitList.ts` moved into their one caller; `clsx` and `eslint-plugin-react-refresh` go.
      302 tests, typecheck, lint (12 warnings fewer) and build green.
- [x] `.pre-commit-config.yaml`: `detect-private-key` goes; detect-secrets runs
      `PrivateKeyDetector` (`.secrets.baseline`).
- [x] Supabase: `20261021000032_drop_quotas.sql` drops `role_quotas` and `user_quotas` (nothing
      reads them; the limits come from `RATE_LIMIT_*`). Applied cleanly after migration 5 on a
      throwaway Postgres; sqlfluff green.
- [x] Owner applies it: `npx supabase db push` (2026-10-23).
- [x] Unit suites green per service; `make check` green (the pre-push hook runs it), then the PR:
      #219, merged 2026-10-23. #218 reached `develop` first and also changes three gateway files;
      a trial merge kept the gateway's typecheck, lint and 119 tests green.

### After phase 6, one by one (each changes behaviour or needs a run)
- Done 2026-12-09, with Stage 2 of `repo-structure.md` (owner's OK that day): `e2e-live.mjs`, its
  npm script, the `/api/push/health` proxy kept for it and that proxy's one test (-335). Nothing
  else called the route. The gateway has no `scripts/` folder now.
- `GET /api/claims` (~-100): `pro-account.md`'s "later" list names it.
- `get_schema` to `STATIC_SCHEMA` (~-95) and `flexible_rows_to_cards` (~-60): run the Cypher evals.
  Superseded 2026-12-17: both go with the model-written Cypher path (`done/retrieval-accuracy.md`;
  owner, `agentic-architecture.md` session 1).
- Done 2026-12-15 (owner's OK that day): the compose override's three idle dev shells, with the
  gateway's relaxed wait and their three venv volumes (-93). Nothing had used them since
  2026-10-14. `make up-dev` now runs `docker-compose.yml`'s production stand-in plus Phoenix, and
  `make search-up` dropped its `-f`.
- `Chat.tsx` `send()`, pro voice through `transcribe()`, `<details>` toggles (~-31).
- `dompurify`, `pytest-timeout`, `ENABLE_MODERATION`, the search reports' `city` filter, the
  prompt-version constants nothing records, `*_NEO4J_MAX_POOL_SIZE`.
- `search_sources.mean_score`: nothing reads or writes it (it stays 0); dropping it is a migration.
- loguru to stdlib `logging` in three services (about 29 files, +20 lines, -3 deps).

## Not doing (looked, kept)
- `services/search/evals/inkclub_dates/`: `inkclub-music-rule.md` (blocked) still reads it.
- `services/search/flows/`: `scheduler.md` still plans to run it.
- npm and Python dependencies: the 2026-10-20 survey found a use for each; the 2026-10-21 audit
  found three it missed (phase 6).
- Exports used only in their own file, and shared `__init__` re-exports: cosmetic.
- The Supabase REST helpers copied four times (`_url`, `_headers`) and `_embed_texts` twice: worth
  moving into `shared` one day, but that is a refactor, not a cleanup.
- Brand-pack PNG variants in `docs/design/assets/`: the brand kit, kept.
- The root's tool files, checked one by one on 2026-12-15 (owner's question): `.pre-commit-config.yaml`,
  `.secrets.baseline`, `.sqlfluff`, `.cz.toml`, `CHANGELOG.md`, `.gitattributes`, `.mcp.json`, the
  compose files, `deploy/fly/` and `supabase/` are each used, where the layout spec puts them.
  `.agents/skills/` is OpenSpec's own copy of its skills, which `openspec update` reads.

## Decisions
- Owner, 2026-10-20: step `foundation`. Delete the eval explainers and the `explain-doc` skill,
  `docs/references.md`, the portfolio banner and `docs/2609.24972v3.pdf`. Keep `docs/plans/done/`
  and `backfill_group.py`. Drop the 6 unmerged branches and the stash.
- Phases 3 and 4 share one branch and one PR, one commit each: both are deletions with no
  behaviour change, so a second PR would only add a second review of the same kind.
- Owner, 2026-10-20: the direct write route closes inside this plan and this PR (phase 5),
  not in a plan of its own. `.history/` stays.
- 2026-10-21: #216 merged phases 3 and 4 before the phase 5 commit existed, so phase 5 reaches
  `develop` in a second PR from the same branch.
- Owner, 2026-10-21: phase 6 takes the audit's cuts that change no behaviour, one commit per
  service, on a new branch (#217's is gone). The rest follow one by one.
- 2026-10-21: loguru waits with the one-by-one list. It touches 29 files and adds lines, which is
  a migration, not a cleanup commit.
- 2026-10-21: the writer's dedup probe and venue geocode fallback stay twins. As helpers they
  added 14 lines (a 7-parameter helper that appends to the caller's warnings, a Cypher query
  pieced together from strings); only the venue-clock rule became one helper.
- 2026-10-21: the pro page's event rows now print dates the way the event cards do, through
  `formatDay` + `formatTime`. English moves to the 24-hour clock ("Sun 15 Nov, 21:00", was
  "Sun, Nov 15, 09:00 PM"); the other languages lose a comma or an abbreviation dot.
- 2026-10-21: `LiveAccent` went although `frontend-tweaks.md` records the wrapper as the owner's
  call (2026-10-07): the phase 6 list named it and the owner approved the list. The rendered class
  is unchanged; restoring it means reverting the LiveAccent and Mark files of the frontend commit.
- Owner, 2026-12-15: the compose override's idle shells go (option B of two). Nothing used them,
  `make up-dev` started a gateway with nothing behind it, and it swapped a running search for an
  idle shell. The real stack it starts now reads the root `.env`, so a publish through it writes
  to production, as the natively run stack already does.
- Owner, 2026-12-15: the Playwright tool's output is kept, in `.mcps/playwright/`, on this machine
  only: a local-scope copy of the tool's server with `--output-dir`, `.mcps/` in
  `.git/info/exclude`, and its reads denied in `.claude/settings.local.json`. The tracked
  `.playwright-mcp/` rules stay for the default setup (a worktree, another machine).
