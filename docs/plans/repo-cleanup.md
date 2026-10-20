---
status: todo
step: foundation
next: owner answers the open questions, then phase 1 (local junk, no git)
---
# Repo cleanup

The owner asked on 2026-10-20 to cut old docs, dead code, old folders, the `.agents` skills
and caches. A survey that day found the production code mostly clean: the weight is local
junk, old branches, handoff docs and a few dead files. Nothing is deleted before the owner
ticks it here. Step `foundation` is a proposal; the owner confirms it.

## Phase 1: local only, nothing in git (no PR)
All of these are git-ignored, so deleting them changes no commit.
- [ ] `.agents/` (eval-audit, langfuse, supabase, supabase-postgres-best-practices) and `skills-lock.json`.
- [ ] `audit-report.json`, `audit-report-after.json`, `audit-baseline.json` (~2 MB of old aisg output).
- [ ] `desktop.ini`, `.playwright-mcp/`, `supabase/.temp/`, `services/retriever/logs/`.
- [ ] Caches: every `.ruff_cache`, `.pytest_cache`, `.mypy_cache`, `__pycache__`, `.geocode_cache.json`.
      They come back on the next run; this only reclaims disk.
- [ ] Root `.venv/` (from 2026-08-14; each service has its own). Check nothing points at it first.
- [ ] Worktree `.claude/worktrees/agent-a5fb3a4f44bc69b84` (branch `docs/explain-eval-layer`, merged,
      clean): `git worktree remove`.
- [ ] Untracked `frontend/vite.screens.config.ts`: its own header says "temporary, not committed".
- [ ] Untracked `docs/2609.24972v3.pdf`: owner moves it out of the repo or deletes it.
- [ ] `.history/`: owner's call (VS Code local history). I never read it.

## Phase 2: git branches (no PR)
- [ ] Delete the 125 local branches already merged into `develop` (keep `develop`, `main`,
      `legacy/pre-refactor`, `experiment/k3s`): `git branch -d`, which refuses unmerged ones.
- [ ] 6 local branches not merged (`feat/event-groups`, `feat/pro-video-and-composer-accents`,
      `feat/promoter-onboarding-and-surface`, `feat/type-scale-at-owner-size`,
      `feat/welcome-promote-link`, `fix/placeless-events`): owner says keep or drop.
- [ ] 12 merged branches on `origin`: I hand the owner the `git push origin --delete` command.
- [ ] 1 stash: owner looks and drops it or keeps it.

## Phase 3: docs and assets (branch `chore/repo-cleanup`)
- [x] `prefect.yaml`: dead. `serve.py` does the scheduling; its deployment names are stale and its
      packages miss `python-dotenv`. Dropped the "move prefect.yaml" line in `scheduler.md`.
- [x] Langfuse comments rewritten in present tense (pusher, retriever, shared, `.example.env`).
- [ ] Owner runs `flyctl secrets unset` for the retriever's `LANGFUSE_*`, then the Decisions line
      in `CLAUDE.md` about them goes.
- [x] `assets/brand/live-accents/` (handoff spec; the frontend has its own edited copies) and
      `assets/brand/reference-screens.html`. Doc lines that pointed at them fixed.
- [x] `assets/Laiive_Portfolio_Banner.pdf` and `.jpg`.
- [x] `docs/explain/*.html` and the `explain-doc` skill. Links in `retriever/evals` fixed.
- [x] `docs/references.md`, and its link in `DEPLOY.md`.
- [x] `docs/plans/done/`: kept.
- [x] `frontend/README.md:3`: stale list of gateway routes.

## Phase 4: dead code (same branch, own commit)
- [ ] `frontend/src/components/EventMap.tsx` and its test: only the test imports it.
- [ ] `frontend/public/brand/mask-saved.svg` (unused) and `icons.svg` (off the render path, the
      sprite reads `@brand/icons.svg`).
- [ ] `frontend/tailwind.config.ts:4` `darkMode`: no `dark:` class anywhere.
- [ ] `translations.ts`: `menu.account` (unread) and `cards.tickets` (only a test reads it).
- [ ] `retriever/agent/pipeline.py:63,67`: `used_query` and `needs_more_info`, never read.
- [ ] `retriever/agent/scripts/seed.py`: replaced by the frozen graph; bypasses `neo4j_writer`.
- [ ] `retriever/agent/scripts/backfill_group.py`: one-off, done 2026-10-20. Owner: keep if more
      groups will be backfilled.
- [ ] `retriever/tests/test_llm_api.py`: "is OpenAI up" smoke test on gpt-4o; nothing runs it.
- [ ] `make check` green before the PR.

## Phase 5: own plan, not here
- The gateway route `/api/push/validate-event` has no caller in the app (writes go through
  `/api/publish`), and it lets a pro skip the publish wrapper. Removing it touches auth routing,
  so it gets its own small plan and review.

## Not doing (looked, kept)
- `services/search/evals/inkclub_dates/`: `inkclub-music-rule.md` (blocked) still reads it.
- `services/search/flows/`: `scheduler.md` still plans to run it.
- npm and Python dependencies: every one has a use.
- Exports used only in their own file, and shared `__init__` re-exports: cosmetic.
- The Supabase REST helpers copied four times (`_url`, `_headers`) and `_embed_texts` twice: worth
  moving into `shared` one day, but that is a refactor, not a cleanup.
- Brand-pack PNG variants in `assets/brand/`: the brand kit, kept.

## Decisions
- Owner, 2026-10-20: step `foundation`. Delete the eval explainers and the `explain-doc` skill,
  `docs/references.md`, the portfolio banner and `docs/2609.24972v3.pdf`. Keep `docs/plans/done/`
  and `backfill_group.py`. Drop the 6 unmerged branches and the stash.
