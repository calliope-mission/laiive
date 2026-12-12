# 0001. Repository structure

- Date: 2026-12-12
- Status: accepted (owner)
- Rules: `openspec/specs/repo-structure/spec.md`
- Plan: `docs/plans/done/repo-structure.md`

## Context

Before December 2026 nothing said where a file goes. The frontend kept its files by kind (`pages/`, `components/`, `api/`), so one feature was spread over three folders. The retriever's steps, scripts and tests each sat flat in one folder. The gateway's route modules sat beside its plumbing. Search held modules with near-names and two finished spikes. Brand and design files were at the top level. Each session placed a new file by guess.

On 2026-12-07 the owner wrote a first draft of the rules, and it became the layout spec. The plan then checked the spec against the code and moved the code to it, stage by stage, from 2026-12-08 to 2026-12-12.

## Decision

The layout of the repository is the one in the layout spec, and that spec is the one rulebook (owner, 2026-12-09). This record holds the reasons and the exceptions. It does not repeat the rules.

The choices that shaped it:

- **One repository, components as folders, dependencies one way.** A change to the wire protocol or to the graph write path is then one commit over both sides. `services/shared` is a library, not a service.
- **The frontend is sorted by feature.** A file that one feature uses lives in that feature, and a file that two use is shared. A change to one feature stays in one folder, and an import from one feature into another shows as a broken rule.
- **A Python service has one shape.** `agent/` with `api.py` in a fixed place, scripts under `agent/scripts/`, then `evals/` and `tests/`. The images copy the whole folder and start `agent.api:app`, so a move inside a service changes no Dockerfile.
- **The gateway keeps handlers apart from plumbing.** Route modules are in `src/routes/`.
- **Folders are earned.** A sub-folder starts at three files, test sub-folders above twenty test files, and a folder with nothing to hold is not created. The first target trees were written from file names, and the code disagreed with several of their guesses.
- **The wire protocol is code.** Two sides and a parity test, no schema folder.
- **Specs, plans and decisions are three things.** A spec says what must hold, a plan tracks the work, this folder says why. The shape of `docs/` and `openspec/` is the owner's document of 2026-12-09.
- **The harness is at the root.** Settings and hooks are read from where a session starts.

## Exceptions

A place where the code does not follow a rule to the letter, and stays that way.

| Rule | What stays | Why | Decided |
|---|---|---|---|
| Route handlers live in routes | `src/server.ts` of the gateway defines `/healthz`, and `src/proxy.ts` registers the proxied route groups. Both stay at the top of `src/`. | `/healthz` is one line of the server's own wiring. The proxy forwards whole groups to the Python services and checks the chat's session id: plumbing, with no handler of its own. | Found in Stage 0; the owner approved the mapping on 2026-12-09 |
| Frontend tests sit beside their file | `frontend/src/typeScale.test.ts` has no file beside it. | It tests `frontend/tailwind.config.ts`, which is outside `src/`, and the test runner collects `src/` only. | Found in Stage 0; kept in Stage 4 |
| Test sub-folders start above twenty files | Search has 25 test files. The sixteen pipeline tests are in `tests/pipeline/`; the other nine stay at the top. | Only the pipeline tests were grouped. The nine cover the sweep, the app and the flows and were left where they were. | Owner, 2026-12-11 |
| CLAUDE.md files stay short and distinct | Some commands are named but were not run for the check: `make evals`, `make bench`, `make evals-pusher`, `make search-up`, and the scripts that write to Aura or Supabase. | They cost money or change a live system. Each file says so beside the command. | Stages 3, 5 and 6 |

## Rules that wait

The code does not meet these yet, by the owner's decision.

| Rule | Waits for |
|---|---|
| Token files are source files | A plan of its own: it writes `docs/design/tokens.json` in DTCG format from the values the app uses and makes the frontend read it (owner, 2026-12-08 and 2026-12-09). Until then `frontend/src/index.css` and `tailwind.config.ts` carry their own copy. |
| Design holds text only, its sentence "the one place a font, a colour or a component rule is defined" | The same plan. The folder itself holds text only today. |
| The frontend spec links to design | The `frontend` spec, which `docs/plans/specs.md` writes. |

