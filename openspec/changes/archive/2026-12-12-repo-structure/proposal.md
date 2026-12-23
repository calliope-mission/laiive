# Proposal

## Why

Stage 0 of `docs/plans/repo-structure.md` checked the layout spec against the code on 2026-12-08. The spec was written from file names, and seven of its rules and parts of its overview say something the code contradicts. The plan holds the evidence, the owner's answers and the steps.

## What Changes

Requirements, as deltas in `specs/repo-structure/spec.md`. Two only correct a fact; five change what a rule means. The owner approved all seven on 2026-12-08.

- **Both protocol sides change together** (fact): the Python side is three modules, `protocol.py`, `cards.py` and `checks.py`, not one.
- **Scripts live in agent/scripts** (fact): the rule is for the Python services. The gateway keeps `services/gateway/scripts/`, as its tree in the overview already shows.
- **One Fly config per deployed service**: the rule covers the Redis app and allows a deploy script beside the configs. This settles the spec's open question.
- **Model calls live in agent packages**: `services/shared/` holds four model calls that two services share, each taking its client from the caller. The rule allows exactly that and nothing wider.
- **One entry point into the agent logic**: `graph.py` is the graph access in the pusher and in search, not an entry point. The rule narrows to the retriever's chat turn.
- **Generated output goes in results**, renamed **Generated output has its own folder**: a runner writes into a folder that holds generated files only. `results/` is the name inside a study; the retriever's `evals/runs/`, `evals/bench/` and `evals/optimizer/` keep theirs.
- **Test sub-folders start above twenty files**: a service whose tests are all of one kind groups them by area, such as `tests/pipeline/`, and creates no `cases/` folder.

Overview, open questions and sources. A delta carries requirements only, so these are applied by hand when the change is synced:

- Purpose: the "Last verified" line names the check of 2026-12-08 and drops "not yet checked against the code".
- Top level tree: add `.github/` (the pull request template, no workflows), `supabase/tests/` and one line for the tool config files at the root.
- Components table: the column becomes "Role", and five roles say what the code does. Gateway: also the admin console's data, chat feedback and the trace inbox. Retriever: also lookups by id or name and speech to text. Pusher: also edits to events, venues and artists. Search: sweeps and the city discovery pipeline, in a local Docker only. Shared: also the only graph write path.
- Python service shape: `pipeline.py` is the retriever's entry point for a chat turn; `graph.py` is the graph access of the pusher and of search.
- Wire protocol: the Python side is three modules; the TypeScript side is read by the frontend only, through the `@shared` alias; the parity test compares field names for 17 models and the event names.
- Evals and tests: the study tree names `results/` as the default and the retriever's three folders as kept; the tests tree shows the grouping by area beside `support/`, `unit/` and `cases/`.
- Open questions: the two settled ones go. The ones Stage 0 found and the owner left open come in: the token files nothing reads (the rule stays as the target, a plan of its own wires the app), where the icon sprite lives, the eight TypeScript interfaces with no Python model, and the calls at run time that go back to the gateway.
- Sources: the files read in Stage 0.

Stage 1 (2026-12-09). The owner set the shape of `docs/` and `openspec/` in the document "Repository Layout: Docs, Specs and Changes". Four requirements follow it, as deltas:

- **Design holds text only**: the folder is `docs/design/`, not a top-level `design/`. Its own files are text; media sits in `docs/design/assets/`.
- **Assets hold media only**: the folder is `docs/design/assets/`, not a top-level `assets/`.
- **Token files are source files**: the token files are in `docs/design/`.
- **The frontend spec links to design**: it links to `docs/design/`, and the spec is named `frontend`, not `stack/frontend`.

The capability itself is renamed from `system/repo-structure` to `repo-structure`: specs are one folder per domain, with no `prd/`, `system/` and `stack/` groups. The folder and this change's delta folder moved; no requirement text names the capability.

The owner also asked for a spec that is shorter and reads easily (2026-12-09). No rule changes meaning:

