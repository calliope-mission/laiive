---
status: active
step: foundation
next: owner pushes chore/repo-cleanup and opens the phase 5 PR, then runs the phase 1 and 2 commands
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
- [x] `.history/`: kept (owner, 2026-10-20). Never read.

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
- [x] `make check` green (the pre-push hook runs it), then the PR to `develop`: #216, merged
      2026-10-20.

## Phase 5: close the direct write route (same branch, own commit)
The gateway proxied `/api/push/validate-event` straight to the pusher's write. The frontend
moved to `/api/publish` (`gateway/src/orgs.ts`), which checks the org seat, calls the same
pusher endpoint over the private network, then records ownership. The old proxy stayed open,
so a pro could write an event with no owner, which nothing repairs later.
- [x] Drop the proxy in `gateway/src/proxy.ts`. The pusher's `/validate-event` stays: `/api/publish`
      calls it.
- [x] Drop it from the kill switch (`server.ts`) and the conversation log (`logging.ts`).
- [x] Auth tests use `/api/push/ingest` for the role gate; a new test pins the old route at 404
      with nothing reaching the pusher. `DEPLOY.md` kill-switch list fixed.
- [x] Gateway: 119 tests, typecheck, lint green.
- [ ] `make check` green (the pre-push hook runs it), then a second PR to `develop`.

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
- Owner, 2026-10-20: the direct write route closes inside this plan and this PR (phase 5),
  not in a plan of its own. `.history/` stays.
- 2026-10-21: #216 merged phases 3 and 4 before the phase 5 commit existed, so phase 5 reaches
  `develop` in a second PR from the same branch.