## Readings

How a rule is read where its text leaves room.

- **Sub-folders start at three files.** A folder that another rule names exists from its first file: `agent/scripts/` in the pusher (one script) and in search (two), `evals/datasets/<suite>/`, a study's `results/`, and `docs/adr/`. A folder that a tool lays out is the tool's: `.claude/skills/<skill>/` and `openspec/`. Folders older than the spec stay as they are.
- **Dependencies point one way.** The rule is about imports. The frontend build reads two folders outside `frontend/`: `services/shared/ts` through `@shared`, for the protocol, and one data file of the retriever, `evals/failure_modes.json`, through `@evals`, for the names the answers review shows. Calls at run time that go back to the gateway are an open question of the spec.
- **Model calls live in agent packages.** Two ops scripts of the retriever build their own client, and they are inside `agent/`. In a bench run a test plugin swaps the client class inside `agent/utils/llm_utils.py`; the client is still built there.
- **No near-duplicate module names.** `clarifier.py` and `classifier.py` in the retriever are two steps of a turn, not an old and a new version. `evals` is a folder name twice in the retriever, `evals/` and `agent/scripts/evals/`, because the spec's tree names both.
- **Scripts live in agent/scripts.** Three scripts are also library code: the pusher's `extraction_cases.py`, which `agent/api.py` imports, and the retriever's `ops/setup_schema.py` and `evals/traces.py`, which test helpers import. They stay scripts.
- **Generated output has its own folder.** A file that a script rewrites and that tests read as an input counts as an input: the frozen embeddings in the retriever's `datasets/retrieval/`, the pusher's extraction set, which is exported from the admin console, and the genre tree beside its script. The retriever's three output folders hold only what a run writes, and their own ignore file. The model list the bench reads left `evals/bench/` for `evals/models.toml` in Stage 6 (owner, 2026-12-12).
- **Feature files stay in the feature.** A feature is what its pages reach. `App.tsx` and `main.tsx` are not a feature: they mount every page.
- **Spikes do not stay.** The six recorded provider answers that search's spike left are plain test fixtures now, in `tests/fixtures/` (owner, 2026-12-11).
- **History is not edited.** When a plan moves to `done/`, live files are pointed at its new path. Finished plans, archived changes and merged migrations keep the old one. In an eval dataset only the top `notes` line is ever edited for this: the cases are fingerprinted into every run.
- **Large files are not committed as they are.** No exclusion was added. The three that exist are older than the spec. Three design files over the limit stay outside the repository, ignored by name (owner, 2026-12-09).

## Considered and not taken

- A top-level `design/` and `assets/`, as in the first draft. They are `docs/design/` and `docs/design/assets/` (owner, 2026-12-09).
- Spec names in groups, such as `system/repo-structure`. Names are flat, one folder per domain (owner, 2026-12-09).
- `support/`, `unit/` and `cases/` for search's tests. They are all of one kind, so they group by area (owner, 2026-12-08).
- `results/` as the name of the retriever's output folders. `runs/`, `bench/` and `optimizer/` keep their names (owner, 2026-12-08).
- Search's eval results out of git. Done and reversed the same day: they are tracked (owner, 2026-12-11).
- `middleware/` and `lib/` in the gateway, a folder for the steps in the pusher, `ops/` in search. Each would have held fewer than three files.
- `design.md` and `tasks.md` in an OpenSpec change. The plan holds the steps.
- A new name for the `agent` package, which all three services share. Left for a plan of its own.

## How the spec changed

The spec was first committed on 2026-12-07 (`fe7bfd6`). Seven later commits edited it: `3ca3925`, `c9d4cee`, `2b92f74`, `931098c`, `eed5583`, `a06f3ec` and `de879fa`. Each one also edited the OpenSpec change `repo-structure`: its delta file for a rule, its proposal for a hand edit of the overview, the open questions or the sources. Stage 6 made three more hand edits, listed in the proposal the same way. No edit of the spec went around the change. The change is archived with the plan, as `openspec/changes/archive/2026-12-12-repo-structure/`.