- Four pairs of rules that said one thing in two become one rule each, so 45 requirements become 41. **Sub-folders start at three files** takes in "Gateway folders start at three modules". **Feature files stay in the feature** takes in "Shared files live in shared folders". **Both protocol sides change together** takes in "The parity test passes before merge". **A spec-changing plan has one change** takes in "A plan that changes no spec has no change". Each kept rule carries both scenarios; the four others are removed, each with its reason.
- The line "Enforced by: review only" leaves 39 requirements. The overview says once that every rule is checked in review. A rule that a test or a hook checks keeps its line: the parity test and the large-file hook.

So the delta file restates 40 of the 41 requirements. Only "Large files are not committed as they are" is as it was.

Overview, open questions and sources, applied by hand:

- A line on how to read the spec, and under each tree the names of its rules, so the overview alone gives the rules in plain words. A "Deploy and database" part names the last two.
- Top level tree: `assets/` and `design/` go. `docs/` shows `prd.md`, `design/` and the how-to documents; `openspec/specs/` is one folder per domain.
- Design and assets tree: one tree, `docs/design/` with `brand.md`, `ux.md`, `tokens.json` and `assets/`.
- Open questions: "The icon sprite" goes; the sprite lives in the frontend beside the component that inlines it. "Token files" names the target, one `tokens.json` in DTCG format, and the two CSS files that stand in for it. "The product direction" comes in: `docs/prd.md` is not written yet.
- Sources: the `@brand` alias is gone; the owner's answers and document of 2026-12-09 are named.

Stage 2 (2026-12-09). No requirement changes. One overview edit, applied by hand:

- Gateway shape tree: `scripts/` goes. The gateway's one script, a hand-run live check, is deleted with the owner's OK, so the folder no longer exists. "Scripts live in agent/scripts" still says where a gateway script goes when there is one.

Stage 4 (2026-12-11). No requirement changes. One overview edit, applied by hand:

- Frontend shape tree: four comment lines say what the code decided. `chat/` no longer lists the composer, the event cards and audio: the promoter's submit page uses the composer and the microphone, and the saved page uses the event card, so they are shared. `api/` is "shared calls only: the client, streaming, and calls two features make", which is what "Feature files stay in the feature" already says of a file two features use. `admin/` and `pro/` show their own API calls in an `api/` sub-folder.

Stage 4 follow-ups (2026-12-11). No requirement changes. One overview edit, applied by hand:

- Frontend shape tree: two comment lines. `chat/` shows its own API calls in an `api/` sub-folder, like `admin/` and `pro/`. `admin/` names its two new sub-folders: the number tabs in `tabs/`, the review screens in `reviews/`.

Stage 6 (2026-12-12). No requirement changes. Three edits outside the requirements, applied by hand:

- Purpose: the "Last verified" line names the rule-by-rule check of 2026-12-12. The plan is finished, so the sentence about it says where the record of that check is, and names the decision record.
- Top level tree: `ruff.toml` joins the line of tool config files. The ruff update of Stage 5's follow-ups added the file.
- Sources: the plan is named at its place in `docs/plans/done/`, and `docs/adr/0001-repo-structure.md` comes in.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `repo-structure` (was `system/repo-structure`): seven requirements reworded to match the code, one of them renamed, four moved to the owner's layout of 2026-12-09, and four pairs merged, as listed above. 45 requirements become 41.

## Impact

Stage 0 changed no code. Stage 1 moved the design files and the media, and one frontend import. Stage 2 moved the gateway's six route modules into `src/routes/`. Stage 3 grouped the retriever's steps, scripts and tests in folders. Stage 4 moved 62 frontend files into five feature folders and the shared folders, and its follow-ups moved 38 more inside them. Stage 5 renamed five modules of search, moved its two scripts into `agent/scripts/` and its sixteen pipeline tests into `tests/pipeline/`, deleted its two spike scripts and the spike folder of its test fixtures (the six files that tests read stay, one level up), and moved what its eval runners write into `results/` folders. Stage 6 wrote the last two component files and the decision record, deleted the pusher's empty root `__init__.py` and moved the model list of the retriever's bench out of its output folder. Three stages are checked against the reworded rules: Stage 3 (the retriever's entry point and its output folders), Stage 5 (search's entry points, scripts and test grouping) and Stage 6 (the rule-by-rule pass).
