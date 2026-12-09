# Proposal

## Why

Stage 0 of `docs/plans/repo-structure.md` checked the layout spec against the code on 2026-12-08. The spec was written from file names, and seven of its rules and parts of its overview say something the code contradicts. The plan holds the evidence, the owner's answers and the steps.

## What Changes

Requirements, as deltas in `specs/system/repo-structure/spec.md`. Two only correct a fact; five change what a rule means. The owner approved all seven on 2026-12-08.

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

Stage 1 (2026-12-09) changes no requirement. Three edits to the open questions and the sources, applied by hand:

- Open questions: "The icon sprite" goes. The sprite lives in the frontend, beside the component that inlines it, and the build reads nothing from `assets/`.
- Open questions: "Design and assets" comes in. The owner put the design text in `docs/specs/design/` and all media in `assets/brand/`, as a first sort to revisit. The rules on `design/` and `assets/` stay as the target.
- Sources: the `@brand` alias is gone, and the owner's answers of 2026-12-09 are named.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `system/repo-structure`: seven requirements reworded to match the code, one of them renamed, as listed above.

## Impact

No code changes. Later stages of the plan are checked against the reworded rules: Stage 3 (the retriever's entry point and its output folders), Stage 5 (search's entry points, scripts and test grouping) and Stage 6 (the rule-by-rule pass).
