---
status: active
step: foundation
next: owner runs the phase 1 and 2 commands by hand, then the PR from chore/repo-cleanup
---
# Repo cleanup

The owner asked on 2026-10-20 to cut old docs, dead code, old folders, the `.agents` skills
and caches. A survey that day found the production code mostly clean: the weight is local
junk, old branches, handoff docs and a few dead files.

## Phase 1: local only, nothing in git (owner runs it)
All of these are git-ignored, so deleting them changes no commit. Auto mode blocks local
deletes, so the owner runs the command from the final reply of 2026-10-20.
- [ ] `.agents/` (eval-audit, langfuse, supabase, supabase-postgres-best-practices) and `skills-lock.json`.
- [ ] `audit-report.json`, `audit-report-after.json`, `audit-baseline.json` (~2 MB of old aisg output).
- [ ] `desktop.ini`, `.playwright-mcp/`, `supabase/.temp/`, `services/retriever/logs/`.
- [ ] Caches: every `.ruff_cache`, `.pytest_cache`, `.mypy_cache`, `__pycache__`.
      They come back on the next run; this only reclaims disk.
- [ ] Root `.venv/` (from 2026-08-14). Checked: the git hooks run pre-commit from the uv tool
      env, and each service has its own `.venv`. The shell's `VIRTUAL_ENV` points at it, which is
      only the harmless `uv run` warning `docs/dev-box.md` already names.
- [ ] Worktree `.claude/worktrees/agent-a5fb3a4f44bc69b84` (branch `docs/explain-eval-layer`,
      merged, clean): `git worktree remove`.
- [ ] Untracked `frontend/vite.screens.config.ts` and `docs/2609.24972v3.pdf`.
- [ ] `.history/`: owner's call (VS Code local history). Never read.

## Phase 2: git branches (owner runs it)
- [ ] Delete the local branches merged into `develop` (keep `develop`, `main`,
      `legacy/pre-refactor`, `experiment/k3s`).
- [ ] Drop the 6 unmerged local branches and the stash (`handoff.md` from 2026-09-20).
      Four are already in `develop` under other hashes. Two are not:
      `feat/type-scale-at-owner-size` (1 commit, 19 frontend files) and `fix/placeless-events`
      (5 commits, the Girona sweep and its reports).
- [ ] Delete the merged branches on `origin`.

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
- [x] `frontend/src/components/EventMap.tsx` and its test: only the test imported it.
- [x] `frontend/public/brand/mask-saved.svg` (unused) and `icons.svg` (off the render path, the
      sprite reads `@brand/icons.svg`). Comments that named the copy fixed.
- [x] `frontend/tailwind.config.ts` `darkMode`: no `dark:` class anywhere.
- [x] `translations.ts`: `menu.account` and `cards.tickets`, in the type and all five languages.
      The test that checks the tickets pill is gone now matches `/tickets/i`.
- [x] `retriever/agent/pipeline.py`: `used_query` and `needs_more_info`, never read.
- [x] `retriever/agent/scripts/seed.py`: replaced by the frozen graph; bypassed `neo4j_writer`.
- [x] `retriever/agent/scripts/backfill_group.py`: kept (owner).
- [x] `retriever/tests/test_llm_api.py`: "is OpenAI up" smoke test on gpt-4o; nothing ran it.
- [x] Frontend typecheck + 302 tests, retriever 401 unit tests: green.
- [ ] `make check` green (the pre-push hook runs it), then the PR to `develop`.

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
- Phases 3 and 4 share one branch and one PR, one commit each: both are deletions with no
  behaviour change, so a second PR would only add a second review of the same kind.
