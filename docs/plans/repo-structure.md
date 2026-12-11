---
status: active
step: foundation
next: Stage 6 (wrap-up) in a fresh session on chore/structure-6-wrapup
---
# Repository structure

Bring the repository in line with `openspec/specs/repo-structure/spec.md`, one stage at a time. Each stage is done in its own session, on its own branch, and is merged before the next one starts.

The file lists below were written from file names only. They are starting guesses. In every stage the code decides where a file belongs, and the mapping is approved before anything moves.

## Status

| Stage | Scope | Status | Branch | Notes |
|---|---|---|---|---|
| 0 | Setup and verification | done | `chore/structure-0-setup` | Checked, answered and synced on 2026-12-08. Merged (PR #323) |
| 1 | Top-level housekeeping, `design/` and `assets/` | done | `chore/structure-1-housekeeping` | Done on 2026-12-09. Merged (PR #324) |
| 2 | Gateway | done | `chore/structure-2-gateway` | Done on 2026-12-09. Merged (PR #325) |
| 3 | Retriever | done | `chore/structure-3-retriever` | Done on 2026-12-10. Merged (PR #327). Three follow-ups on `chore/structure-3-followups` |
| 4 | Frontend | done | `chore/structure-4-frontend` | Done on 2026-12-11. Merged (PR #329). Four follow-ups on `chore/structure-4-followups` |
| 5 | Search | done | `chore/structure-5-search` | Done on 2026-12-11. Merged (PR #334), and so are its three follow-ups (PR #335, PR #336). The wider ruff rules are not taken (owner, 2026-12-12) |
| 6 | Wrap-up | todo | `chore/structure-6-wrapup` | |

Order: smallest and safest first. Search is last because it needs decisions, not only moves.

## Stage 0: Setup and verification

No code moves in this stage. It starts only after Step 0 of `docs/plans/specs.md` is done, because that step sets up OpenSpec and puts the layout spec at `openspec/specs/repo-structure/spec.md`.

- [x] 1. Move this file from the repository root to `docs/plans/repo-structure.md`.
- [x] 2. Read the `roadmap` skill, the two plan hooks and one recent plan. Reshape this file to the project's plan format without losing content, and register it wherever the workflow requires (for example `docs/ROADMAP.md`).
- [x] 3. Read `docs/plans/repo-cleanup.md`. Report any overlap or conflict with this plan and propose how to reconcile them.
- [x] 4. Verify `openspec/specs/repo-structure/spec.md` against the code. Check at least:
   - the role of each component
   - that no service imports another service
   - the claim that each Python service has a single entry point (`pipeline.py`, `graph.py`)
   - that the gateway never calls a model
   - how the wire protocol files and the parity test actually work, and whether the frontend uses `services/shared/ts/protocol.ts`
   - the Docker build context of each service and what that means for moves
- [x] 5. Correct the spec where it is wrong and list each correction for me. Keep it valid OpenSpec format and validate it with the CLI.
   - [x] Proposed as the OpenSpec change `repo-structure` (a proposal and five requirement deltas). `openspec validate --all --strict` passes.
   - [x] The owner approved on 2026-12-08 and added two rewordings (seven deltas, one a rename). The change is synced into the spec, with the overview edits the proposal lists. Both validate in strict mode. The change stays open.
- [x] 6. Record the baseline: every test, lint and build command per component, and whether it passes today.
   - [x] Unit suites, typecheck, lint, builds, the hooks, the compose config.
   - [x] The graph tier and the four image builds, run later on 2026-12-08 with Docker Desktop on.

Done when: the plan is registered, the corrections to the spec are approved, and the baseline is written into this plan.

### Stage 0 results (2026-12-08, against `ae08137`)

#### Baseline

The suites ran as the Makefile runs them, minus the `uv sync`.

| Component | Command | Result |
|---|---|---|
| shared | `make test-shared` | 270 passed |
| retriever | `make test-retriever` | 494 passed, 75 skipped (the graph tier, no container), 179 deselected |
| retriever, graph tier | `make check-graph` | 78 passed, 670 deselected |
| pusher | `make test-pusher` | 107 passed, 8 deselected |
| search | `make test-search` | 500 passed, 1 failed; 501 passed with the fix below |
| gateway | `npm run typecheck`, `lint`, `build`, `npm test` | all pass; 11 test files, 148 tests |
| frontend | `npm run lint`, `npm run build` (runs the typecheck), `npm test` | all pass, one lint warning (`EventForm.tsx:184`); 51 test files, 390 tests |
| whole tree | `pre-commit run --all-files` | red, on the owner's staged files only (below) |
| compose | `docker compose config -q`, with and without the override | pass |
| images | `docker compose -f docker-compose.yml build` | pass: gateway, retriever, pusher and search all build |

Three things made `make check`, and so every push from this checkout, red at the start of Stage 0. All three are dealt with: the test is fixed on its own branch, and the owner's files left the index on 2026-12-08 (answer 7 below).

- `tests/test_pipeline_agendas.py::TestReadAgendas::test_api_202_then_the_job_closes` in search. Its fixture night is 28 Nov and the route passes no clock, so it went red on 2026-11-29. Fixed as a micro change: the test pins the reader's clock.
- `check-added-large-files`: three staged files of the owner are over 500 KB. `assets/brand/laiive_UI_light_theme.html` (2,683 KB), `design/laiive-ui/04-acid-genre-palette.png` (813 KB), `assets/brand/laiive-color-palette.png` (793 KB).
- `detect-secrets`: line 572 of the same staged HTML reads as a base64 secret.

Every other hook passes. The hook run skipped `end-of-file-fixer` and `trailing-whitespace`: they rewrite files, and the owner's staged files are in the tree.

#### What holds

- No service imports another, `shared` imports no service, and the gateway imports nothing from Python or from `shared`. The three services all name their package `agent`, so an import across services can only happen by running a script inside another service's folder. One file does that: `services/search/scripts/spike_baseline.py` imports the pusher's `agent.converters` (Stage 5 decides the spikes).
- The gateway never calls a model. Its manifest has no provider SDK and `/api/transcribe` is proxied to the retriever.
- `shared` is a library: no Dockerfile, no Fly config.
- The frontend reads `services/shared/ts/protocol.ts` through the `@shared` alias (`vite.config.ts`, `tsconfig.app.json`); 29 files import it. The gateway does not.
- The parity test is in the gate (`make test-shared`).
- Docker: the build context is `services/` for all four images. A Python image copies `shared/` and the whole service folder and starts `agent.api:app` through `laiive_shared.serve`. The gateway image copies `package*.json`, `tsconfig.json` and `src/`. So a move inside a service touches no Dockerfile while `agent/api.py` keeps its place and the gateway's code stays under `src/`. The compose override mounts each service folder whole.
- The frontend build reads two folders outside `frontend/`: `services/shared/ts` and `assets/brand` (the `@brand` alias, for `icons.svg` only).
- The harness is at the root only. The root `CLAUDE.md` has 104 lines. `.mcp.json` holds no key. The large-file limit is 500 KB with three exclusions. `contracts/`, `packages/`, `infra/` and a top-level `tests/` do not exist. Every service that calls a model has an `evals/` folder.

#### Where the spec was wrong (corrected through the change `repo-structure`, synced 2026-12-08)

1. **Entry point.** `graph.py` is not an entry point. In the pusher and in search it is the graph access: it owns the clients and hands writes to the shared writer. The pusher's handlers call `conversation.process_turn`, the converters and `graph` directly. Search's call `discovery`, `graph`, `learning`, `reports`, `stats` and mount the router of `agent/pipeline/api.py`. Only the retriever's chat turn has one entry (`Pipeline`), and its `api.py` also imports seven names from `executor.py` for the lookup routes (`/events`, `/venues`, `/artists`).
2. **Model calls.** `shared` holds four model calls, each used by two services and each taking its client from the caller: `flyer.py` (pusher, search), `speech.py` (pusher, retriever), `language.py` (pusher, retriever), `genres.py` (retriever, search). `shared` builds no client.
3. **Wire protocol.** The Python side is three modules: `protocol.py`, `cards.py`, `checks.py`. The test compares field names only, for 17 models, plus the event names.
4. **Fly configs.** `deploy/fly/` holds `gateway.toml`, `pusher.toml`, `retriever.toml`, `redis.toml` (a stock image) and `set-secrets.sh`.
5. **Scripts.** "Every service" reads as including the gateway, whose scripts sit in `services/gateway/scripts/`.
6. **Overview.** The tree misses `.github/` (the pull request template only), `supabase/tests/` and the tool config files. Five component roles are short of what the code does. The proposal lists each edit.

#### Not wrong, but no stage covers it

- **Token files.** Nothing reads them. `frontend/src/index.css` and `tailwind.config.ts` carry their own copy and name the brand files in comments. Of the 45 names in `brand-tokens.css`, 36 are in `index.css` and 31 carry an equal value; of the 58 in `laiive-theme-tokens.css`, 40 and 34. Moving the files to `design/` does not make "Token files are source files" true.
- **The icon sprite.** `icons.svg` is the one file the build reads from `assets/brand/`, so it must leave `assets/`. `design/` is for rules and tokens.
- **Protocol coverage.** Eight interfaces in `protocol.ts` have no Python model, so nothing checks them: `FieldRead`, `FieldDecision`, `ReviewDedup`, `ReviewItem`, `DiscoveryRun`, `ProviderMonth`, `SourceChannel`, `DiscoverySource`.
- **Search's tests.** 25 test files, over the twenty-file rule, and none driven by `evals/datasets/`. The rule asks for `support/`, `unit/` and `cases/`; Stage 5 proposes `tests/pipeline/`.
- **The retriever's output folders.** Generated files go to `evals/runs/`, `evals/bench/` and `evals/optimizer/`, each git-ignored by its own `.gitignore`. None is called `results/`.
- **Run-time calls back to the gateway.** The search flows call the gateway's admin API, and the retriever and pusher post traces to it. The dependency rule's scenario covers imports only; the `architecture` spec settles the wording.
- **`DEPLOY.md`.** Stage 1's default is to leave it at the root. That breaks "How-to documents live in docs", so leaving it needs a decision record.

#### Overlap with `repo-cleanup.md`

No conflict. That plan deletes, this one moves, and both are in `foundation`. Its "after phase 6" list touches files the stages move, so each item goes first in the stage of its component, to avoid moving a file and then deleting it:

- `services/gateway/scripts/e2e-live.mjs`, its npm script and the `/api/push/health` proxy: before Stage 2. With it gone the gateway has no `scripts/` folder, and the spec's gateway tree lists one.
- The compose override's three idle dev shells: with Stage 1, which edits the compose files for the `.env.example` rename.
- `Chat.tsx` `send()` and `dompurify`: before or after Stage 4, never during it.
- loguru to stdlib logging (29 files in three services): after stages 3 and 5, so its diff does not cross the moves.

Three more links:

- It keeps `services/search/evals/inkclub_dates/`, which `inkclub-music-rule.md` (blocked) reads. Stage 5 moves that study's generated files into `results/`, so it updates the paths in that plan in the same commit.
- Its open item (unset `LANGFUSE_*`, then drop the Decisions line in `CLAUDE.md`) touches the file Stage 6 slims.
- Its note on the Supabase REST helpers copied four times stays there. It is a refactor, not a move.

Wider than that plan: thirteen other plans are active, several on the frontend and on search. A stage that moves a component's files runs when no branch is open on that component.

#### The owner's answers (2026-12-08)

1. The roadmap step: `foundation`, like `specs.md` and `repo-cleanup.md`. Assumed, not asked again.
2. The five deltas: approved as written. The entry-point rule narrows to the retriever's chat turn, a model call two services need may live in `shared` with the caller's client, and the Fly rule covers Redis and the secrets script.
3. Overview edits: listed in the proposal and applied by hand at sync. `openspec/README.md` says so ("How the two stay in step", point 4).
4. The token files: the rule stays as the target. A plan of its own wires the app; Stage 1 only moves the files.
5. Search's tests: the rule is reworded. A service whose tests are all of one kind groups them by area, such as `tests/pipeline/`.
6. The retriever's output folders: `runs/`, `bench/` and `optimizer/` keep their names. The rule is renamed "Generated output has its own folder".
7. The staged brand files: all eleven are out of the index and untouched on disk, until Stage 1 maps them.

### Decisions (Stage 0, 2026-12-08)

- The corrections go through the OpenSpec change `repo-structure`, not a direct edit. The spec was committed on 2026-12-07, its own rule sends a correction to a committed spec through a change, and Stage 6 checks that every change to it did. The change stays open until this plan is done and collects the deltas of later stages.
- The plan is registered by its front matter: the session-start hook and `/roadmap` read it. The Status section of `docs/ROADMAP.md` is generated, so the owner runs `/roadmap`.
- The branch is cut from `docs/specs-0-setup`, which is not pushed, because the layout spec exists only there.
- The red search test is fixed as a micro change on its own branch from `develop`, `fix/search-agendas-test-clock`, first, because the gate needs it.
- Answers 5 and 6 became two more deltas in the same change, so every rule the owner reworded went through it. "Generated output goes in results" is renamed, because the old name would contradict its new text.
- The gate's whitespace hooks had rewritten the owner's `assets/brand/laiive_UI_light_theme.html` in the working tree (two lines). It was restored from the index before the file was unstaged, so the copy on disk is the owner's.
- A plan for wiring the app to the token files is a follow-up (see the end of this file). It is not written yet: the owner names its roadmap step first.

## Stage 1: Top-level housekeeping

- [x] 1. Rename `.example.env` to `.env.example`. Update every reference, including ignore rules, compose files, the Makefile, scripts and docs.
- [x] 2. Rename `services/gateway/test/` to `services/gateway/tests/`. Update the test runner, TypeScript and lint configs and the package scripts.
- [x] 3. Ask me whether `DEPLOY.md` should move to `docs/deploy.md`. Default: leave it.
- [x] 4. Separate design text from reference media:
   - Find everything that reads files under `assets/brand/`: frontend imports and build config, scripts, docs, `CLAUDE.md`, skills.
   - Propose a mapping for every file now in `assets/` and `design/`. Text that defines the brand or the interface (rules, token files) goes to `design/`. Images, mockups, theme previews, screenshots and videos go to `assets/brand/` or `assets/ui/`. Wait for my approval.
   - List every file over the pre-commit large-file limit (500 KB today), including ones I have excluded locally, and ask me for each one whether to compress it, track it with Git LFS, or keep it out of the repository.
   - Move the files, update every reference, and add a short `design/README.md`.

Done when: the gateway tests and a full compose config check pass as in the baseline, and the frontend type check, tests and production build pass with the tokens in their new place.

Found in Stage 0:

- `frontend/.env.example` already has the target name.
- The readers of `assets/brand/`: the `@brand` alias in `frontend/vite.config.ts` (used by `IconSprite.tsx` for `icons.svg`), comments in `index.css`, `tailwind.config.ts`, `Icon.tsx` and `lib/genreFamily.ts`, the root `README.md` and `assets/brand/README.md`.
- The three files over the limit are named under "Baseline". The HTML also needs a line in `.secrets.baseline` or a mark.
- `frontend/public/brand/` holds the app's own copies of four marks.

### Stage 1 results (2026-12-09)

#### The owner's answers

1. `DEPLOY.md` moves to `docs/deploy.md`. "How-to documents live in docs" now holds, with no exception.
2. The mapping, first answer: all media to `assets/brand/` and the design text to `docs/specs/design/`, to be revisited. Replaced the same day by answer 6.
3. The icon sprite goes into the frontend, beside its only reader.
4. The August handoff note `assets/brand/README.md` is replaced by a short README beside the design text and deleted.
5. The three files over 500 KB stay out of the repository: `laiive_UI_light_theme.html`, `laiive-color-palette.png`, `04-acid-genre-palette.png`.
6. The layout of `docs/` and `openspec/` is the one in the owner's document "Repository Layout: Docs, Specs and Changes" (2026-12-09). Only those two folders of its tree apply; the rest of the tree is a placeholder. The design sources are `docs/design/` with `brand.md`, `ux.md`, the tokens and `assets/`. Specs are one folder per domain, flat.
7. Plans, the roadmap and the how-to documents stay in `docs/`, and a change stays `proposal.md` plus spec deltas. The document's tree does not list them; 82 files name `docs/plans`, some of them merged migrations.
8. The tokens: the two CSS files move as they are. One `tokens.json` in DTCG format is the target, written in the plan that wires the app, from the values the app uses.
9. The UI spec becomes `ux.md`, unchanged; user flows are added to it later. `docs/prd.md` is not created here: step 1 of `docs/plans/specs.md` writes it.
10. The rules for how the repository grows stay, in one place: the OpenSpec layout spec, readable and as simple as possible. The root draft goes. Two cuts are approved: merge four pairs of rules, and say "checked in review" once.

#### What moved

| From | To |
|---|---|
| `.example.env` | `.env.example` |
| `services/gateway/test/` | `services/gateway/tests/` |
| `DEPLOY.md` | `docs/deploy.md` |
| `assets/brand/brand-rules.md` | `docs/design/brand.md` |
| `design/laiive-ui/laiive-ui-spec.md` | `docs/design/ux.md` |
| `assets/brand/brand-tokens.css`, `laiive-theme-tokens.css` | `docs/design/` |
| `assets/brand/icons.svg` | `frontend/src/components/icons.svg` |
| `assets/brand/*` (marks, app icons, OG ground, sheets, mockups) | `docs/design/assets/` |
| `design/laiive-ui/01` to `04` `*.png` | `docs/design/assets/` |
| `assets/*.mp4` (git-ignored) | `docs/design/assets/` (git-ignored) |
| `assets/brand/README.md` | deleted; what still held is in `docs/design/README.md` |
| `openspec/specs/system/repo-structure/` | `openspec/specs/repo-structure/` |
| `openspec/changes/repo-structure/specs/system/repo-structure/` | `openspec/changes/repo-structure/specs/repo-structure/` |

The owner's seven images under the limit and the UI spec are committed in their new place. The top-level `assets/` and `design/` no longer exist. The first sort (answer 2) was committed and then moved again, so the branch holds both steps.

#### Checks

| Component | Result |
|---|---|
| gateway | typecheck, lint and build pass; 11 test files, 148 tests |
| frontend | lint (the one known warning), build with its typecheck, 51 test files, 390 tests |
| compose | `docker compose config -q` passes with and without the override |

All equal to the Stage 0 baseline.

#### Decisions

- Nothing but the test runner named the gateway's test folder: `tsc` reads `src/` only, eslint globs the whole service and the image copies `src/`. The one config change is the include glob in `vitest.config.ts`.
- No ignore rule, compose file or Makefile line named `.example.env`, so none changed. The compose override's three idle dev shells stay with `repo-cleanup.md`: this stage edited no compose service.
- With the sprite inside `frontend/`, the `@brand` alias and its entry in Vite's allow-list are deleted. The build now reads one folder outside `frontend/`, `services/shared/ts`, plus the retriever's `evals/` for the failure-mode names. "Assets hold media only" holds: nothing in the build reads the media folder.
- The large files and the source videos are git-ignored by name in `docs/design/assets/`, so no size exclusion and no secrets-baseline entry were added. `ux.md` says its fourth image is not in the repository.
- The layout spec follows the owner's document through the change `repo-structure`: four requirements name `docs/design/` and `docs/design/assets/` (deltas), and the trees, open questions and sources are edited by hand, as the proposal lists. Both validate in strict mode. `openspec/README.md`, `openspec/config.yaml` and `docs/plans/specs.md` use the flat spec names and point at `docs/prd.md` and `docs/design/`.
- "Token files are source files" is still not met: nothing reads the token files, and `tokens.json` does not exist. Stage 6 marks it `deferred`.
- Not taken from the owner's document: `design.md` and `tasks.md` in a change (the plan holds the steps), the `rules` block in `config.yaml` (its example rules name a `tokens.json` that does not exist yet), and `docs/prd.md` (not written yet).
- Comments in the frontend and lines in open plans that named `brand-rules.md` now say `brand.md`. Finished plans keep the old paths: they are history.
- The layout spec is the one rulebook (owner, 2026-12-09): it keeps the rules for how the repository grows, readable and as simple as the format allows. The owner's first draft at the root, `repo-structure.md`, staged and never committed, is deleted; it said the same rules in an older state.
- The spec is shorter and reads top-down (owner, 2026-12-09). The overview is for people: each tree is followed by the names of its rules. Four pairs of rules that said one thing in two are merged, so 45 rules are 41, with no change of meaning. The line "Enforced by: review only" is gone from 39 rules and said once in the overview. 576 lines are 539. Stage 6 goes through 41 rules.
- Both cuts change text the owner approved on 2026-12-07 (one rule per requirement, every rule naming its enforcement), so they went through the change: its delta file restates 40 of the 41 requirements and removes four, each with its reason. `openspec/README.md` rule 4 and its template follow.

## Stage 2: Gateway

Target:

```text
services/gateway/src/
├── index.ts  server.ts  proxy.ts  config.ts  types.ts
├── auth.ts  logging.ts  supabaseAdmin.ts
└── routes/        # guess: admin, orgs, edits, feedback, traces, welcome
```

- [x] 1. Classify each module by what it exports. A module that defines route handlers goes to `routes/`. A module that mixes routes and plumbing stays where it is and is listed as a follow-up.
- [x] 2. Create `middleware/` or `lib/` only if there are three modules of that kind.
- [x] 3. Write `services/gateway/CLAUDE.md`.

Done when: gateway tests, lint, type check and Docker build match the baseline.

Found in Stage 0: the six guessed modules are the ones that define handlers. `proxy.ts` registers the proxied groups and `server.ts` has `/healthz`; both stay.

### Stage 2 results (2026-12-09)

#### The owner's answers

1. The mapping is approved as proposed: the six modules that define handlers go to `src/routes/`, the other eight stay at the top of `src/`.
2. The `repo-cleanup.md` item goes first: `e2e-live.mjs`, its npm script, the `/api/push/health` proxy and that proxy's one test are deleted.

#### What moved

| From | To |
|---|---|
| `services/gateway/src/admin.ts`, `orgs.ts`, `edits.ts`, `feedback.ts`, `traces.ts`, `welcome.ts` | `services/gateway/src/routes/` |
| `services/gateway/scripts/e2e-live.mjs` | deleted; the gateway has no `scripts/` folder |

#### Checks

| Check | Result |
|---|---|
| typecheck, lint, build | pass |
| tests | 11 test files, 147 tests: the baseline's 148 minus the deleted health-proxy test |
| image | `docker compose -f docker-compose.yml build gateway` passes; the image holds `dist/routes/` with the six modules |
| dev server | `npm run dev` starts from `services/gateway` and answers `/healthz` |

#### Decisions

- Classified by exports. Each of the six exports one `registerX` that defines handlers; `traces.ts` also exports its path, `TRACES_PATH`. None mixes routes with plumbing, so none stayed behind. `proxy.ts` (the proxied groups and the session id check) and `server.ts` (`/healthz` and the hooks) stay, as Stage 0 found.
- No `middleware/` and no `lib/`. Two modules are hooks (`auth.ts`, `logging.ts`) and one is a client (`supabaseAdmin.ts`): under three of each kind.
- No config changed. `tsc` reads `src/` whole, vitest reads `tests/`, eslint globs the service and the image copies `src/`. The edits are the import paths in the six files, in `server.ts`, `auth.ts` and `tests/traces.test.ts`, and the comments that named a moved file.
- Outside the gateway, one comment in `frontend/src/api/organizations.ts` and one line each in two open plans now name `routes/`. The merged migration `20261016000030_media_bucket.sql` keeps the old path in its comment: a migration is history.
- The layout spec: no requirement changed. Its gateway tree lost `scripts/`, by hand, as the change's proposal lists. "Scripts live in agent/scripts" still says where a gateway script goes when there is one.
- `services/gateway/CLAUDE.md` is 36 lines. Every command in it was run from that folder on 2026-12-09.

#### Follow-ups (not done here)

- `auth.ts` imports `TRACES_PATH` from `routes/traces.ts`: the one place plumbing reads a route module. Moving the constant to `config.ts` ends it. The owner chose to list it, not fix it (2026-12-09).
- `routes/orgs.ts` is 922 lines and holds five route groups (claims, invitations, the name match, join requests, publish), against "one module per route group". Splitting it is a refactor, not a move. The tests are already split that way.

## Stage 3: Retriever

Target:

```text
services/retriever/agent/
├── api.py
├── pipeline.py
├── eval_records.py
├── stages/        # guess: classifier, clarifier, resolver, router, executor, composer
├── tools/  clients/  utils/
└── scripts/
    ├── ops/       # guess: backfill_*, census, setup_schema, genre_tree
    └── evals/     # guess: eval_runs, model_bench, optimize_*, feedback, traces

services/retriever/tests/
├── conftest.py
├── support/       # guess: bench_plugin, eval_runs, graph_fixture, manifest
├── unit/
└── cases/         # tests that load from evals/datasets/
```

- [x] 1. Confirm which modules are steps run by `pipeline.py`. Only those go to `stages/`.
- [x] 2. Scripts change their module path. Update every place that runs them: the Makefile, skills, hooks, READMEs, docs outside `docs/plans/done/`, compose files and Fly configs.
- [x] 3. Classify each test by reading it: it belongs in `cases/` if it loads from `evals/datasets/`, otherwise in `unit/`.
- [x] 4. Keep pytest discovery, the plugin registration and `conftest.py` working. Check the test count before and after is identical.
- [x] 5. Update the `verify-retriever` skill if its commands or paths changed.
- [x] 6. Write `services/retriever/CLAUDE.md`.

Done when: the same number of tests are collected and the same ones pass, lint passes, the Docker build passes, and each moved script still starts (`--help` or an import check).

Found in Stage 0:

- `executor.py` is a step and also what `api.py` reads the lookups from (seven imports).
- `tests/eval_runs.py` and `agent/scripts/eval_runs.py` share a name. Moved as guessed, they still do, which breaks "No near-duplicate module names".
- `evals/freeze_embeddings.py` is a command-line script outside `agent/scripts/`. The pre-commit config, a test's skip message and the evals README name its path.
- `agent/scripts/genre_tree.json` is data beside the scripts.
- 34 test files and five support modules.

### Stage 3 results (2026-12-10)

#### The owner's answers

1. The mapping is approved as proposed: six step modules to `agent/stages/`, the scripts split into `ops/` and `evals/`, the tests into `support/`, `unit/` and `cases/`.
2. `agent/scripts/backfill_experiments.py` and its test are deleted. The script ran once in November and read old commits at fixed file paths, so the move would have broken it for those commits without an error.
3. The name shared by a test helper and a script is ended by renaming the helper: `tests/eval_runs.py` becomes `tests/support/eval_collector.py`. The script keeps `eval_runs`.
4. `evals/freeze_embeddings.py` moves to `agent/scripts/evals/`.

#### What moved

| From | To |
|---|---|
| `agent/classifier.py`, `clarifier.py`, `resolver.py`, `router.py`, `executor.py`, `composer.py` | `agent/stages/` |
| `agent/scripts/backfill_genres.py`, `backfill_group.py`, `census.py`, `setup_schema.py`, `genre_tree.py`, `genre_tree.json` | `agent/scripts/ops/` |
| `agent/scripts/eval_runs.py`, `model_bench.py`, `optimize_classifier.py`, `optimize_turns.py`, `feedback.py`, `traces.py` | `agent/scripts/evals/` |
| `evals/freeze_embeddings.py` | `agent/scripts/evals/freeze_embeddings.py` |
| `agent/scripts/backfill_experiments.py`, `tests/test_backfill_experiments.py` | deleted |
| `tests/bench_plugin.py`, `graph_fixture.py`, `manifest.py` | `tests/support/` |
| `tests/eval_runs.py` | `tests/support/eval_collector.py` |
| The eight `tests/test_*_cases.py` files, `test_graph_shape.py`, `test_checks.py` | `tests/cases/` |
| The other 23 `tests/test_*.py` files | `tests/unit/` |

`api.py`, `pipeline.py`, `eval_records.py`, `tools/`, `clients/`, `utils/` and `tests/conftest.py` stay where they were.

#### Checks

Baseline taken on 2026-12-10 at `0e40c03`, before the first move.

| Check | Before | After |
|---|---|---|
| tests collected | 748 | 743: the five tests of the deleted file |
| unit suite (`-m "not integration"`) | 494 passed, 75 skipped | 489 passed, 75 skipped |
| graph tier (`make check-graph`) | 78 | 78 passed |
| test files | 34 | 33, the same test count in each |
| ruff, ruff-format, mypy (retriever and shared), the other hooks | pass | pass |
| image | builds | `docker compose -f docker-compose.yml build retriever` passes; `agent.api` imports inside it |
| scripts | | all twelve import; the six that take `--help` print it |
| dev server | | starts from `services/retriever` and answers `/livez` |
| eval manifest | | every dataset hash is the same as before; no prompt text changed |

#### Decisions

- The steps are the six modules `pipeline.py` imports and calls in a turn: classifier, resolver, clarifier, router, executor, composer. `tools/` (the query builder and the safety guard) are tools the turn uses, not steps, and stay. `api.py` still reads the lookups from `stages/executor.py`, which the spec allows for a route that is not a chat turn.
- `cases/` holds every test that reads `evals/datasets/`, directly or through the frozen graph, which is seeded from `datasets/retrieval/graph.json`. That puts `test_graph_shape.py` and `test_checks.py` there. `test_manifest.py` is in `unit/`: it tests one module, which reads the datasets itself.
- `make evals` and the model bench run the same files as before, named by their new paths. Nothing was folded into "the whole of `tests/cases/`", so what a run measures did not change.
- Product code changed in import lines and comments only. The edits outside them are path depths (`parents[1]` to `parents[2]` under `tests/*/`, `parents[2]` to `parents[3]` under `agent/scripts/*/`) and the helper's new name.
- One stale path is left on purpose: a `label_note` inside `datasets/classifier/test_cases.json` still says `tests/test_resolver_cases.py`. The cases of a dataset are hashed into the eval manifest, so fixing the note would mark a dataset change that did not happen. The notes outside the cases are updated; they are not hashed. `datasets/retrieval/embeddings.json` also keeps the old script path in its note until the next freeze rewrites the file.
- `genre_tree.json` moved with `genre_tree.py`, which reads and writes it beside itself. It is reviewed data, not generated output of an eval runner.
- No config changed: pytest finds the tests through `tests/__init__.py` and the three new package files, the image copies the whole folder, and neither compose nor the Fly config names a moved file. The permission pattern `*agent.scripts.*` in `.claude/settings.json` still matches.
- Outside the retriever, the Makefile (`traces`, `evals`, `bench`), two comments in the pre-commit config, three in the frontend, one in `shared`, two lines of the root `CLAUDE.md`, one of the root `README.md` and six open plans now name the new paths. Finished plans and merged migrations keep the old ones.
- The layout spec: no requirement changed, and no tree: the Python service shape already showed `stages/`, `scripts/ops/`, `scripts/evals/` and the three test folders.
- `services/retriever/CLAUDE.md` is 42 lines. Every command in it was run from that folder on 2026-12-10, the graph tier through `make check-graph`.
- The `verify-retriever` skill names the new folders. Its line on import errors said the app builds the schema and an `Orchestrator` at import. There is no `Orchestrator` and the app builds its pipeline on first use, so the line now says so.

#### Follow-ups done after the merge (owner, 2026-12-10, on `chore/structure-3-followups`)

- [x] The three helpers `agent/scripts/evals/optimize_turns.py` imported from a test module (`build_pipeline`, `play`, `judge`) are in `tests/support/turns.py`. The turns suite and the optimizer both import them from there, so no script imports a test file. The three functions are the same text as before. Not `evals/`: they need the frozen-graph helpers and the detector model, which live in `tests/support/`, and `evals/` would then depend on test code. Not `graph_fixture.py`: `conftest.py` imports it for every test, and it imports nothing from `agent` at the top on purpose.
- [x] The coverage command is gone from the `verify-retriever` skill. It needed `pytest-cov`, which the service does not install.
- [x] The empty folder `services/retriever/agent/prompts/` is deleted from the owner's disk. It was never in git.

Checks: 743 tests collected and 489 passed with 75 skipped, as before; ruff and mypy pass; `optimize_turns` starts; `play` and `judge` were run once against a stub pipeline, with no model call. The live turns suite was not run: it costs money.

#### Follow-ups (not done here)

- Two scripts are also library code: `tests/support/graph_fixture.py` imports `ops/setup_schema.py`, and `tests/support/eval_collector.py` reads `PRICES` from `evals/traces.py`. Stage 6 notes the same about the pusher.
- `ops/backfill_genres.py` and `ops/genre_tree.py` take no `--help`. `backfill_genres` with an unknown argument starts a dry run against the graph the `.env` names.
- `services/retriever/README.md` is an empty file. The service shape lists a README.
- The two old local branches that changed retriever files at their old paths were dropped on 2026-12-11 (see Stage 4): `docs/model-bench-done` and `fix/fires-group-aliases`. The one commit of the second was already in `develop` under another hash.
- Nothing offline tests `play` and `judge` in `tests/support/turns.py`: only the live turns suite and the optimizer run them.

## Stage 4: Frontend

Target:

```text
frontend/src/
├── App.tsx  main.tsx  env.ts  index.css
├── chat/        # guess: pages/Chat*, Composer, MicButton, MapView, EventCardView, ViewSwitch, audio/, api/chat
├── admin/       # existing folder + pages/Admin*, api/admin, api/console, api/review
├── pro/         # guess: pages/Pro*, Promote, ProOnboarding, ProBadge, ProWatermark, OrgIdentity, EventForm, api/organizations, api/ingest
├── auth/        # existing folder + pages/Auth*, Invite
├── account/     # guess: pages/Account, Saved, api/profile, api/savedEvents
├── components/  # shared only
├── api/         # shared only: client, sse, and anything used by two features
├── i18n/  lib/  hooks/  styles/  test/
```

- [x] 1. For every file, find which features import it. One feature: it moves into that feature. Two or more: it stays shared.
- [x] 2. A test moves with the file it tests.
- [x] 3. Report every import that would go from one feature folder into another, and propose which file becomes shared.
- [x] 4. Update path aliases and the include globs of the build, test, lint and style configs.
- [x] 5. Write `frontend/CLAUDE.md`.

Done when: the type check, lint, tests and production build match the baseline, with the same number of tests.

Found in Stage 0: `src/typeScale.test.ts` sits at the top of `src/` and tests `tailwind.config.ts`, so it has no file to sit beside. `src/test/` holds helpers only (`renderWith.tsx`, `setup.ts`).

### Stage 4 results (2026-12-11)

#### The owner's answers

1. The mapping is approved as proposed: 62 of the 152 files move, and 90 stay.
2. The four files in `auth/` that other features use leave it for shared folders: `AuthProvider.tsx` to `components/`, `supabase.ts` and `claimTarget.ts` to `lib/`, `becomePromoter.ts` to `api/`. No exception is written for `auth/`.
3. The three imports that would still cross from one feature into another are fixed now, with small edits, not listed for later.
4. The API calls of one feature sit in an `api/` sub-folder of that feature: `admin/api/` and `pro/api/`. No file is renamed.

#### What moved

All paths are under `frontend/src/`.

| From | To |
|---|---|
| `pages/Chat.tsx` and its six tests, `components/GenreChips.tsx` (and test), `MapView.tsx`, `ViewSwitch.tsx`, `lib/mapFeatures.ts` (and test) | `chat/` |
| `pages/AdminConsole.tsx`, `AdminQueue.tsx`, `AdminReport.tsx` (and test), `AdminReview.tsx` (and test) | `admin/` |
| `api/admin.ts`, `console.ts`, `review.ts` | `admin/api/` |
| `pages/ProOrg.tsx`, `ProPrint.tsx`, `ProSubmit.tsx`, `Promote.tsx` and their four tests, `components/ProOnboarding.tsx` (and test), `ProWatermark.tsx`, `OrgIdentity.tsx` (and test), `EventForm.tsx` (and test), `normalizeTicketUrl.test.ts` | `pro/` |
| `api/push.ts`, `media.ts` (and test), `lookup.ts` | `pro/api/` |
| `pages/Auth.tsx` (and test), `AuthCallback.tsx`, `Invite.tsx` (and test) | `auth/` |
| `pages/Account.tsx` (and test), `Saved.tsx` (and test), `components/AppearancePicker.tsx`, `i18n/useLanguagePreference.ts` | `account/` |
| `auth/AuthProvider.tsx`, `pages/NotFound.tsx` | `components/` |
| `auth/supabase.ts`, `auth/claimTarget.ts` | `lib/` |
| `auth/becomePromoter.ts` (and test) | `api/` |
| `audio/useRecorder.ts` (and test) | `hooks/` |
| `lib/contrast.ts` | `test/` |

`pages/` and `audio/` no longer exist. Four files are new, each cut out of an old one: `components/ui/Badge.tsx` and `components/ui/Panel.tsx` (from `admin/ui.tsx`), `lib/seatLabel.ts` (from the ProOrg page) and `chat/Chat.promote.test.tsx` (two tests from `Promote.test.tsx`).

#### Checks

Baseline taken on 2026-12-11 at `d761bba`, before the first move.

| Check | Before | After |
|---|---|---|
| typecheck (both projects) | pass | pass |
| lint | one warning, `EventForm.tsx:184` | the same warning, now in `pro/EventForm.tsx` |
| tests | 51 files, 390 tests | 52 files, 390 tests: the two chat tests have their own file |
| build | pass, 223 modules | pass, 226 modules: the three new source files. The CSS output is the same, byte for byte |
| imports that cross from one feature into another | 4 with the files in their new place | 0 |
| quoted paths that name no file, `vi.mock` paths included | 0 | 0 |
| dev server | | `npm run dev` starts on 8081 and serves the moved modules |
| `openspec validate --all --strict` | | pass |

#### Decisions

- A feature is what its pages reach. A file that the pages of one feature reach, directly or through other files, went to that feature. A file reached from two stayed shared. `App.tsx` and `main.tsx` are not a feature: they mount every page, and `App.tsx` is the one file that imports from all five.
- The code disagreed with several guesses of the target above. `Composer`, `MicButton` and `Markdown` are shared: the promoter's submit page uses them. `EventCardView` is shared: the saved page uses it. The recorder is shared through `MicButton`, so `audio/` became `hooks/useRecorder.ts`. `ProBadge` stays in `components/`: the sign-in page uses it. Five API files stay in `api/`: `chat.ts` and `ingest.ts` (the promoter pages read the `ChatMessage` type and `ingestFile`), `organizations.ts` (the account page, the invitation page and the user menu read it), `profile.ts` (the chat and the user menu read it) and `savedEvents.ts` (the chat and the shared header read it).
- `lib/contrast.ts` is in `test/`: only three tests import it. `NotFound.tsx` is in `components/`: only `App.tsx` reads it, like `IconSprite.tsx`.
- `seatLabel` is in `lib/seatLabel.ts`, not in `api/organizations.ts` as the proposal said. Two tests replace that whole module with a stub, so the function would be missing in them. In `lib/` it imports types only and no test needs a change.
- `Badge` and `Panel` are split out with no re-export: fifteen admin files, `admin/ui.tsx` itself and two promoter files import them from `components/ui/`. The `Tone` type went with `Badge`. The other fifteen exports of `admin/ui.tsx` stay in admin.
- `Promote.test.tsx` rendered the chat page for two of its three tests. Those two are now `chat/Chat.promote.test.tsx`, with the same assertions. The file that stays tests the how-to page only, so its settable role and its `scrollIntoView` stub went with the chat tests.
- No config changed (step 4). Every glob is `src/**`, the `@` alias is `src`, and `.secrets.baseline` names no frontend file.
- A script rewrote 139 quoted paths: imports, `vi.mock` paths, the lazy import of the map. A relative import that would have left its folder became an `@/` import. The order of the import lines is as it was.
- Three comments in the frontend, three open plans and the layout block of `frontend/README.md` name the new paths. The two comments that explained why the promoter pages imported from `admin/` are gone. Finished plans keep the old paths.
- The layout spec: no requirement changed. Four comment lines of its frontend tree were edited by hand, as the change's proposal lists: `chat/` no longer names the composer, the event cards and audio; `api/` is "shared calls only"; `admin/` and `pro/` show their `api/` sub-folder.
- `frontend/CLAUDE.md` is 37 lines. Every command in it was run from `frontend/` on 2026-12-11.

#### Follow-ups done after the merge (owner, 2026-12-11, on `chore/structure-4-followups`)

The owner answered the four follow-ups one by one: move it; fix or delete the three tests; organize the folder; fix or delete the README line.

- [x] `api/chat.ts` and its test are in `chat/api/`. No type had to become shared: the promoter's submit page only ever used `role` and `content`, so `pro/api/push.ts` declares its own `SubmissionMessage` and the chat keeps `ChatMessage` whole. `api/ingest.ts` is split the same way: `transcribe` is `chat/api/transcribe.ts`, and `ingestFile` with its types is `pro/api/ingest.ts`. `transcribe` is a file of its own, not a line of `chat.ts`: two chat tests replace that whole module with a stub. With it `chat/api/` holds three files, which is where a sub-folder starts. `chat/chat.ts` was not an option: beside `Chat.tsx`, on Windows an import of `@/chat/Chat` would find `chat.ts` first.
- [x] The three tests are named for their file. None of the files they test had moved or been renamed, and all three test live code, so none is deleted. `admin/Console.test.tsx` is `admin/AdminConsole.test.tsx`. `admin/AdminStatsError.test.tsx` is `admin/reviews/AdminStats.error.test.tsx`; it keeps a file of its own because it replaces a module that the other test of `AdminStats` needs real. `pro/normalizeTicketUrl.test.ts` is `pro/EventForm.ticketUrl.test.ts`.
- [x] `admin/` has two sub-folders, split where the shell already splits its pages: the tabs that read in a column, and the reviews that take the whole width. `tabs/` (17 files): the Usage, AI, Experiments, Product and Problems tabs, `BenchSection`, and the maths, fixtures and tests of `bench`, `experiments`, `metrics` and `triage`. `reviews/` (16 files): `ReviewsTab`, the list of sets `reviews.ts`, `ReviewFrame`, `ReviewBox`, the answers, extraction and discovery reviews, and the sweep reports (`AdminQueue`, `AdminReport`, `AdminStats`). At the top: the shell `AdminConsole.tsx` and its test, `strings.ts` and `ui.tsx`. `api/` is as it was. Neither sub-folder imports the other. The Reviews tab is in `reviews/`, not `tabs/`: with the list of sets beside it, only the shell and `App.tsx` read into `reviews/` from outside. No file is renamed.
- [x] The "Run" part of `frontend/README.md` is needed: the app shows errors without the stack, and `env.ts` sends a reader to that file. Its hand-typed `uv run uvicorn` line is gone: the part now names the Makefile targets, which hold the working command. A comment in the Makefile said the local gateway defaults to 8010; the line under it sets 8020, and the comment now says so.

Checks: typecheck passes; lint has the same one warning; 390 tests pass in 52 files, as before; the build passes with 227 modules (one more, `chat/api/transcribe.ts`) and the same CSS output byte for byte. No import crosses from one feature into another, or between `admin/tabs/` and `admin/reviews/`. Every quoted path names a file, and every sub-folder holds at least three. `src/typeScale.test.ts` is now the one test named for no file, as Stage 0 found. A script moved 38 files and rewrote 66 quoted paths.

#### Old branches dropped (owner, 2026-12-11)

- [x] The two old branches that changed frontend files at their old paths are deleted, on `origin` and here.
  - `feat/type-scale-at-owner-size` held one commit (`db24d40`, 2026-09-16), pushed after its PR (#123) had merged: card text at 20, and the promoter and admin pages at 18 through a `--type-scale` multiplier. That work is not in `develop`, and no PR keeps the commit.
  - `docs/model-bench-done` held one commit (`ea3c4fe`, 2026-11-08), which its closed PR (#276) still keeps. It moved the model bench plan to `done/` and pointed the comments at the new place. `develop` has the move from another commit, but not the comments.
- [x] The 17 comments that named `docs/plans/model-bench.md` name `docs/plans/done/model-bench.md`, in 15 files. An 18th is in the applied migration `20261107000035_model_bench_runs.sql` and keeps the old path: an applied migration is not rewritten.
- [x] Six more old branches are deleted. `repo-cleanup.md` (Phase 2) lists them and what each held.
- [x] A seventh, `fix/ink-club-dates`, was held back at first because it held an unmerged fix, and is deleted too on the owner's second word. Outside `develop`, `origin` and this machine now hold only the archive `experiment/k3s`, so no old branch changes a file at an old path.

## Stage 5: Search

This stage starts with an investigation and a report. Nothing moves until I have answered it.

Investigate, read-only:

- [x] 1. For each of these pairs, say what each module does, who imports it, and whether it is reachable from `agent/api.py` or `flows/`:
   - `agent/discovery.py`, `agent/pipeline/discover.py`, `flows/discovery.py`
   - `agent/extraction.py`, `agent/pipeline/extract.py`
   - `agent/api.py`, `agent/pipeline/api.py`
   - `agent/pipeline/profile.py`, `agent/pipeline/profiling.py`
   - `agent/graph.py` and the `agent/pipeline/` package
- [x] 2. For each pair recommend one of: keep both and rename for clarity; or remove the old one. Removal is allowed only with proof that nothing imports it and nothing references it by string, and only after I approve.
- [x] 3. Say whether `scripts/spike.py`, `scripts/spike_baseline.py` and `tests/fixtures/spike/` are still used by any test or script.
- [x] 4. For each eval study under `evals/`, list which files are inputs, which are truth, and which are generated by the runner.

All four are answered in "Stage 5 report" below.

Then, after my answers:

- [x] 1. Move `scripts/` into `agent/scripts/`, and update how each script is run.
- [x] 2. Delete finished spikes and their fixtures, or turn them into an eval study, as I decided.
   - [x] The two scripts and the twelve files that nothing reads are deleted.
   - [x] The six files that 41 tests read stay as plain fixtures, with no `spike/` folder (the owner's second answer, in the results below).
- [x] 3. In each eval study, move generated files into `results/` and update the runner's output paths.
- [x] 4. Check that flow entry points referenced by string still resolve.
- [x] 5. Propose, but do not do without approval, grouping the `test_pipeline_*` tests in `tests/pipeline/`. Approved, and done.
- [x] 6. Write `services/search/CLAUDE.md`.

Done when: the same tests pass as in the baseline, the Docker build passes, each flow and script still imports, and each eval runner writes to `results/`.

Found in Stage 0:

- `agent/api.py` reaches `discovery`, `graph`, `learning`, `reports` and `stats`, and mounts the router of `agent/pipeline/api.py`, which reaches the stages.
- `scripts/spike_baseline.py` is the one import across services (see "What holds").
- `tests/fixtures/spike/` holds 18 files. There is no `evals/README.md` and no `evals/datasets/`.
- The flows call the gateway with an admin token (`flows/auth.py`); they call no model.

### Stage 5 report (2026-12-11, against `ce14177`)

Read-only. Nothing moved, and nothing moves until the owner answers the questions at the end.

#### Baseline

| Check | Result |
|---|---|
| tests | 501 passed in 25 test files, as in Stage 0. 317 of them are in the sixteen `test_pipeline_*` files |
| app | `agent.api` imports; 23 paths and 24 operations, 16 of them under `/discovery` |
| flows | all six modules import; `python -m flows.discovery --help` prints |
| scripts | `create_admin_user.py --help` and `spike.py --help` print; `recheck_venue.py` with no name prints its text and exits 2 |

Not run: the image build (it runs at the end of the stage) and the two eval studies (they call a model).

#### 1. The pairs

No pair is an old and a new implementation. Every module of every pair is live and does a different job, so there is nothing to remove. All 25 modules under `agent/` are reachable from `agent/api.py`, and the other five under `flows/` from `flows/serve.py`. `flows/` imports nothing from `agent/`: the flows are HTTP clients of the gateway.

| Module | What it does | Who imports it |
|---|---|---|
| `agent/discovery.py` | The city sweep: web search, read each page, dedup, dry-run candidates (`sweep_city`) | `agent/api.py` for `POST /sweep`; four test files |
| `agent/pipeline/discover.py` | Stage 1 of the city discovery pipeline: a city's sources on Google Maps, and events on the web | `agent/pipeline/api.py` for `POST /discovery/discover`; one test file |
| `flows/discovery.py` | The pipeline's Prefect flows, and the command the make targets run. HTTP calls to the gateway only | `flows/serve.py`; five Makefile targets (`python -m flows.discovery`); one test file |
| `agent/extraction.py` | The page reader: one web page's text into event drafts, then the format, genre and festival labels. It owns the OpenAI client | `agent/discovery.py`; `agendas`, `discover`, `profiling` and `extract` in the pipeline (`extract` reads captions with its client); both eval studies; `scripts/spike.py`; two test files and `conftest.py` |
| `agent/pipeline/extract.py` | Stage 4: an Instagram post (caption and poster) into review items. The merge, the music verdict, the dedup and the queue writer | `api`, `agendas`, `collect` and `discover` in the pipeline; five test files |
| `agent/api.py` | The service's app: sweep, reports, approve, dismiss, backfill, stats, health | the image (`agent.api:app`); eight test files |
| `agent/pipeline/api.py` | The pipeline's routes: a router under `/discovery` | `agent/api.py` only, under the name `pipeline_api` |
| `agent/pipeline/profile.py` | City profiles: the data model, the loader of `agent/cities/*.json`, the source key rule | seven pipeline modules, five of them under the name `profiles`; ten test files |
| `agent/pipeline/profiling.py` | Stage 2: find and choose each source's channels (`profile_sources`) | `agent/pipeline/api.py` for `POST /discovery/profile`; three test files |
| `agent/graph.py` | The graph access: the Neo4j driver, the embeddings client and the geocoder; the write through the shared writer, the two dedup probes, the backfill | `agent/api.py`, `agent/discovery.py`, `extract` and `review` in the pipeline, `scripts/recheck_venue.py` |
| `agent/pipeline/` | The city discovery pipeline: six stage modules (`discover`, `profiling`, `collect`, `agendas`, `extract`, `evaluate`) and eight that serve them (`api`, `profile`, `registry`, `runs`, `review`, `dataset`, `providers`, `store`) | `agent/api.py` |

#### 2. Recommendations

For every pair: keep both, rename one side.

| Rename | Why this side | Size |
|---|---|---|
| `agent/discovery.py` to `agent/sweep.py`, and `tests/test_discovery.py` to `tests/test_sweep.py` | Its first line says "The city sweep". Its function is `sweep_city`, its route `/sweep`, its flow `city_sweep`. After it, "discovery" means the pipeline only | about 64 lines in 6 files |
| `flows/discovery.py` to `flows/city_discovery.py`, and its test | It then sits beside `flows/city_sweep.py`, one file for each thing the service does for a city. Without it the service still holds a `discovery.py` and a `discover.py`, which is the layout rule's own example | about 35 lines in 5 files, 5 of them in the Makefile |
| `agent/extraction.py` to `agent/page_reader.py` | The stage keeps its verb, like `discover`, `collect` and `evaluate`. The code already calls this module "the sweep's page extractor" | about 52 lines in 16 files |
| `agent/pipeline/profile.py` to `agent/pipeline/city_profile.py` | It holds `CityProfile`, and five modules already import it under another name. `profiling.py` is the stage and keeps its name | about 34 lines in 17 files |
| `agent/pipeline/api.py` to `agent/pipeline/routes.py` | It is a router, not the app. `agent/api.py` cannot move: the image starts `agent.api:app` | 2 lines in 1 file |
| `agent/graph.py` and `agent/pipeline/` | They share no name. The pipeline reaches the graph only through `graph.py` | none |

The five renames change import lines, comments and the paths that tests patch. No prompt, route, table, setting or run stage name changes: `settings.extraction_model`, the `/discovery` routes and the stages `discover`, `profile`, `collect` and `extract` stay as they are. One comment in the merged migration `20261110000037_discovery_pipeline.sql` names `agent/pipeline/profile.py` and keeps it.

#### 3. The spikes

- `scripts/spike.py` (816 lines) is the Phase 1 runner of `city-discovery-pipeline.md`. Phase 1 is ticked and its gate passed on 2026-11-10. No test, script, make target or flow runs it. What it proved is in product code now: the provider calls in `agent/pipeline/providers.py`, the budget guard in `runs.py`, the flyer dataset in `dataset.py`, the flyer prompt in `laiive_shared/flyer.py`. Its findings are in that plan's Decisions.
- `scripts/spike_baseline.py` (46 lines) ran three flyers through the pusher's agent, once. It is the one import across services. Nothing runs it, and nothing reads its output, `flyers_baseline.json`.
- `tests/fixtures/spike/` holds 18 files. Five test files read six of them. Nothing reads the other twelve.

| Read by tests | Which tests |
|---|---|
| `apify_instagram-scraper_bolgia-official-kendasoundsystem-circoloalbafo.json` | collect, profiling, providers |
| `serpapi_google_maps_discoteche-bergamo.json` | discover, providers |
| `serpapi_google_maps_circolo-arci.json` | discover |
| `serpapi_google_punto-di-fuga-motociclette-bergamo-concerti.json` | profiling, providers |
| `tavily_search_bobadilla-dalmine-programma-serate-eventi.json` | profiling |
| `flyers_claude.json` | extract |

Recommendation: delete the two scripts and the twelve unread files. The six that tests read stay as plain fixtures in `tests/fixtures/`, with no `spike/` folder. Not an eval study: the flyer images are in the git-ignored `data/flyers/`, so a study would have no inputs in git.

Not touched either way: the git-ignored `services/search/data/spike/` on the owner's disk (the ledger, the raw answers and fifteen scratch scripts).

#### 4. The eval studies

| Study | Inputs | Truth | Runner | Generated |
|---|---|---|---|---|
| `evals/groups/` | `pages/*.txt`: 5 pages, saved once by `fetch_pages.py` (one Tavily credit) | `truth.json`, by hand, read off the saved pages | `groups_eval.py` | `summary.md` |
| `evals/inkclub_dates/` | `pages/*.txt`: 4 pages, one of them synthetic | `truth.csv`, two blind labellers | `run_eval.py`, and `live_page.py`, which imports four names from it. `README.md` explains both | from `run_eval.py`: `results.csv`, `runs.json`, `summary.md`. From `live_page.py`: `live_page_results.csv`, `live_page_summary.md` |

- The six generated files move into a `results/` folder inside their study. Six write paths change, in three runners.
- All six are tracked in git today, and comments in the code cite them as the measurement. Recommendation: they stay tracked in `results/`. The retriever ignores its output folders because every eval run writes there; here a run is rare and its numbers are quoted.
- `results.csv` and `live_page_results.csv` carry empty columns for the owner's verdict (`owner_verdict`, `your verdict`). No row is filled in. A new run rewrites the file, so a verdict typed there would be lost. The three "unsure" entries that `inkclub-music-rule.md` waits on are in `truth.csv`, which no runner writes.
- `fetch_pages.py` writes the inputs of the groups study, not its results, and its first lines say so. It stays where it is.
- There is no `evals/README.md` and no `evals/datasets/`. The layout's tree shows a README.

#### 5. Also found

- Tests (step 5 below): 25 files, none driven by `evals/datasets/`. Proposal: the sixteen `test_pipeline_*` files move to `tests/pipeline/` under the names they have. The other nine and `conftest.py` stay at the top. Five of the sixteen read the fixtures, so their path gains one level.
- Scripts (step 1 below): with the spikes gone the service has two, `create_admin_user.py` and `recheck_venue.py`. Two is under three, so they sit directly in `agent/scripts/`, with no `ops/` folder. They then run as modules (`python -m agent.scripts.recheck_venue "<venue>"`), and `recheck_venue.py` loses its `sys.path` line. `.env.example`, `docs/dev-box.md` and the service README name the old paths.
- `extract.reread_queue` and its helper (about 230 lines of `agent/pipeline/extract.py`) have no route, flow or script. It was run by hand on 2026-11-13, and its four tests pass. Left as it is.
- `flows/` does not move, so the owner's Windows task that starts `flows/serve.py` stays valid. If `flows/discovery.py` is renamed, a running `serve.py` must be restarted once after the merge.
- `services/search/README.md` has stale lines: a bare `uv run uvicorn`, which fails on this machine, and the August deployment names. They are fixed with step 6.
- No branch is open on search: `origin` holds `develop`, `main` and the two archives.

#### 6. Questions for the owner

1. The five renames: all of them, some, or none?
2. The spikes: delete the two scripts and the twelve unread fixtures, and keep the six as plain fixtures in `tests/fixtures/`?
3. The six result files: tracked in `results/`, or git-ignored?
4. The verdict columns in the two result files: leave them, or drop them from the runners so no verdict is ever typed into a file that a run rewrites?
5. Tests: `tests/pipeline/` for the sixteen, names kept?
6. `evals/README.md`: a short one (the two studies, how to run each, what a run costs)?

### Stage 5 results (2026-12-11)

#### The owner's answers

1. The five renames: all of them, as recommended.
2. The spikes: keep none. Both scripts go, and so do the files in `tests/fixtures/spike/`, the six that tests read included. For those six the owner answered again the same day: see "The six files that tests read" below.
3. The result files are git-ignored, and so is "any kind of data or data treatment of this kind". The owner reversed this the same day, once the stage was merged: see the follow-ups below.
4. The verdict columns stay. The study's README says that a run rewrites the file.
5. `tests/pipeline/` for the sixteen, names kept.
6. A short `evals/README.md`: yes.

#### The six files that tests read

Answer 2 left one thing to decide. 41 of the 501 tests read the six files: 6 in collect, 5 in discover, 23 in extract, 4 in profiling, 3 in providers. They are the main tests of the pipeline: the collect stage, the Maps search and its fence, the channel checks, and the merge of caption and poster. The report had named the five test files, not the 41 tests. So the owner was asked again, with the count and four ways out:

- (a) the six files go, and only the fields the code reads stay, as small sample files. All 501 tests stay. A first count put that at about half the bytes.
- (b) the six files and the 41 tests go.
- (c) the six files stay as they are, under a path with no "spike" in it.
- (d) the six files leave git and stay on this machine. The 41 tests run here, and are skipped where the files are missing.

The owner chose (c) on 2026-12-11. The six files are in `tests/fixtures/`, one level up, not edited. `tests/fixtures/spike/` no longer exists, and no path or comment of the service says "spike".

#### What moved

All paths are under `services/search/`.

| From | To |
|---|---|
| `agent/discovery.py`, `tests/test_discovery.py` | `agent/sweep.py`, `tests/test_sweep.py` |
| `flows/discovery.py`, `tests/test_flows_discovery.py` | `flows/city_discovery.py`, `tests/test_flows_city_discovery.py` |
| `agent/extraction.py` | `agent/page_reader.py` |
| `agent/pipeline/profile.py` | `agent/pipeline/city_profile.py` |
| `agent/pipeline/api.py` | `agent/pipeline/routes.py` |
| `scripts/create_admin_user.py`, `scripts/recheck_venue.py` | `agent/scripts/` |
| the sixteen `tests/test_pipeline_*.py` | `tests/pipeline/`, names kept |
| the six files of `tests/fixtures/spike/` that tests read | `tests/fixtures/`, as they are |
| `evals/groups/summary.md` | `evals/groups/results/`, out of git |
| `evals/inkclub_dates/results.csv`, `runs.json`, `summary.md`, `live_page_results.csv`, `live_page_summary.md` | `evals/inkclub_dates/results/`, out of git |

Deleted: `scripts/spike.py`, `scripts/spike_baseline.py` and twelve files of `tests/fixtures/spike/`. `scripts/` and `tests/fixtures/spike/` no longer exist. New: `agent/scripts/__init__.py`, `evals/README.md` and `CLAUDE.md`.

#### Checks

"Before" is the baseline of the report above.

| Check | Before | After |
|---|---|---|
| tests | 501 passed in 25 files | 501 passed in 25 files. The same 501 test ids, once the three new paths are applied |
| app | 24 operations on 23 paths | the same list, line for line |
| flows | six modules import; `python -m flows.discovery --help` prints | six modules import, as a package and as scripts; `python -m flows.city_discovery --help` prints; each of the seven flows builds its deployment and loads back from the entry-point string Prefect would store |
| scripts | `create_admin_user.py --help` prints; `recheck_venue.py` with no name prints its text and exits 2 | the same two results from `python -m agent.scripts.<name>` |
| eval runners | not run | on a copy of each study, with the model call stubbed: the three runners write their six files into `results/`, and nothing beside the inputs. No real run: no prompt or model changed |
| lint | | `ruff check` and `ruff format --check` are clean |
| image build | passes (Stage 0) | passes. Inside the image, offline and with dummy keys, the app imports with the same 24 operations and both scripts import. It holds no `tests/`, `evals/`, `data/` or `scripts/` |
| `make check` | | passes, run by hand as its four parts and again in the pre-push hook: the hooks over the tree, the Node checks, every unit suite (shared 270, retriever 489, pusher 107, search 501, gateway 147, frontend 390) and the graph tier (78) |
| `openspec validate --all --strict` | | passes |

The type check of search failed once in the gate with "Module has no attribute" on files that had not changed. That was its cache, stale after the renames: with `.mypy_cache/search` removed it passes.

#### Decisions

- The renames change import lines, comments, the paths that tests patch and two test file names. No prompt, route, table, setting, flow name or deployment name changed.
- `agent/api.py` imports the sweep as `city_sweep`. Its route handler is itself named `sweep`, so the bare name would be taken. The pipeline's router is imported as `pipeline_routes`.
- The five pipeline modules that hold a `profile` variable keep importing the module as `profiles`, so only their import line changed. The tests used the bare name `profile` and now use `city_profile`.
- "extraction" is still a setting (`extraction_model`), a column of the review row and plain prose. `extraction.previous` and `extraction.not_music`, in a docstring and in the pipeline plan, are keys of that column and keep their name.
- The flows command prints `flows.city_discovery` as its program name. The five make targets keep their names. A `serve.py` that is already running holds the old entry points: it needs one restart after the merge.
- The next three points on eval results held until the follow-ups below, which put the files back in git.
- Eval results: one rule in the root `.gitignore`, `services/*/evals/*/results/`, not one ignore file per folder as in the retriever. It covers every study of every service, as the owner's answer asks, and a new study cannot forget it. The runners create the folder when it is missing.
- "Any kind of data of this kind" is read as what a runner generates. The saved pages and the truth files stay in git: they are the study. The owner can widen this.
- The six result files are on the owner's machine, in their new folders, and no longer in git. `inkclub-music-rule.md` points at the new path of the one it names and says that a run rewrites it.
- `tests/pipeline/` has no `__init__.py`, like `tests/`. The tests still import their helpers with `from conftest import ...`. `test_pipeline_profile.py` keeps its name and tests `city_profile.py`.
- `services/search/CLAUDE.md` is 48 lines. Every command of the folder in it was run from the folder on 2026-12-11. The make targets that start the service are named and were not run: starting the app marks every report still `running` as failed in Supabase, and the file says so.
- The service README: its run and test commands work on this machine now, and its stale lines match the code (sweeps write by themselves since 2026-10-08, the backfill is weekly, today's deployment names, two routes that were missing from the list).
- Open plans name the new paths: `city-discovery-pipeline.md`, `fix-event-dates.md`, `bergamo-sweep.md`, `extraction-optimizer.md`, `genres.md` and `inkclub-music-rule.md`. Finished plans keep the old ones, and so does the comment in the merged migration `20261110000037`.
- The layout spec did not change: its trees already show this shape. The rule that eval results are git-ignored is in `.gitignore` and here, not in the spec. Stage 6 goes through the spec rule by rule and can add it. Not needed any more: the follow-ups below took the rule out.
- The six fixture files moved and were not edited. `flyers_claude.json` still says `"prompt": "spike-v1"` ten times: it is the version of the prompt that made those ten reads, part of the record. Five test files read the six through one line each, `FIXTURES`, which lost its last folder.
- Left as they are: `extract.reread_queue`, which nothing calls and whose tests pass; the git-ignored `data/spike/` on the owner's disk; the line of `services/.dockerignore` that names the spike's ledger, which is in that folder.

#### Follow-ups done after the merge (owner, 2026-12-11, on `chore/structure-5-followups`)

On reading the stage's report the owner asked for three things: the change to the type-check hook, the ruff pin updated with the edit hook pointed at it, and the eval results back in git.

- [x] Each mypy hook checks its whole service on every run. The gate had failed twice that day with "Module has no attribute" on lines nobody had changed, and one push was lost to it. The cause is the cache. A commit checked only the files it touched, with the `agent` package unresolved, and the gate's full run then read what that run had left. It fails on demand: a full run, a run on five test files of search, a full run again. `.pre-commit-config.yaml` now gives each of the four hooks its folder as the argument, with `pass_filenames: false`, so every run checks the same files. `--exclude-gitignore` keeps the scan to what git sees: the fifteen scratch scripts in the git-ignored `services/search/data/spike/` stay out. `files:` still decides whether a hook runs at all.
- [x] The eval results are tracked again. The owner reversed answer 3: "at the end is better not to git-ignore them, this git-ignore is giving many problems". The rule `services/*/evals/*/results/` is out of the root `.gitignore`. The six files are in git at their `results/` paths, byte for byte what git held before the stage. The two READMEs, the service's `CLAUDE.md`, three docstrings and `inkclub-music-rule.md` say so, and tell a reader to commit a verdict before the next run rewrites the file. The retriever's `runs/`, `bench/` and `optimizer/` folders keep their own ignore files: every eval run writes there, and the owner's answer was about the files of this stage.
- [x] The ruff pin is updated and the edit hook uses the pinned version. On its own branch, `chore/ruff-update`: `.pre-commit-config.yaml` says a ruff bump is its own PR.
   - The pin goes from 0.4.9 to 0.17.6 in the four pyprojects, their lock files and the hook's `rev`. 0.17.7 came out the day before, so the release before it was taken. In the lock files only ruff changed.
   - What ruff checks is pinned too, in a new root `ruff.toml`. ruff's own default rule set grew between the two versions. With the `select` line gone 0.17.6 flags 317 things in the four services, 189 of them auto-fixable: unsorted imports 111, a broad `except` 59, `Optional[X]` where `X | None` would do 32, `timezone.utc` 20, and smaller groups. 56 of the import findings are not real: see "The wider ruff rules" below. The file selects the rules 0.4.9 ran by default (`E4`, `E7`, `E9`, `F`), so the update changes no rule, and under them ruff finds nothing. Whether to take more of the new rules was the owner's to decide, and the same section holds the answer.
   - The same file keeps ruff to Python files. 0.17 also formats the Python blocks of Markdown files by default, and the hooks never pass it those.
   - The new formatter changes five files, formatting only: `laiive_shared/checks.py` (two f-strings side by side become one) and four test files (an `assert` message or a lambda body wrapped the new way).
   - The linter's hook is now `ruff-check`. The mirror keeps `ruff` only as a legacy alias of it.
   - `.claude/hooks/ruff_on_edit.py` runs the ruff of the edited file's own service: the one in its `.venv`, which `uv sync` installs at the pinned version. It used to take the `ruff` on PATH, 0.11.2 that day. A service with no synced venv is left alone.
   - Checked: every hook passes over the tree; each service passes `ruff check` and `ruff format --check` from its folder; the edit hook formats a probe file in the new style from both spellings of its path, and ignores a service with no venv, a file outside `services/` and a file that is not Python; the 270 shared tests and the four reformatted test files pass.

Checks: the three runs that failed before the hook change pass after it. Each hook checks exactly the tracked files of its service: retriever 79, pusher 18, shared 41, search 68. A warm run takes under a second. The six result files have the blob hashes they had at the commit before the stage moved them. 501 search tests pass, ruff is clean, and `openspec validate --all --strict` passes.

#### The wider ruff rules: not taken (owner, 2026-12-12, on `chore/ruff-rules-decision`)

The owner asked what taking them would mean, and chose to keep the rules the code was written under.

- The count of 317 was too high. From the root `ruff.toml` ruff takes a service's own modules, `agent` for one, for outside libraries, and wants 111 import blocks re-sorted. With `src` set to the service's own folder it wants 55. That makes 261 findings in 101 of the 206 Python files, 133 of them auto-fixable. With all four service folders in one `src` list it wants 93, because `laiive_shared` then counts as every service's own code. Whoever widens the list settles `src` first. The comment in `ruff.toml` says so.
- The 133 that fix themselves are style, and would rewrite 69 files: import order 55, a newer or shorter spelling of the same thing 68, a `noqa` note the wider set does not need 7, one test line 3. The other 128 need a person: a broad `except` 59, an unpacked name nobody reads 17, a list or dict set on a class 16, and smaller groups.
- The 59 broad `except`, by the first line of each handler: 45 log the error and carry on, 8 count it or hand it back to the caller, 6 fall back without a word. Those six are three test helpers, one eval script, the graph health check of search, and the city lookup of `laiive_shared/checks.py`, whose comment says an outage must not block a submission. 25 other handlers already carry a `# noqa: BLE001` with its reason.
- Of the 16 lists and dicts set on a class, 15 are in tests: twelve constants, and three lists that a fake fills on purpose. The one in product code is a constant.
- None of it looked like a bug. The wider set would buy one look for all the code, at the price of a 69-file diff and a note on 59 handlers. Kept: `E4`, `E7`, `E9`, `F`.
- One finding was worth fixing by itself. `tests/unit/test_traces_script.py` of the retriever wrote `\-` in a plain string. Python keeps an escape it does not know, so the test passed, but 3.13 warns about it. It is a raw string now.

Checks: the test file compiles without a warning and its tests pass; ruff finds nothing under the kept rules and has nothing to reformat.

## Stage 6: Wrap-up

- [ ] 1. Write `services/pusher/CLAUDE.md` and `services/shared/CLAUDE.md`. Pusher keeps its flat layout.
- [ ] 2. Slim the root `CLAUDE.md`: keep the map, the install and Makefile commands, the repo-wide rules and pointers to the component files and to `openspec/specs/repo-structure/spec.md`. Show me where every removed line went.
- [ ] 3. Check every path in `.claude/skills/`, `.claude/hooks/`, `.claude/settings.json`, the Makefile and the READMEs.
- [ ] 4. Add `docs/adr/0001-repo-structure.md` recording the layout and each exception made along the way.
   If the layout spec itself had to change during the stages, check that each change went through an OpenSpec change.
- [ ] 5. Go through `openspec/specs/repo-structure/spec.md` rule by rule and mark each `pass`, `fail` or `deferred`, with the reason.
- [ ] 6. Close this plan the way the workflow requires.

Found in Stage 0: `services/pusher/__init__.py` is an empty file at the service root, and the other services have none. The pusher's `api.py` imports `agent/scripts/extraction_cases.py`, so that script is also library code.

Follow-ups to raise as separate plans, not part of this one: continuous integration (there are no workflows under `.github/`), the three services all naming their package `agent`, and writing `docs/design/tokens.json` in DTCG format from the values the app uses and making the frontend read it (owner, 2026-12-08 and 2026-12-09).

Note on the first one: `CLAUDE.md` (Decisions, 2026-10-17) says no GitHub Actions and never to propose a workflow. The owner decides whether it stays on this list.
