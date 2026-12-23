# Specs

The specs in this folder say how laiive behaves and is built today, one folder per domain. Read the relevant one before changing that part.

Three things are kept apart (owner, 2026-12-09):

- **Slow-moving sources** in `docs/`: the product direction in `docs/prd.md` and the design sources in `docs/design/`. They change with an initiative, not with a ticket.
- **The specs** in `openspec/specs/`: what is true today and must stay true.
- **Work in progress**: plans in `docs/plans/`, with `docs/ROADMAP.md`, and the spec deltas of each plan in `openspec/changes/`. Plans and changes are linked by name (see "Specs and plans").

Nothing links `docs/` to OpenSpec by itself. `openspec/config.yaml` names those paths in its `context`, which is how an agent writing an artifact finds them.

## The set

```text
docs/
├── prd.md                      # the product direction: problem, users, goals, non-goals, how success is measured
└── design/                     # brand and interface rules, tokens, media (see its README)

openspec/specs/                 # one folder per domain, flat
├── <capability>/               # one per thing a user can do
├── architecture/               # components, responsibilities, how they talk, where they run
├── dataflows/                  # what happens step by step in each flow
├── data-model/                 # what is stored where, in what shape, who owns it
├── principles/                 # the rules that guide every design decision
├── repo-structure/             # where each kind of file lives
├── frontend/                   # stack, structure, routing, data access, i18n, theming, tests
├── gateway/                    # stack, auth, routes, streaming, limits, errors
└── backend/                    # stack, pipeline stages, model use, tracing, evals
```

Each spec folder holds one `spec.md`. Only `repo-structure` is written so far; `docs/plans/specs.md` tracks the rest, `docs/prd.md` included.

## What a spec contains

Every spec is one file with two parts, so nothing about a topic lives anywhere else:

1. **Overview:** a short map. One diagram, a table, a few lines. It holds only what cannot be seen by reading the code, or what takes real digging across components to piece together.
2. **Requirements:** the rules, in OpenSpec format. Each requirement states what must hold, using SHALL or MUST, and has at least one scenario with WHEN and THEN. Requirements are what later changes are checked against.

Before writing a line, apply two questions: could Claude find this by reading the code, and would it go and look? If both are yes, leave it out. Dependency lists, version numbers, file listings and descriptions of what a function does stay in the code and the manifests.

```markdown
# <Title> Specification

## Purpose
Two or three sentences: the question this spec answers and who reads it.
Last verified: <date> against <commit>.

## Overview
<Diagrams, tables, description. What is not covered here, with links.>

## Requirements

### Requirement: <Name>
The <component> SHALL <rule>.
Why: <one line, when there is one>. Enforced by: <test | hook | deny rule>, when there is one.

#### Scenario: <Name>
- **WHEN** <condition>
- **THEN** <result>

## Open questions
- <Anything not confirmed from the code, or still undecided>

## Sources
- <Files and documents this spec was derived from>
```

The CLI accepts this shape (checked with OpenSpec 2.3.0 in strict mode on 2026-12-07): the "Overview", "Open questions" and "Sources" sections, which validation ignores and archiving leaves untouched. The overview never goes in a separate file. Capability names are flat, one folder per domain: the CLI also accepts nested names, and the owner dropped them on 2026-12-09. Validate with `openspec validate --all --strict`.

## Specs and plans

| Document | Holds | Lives in |
|---|---|---|
| Product direction | Vision, measures of success, problems to solve | `docs/prd.md` |
| Design sources | Brand and interface rules, tokens, media | `docs/design/` |
| Spec | What is true and must stay true | `openspec/specs/` |
| OpenSpec change | The spec deltas of one piece of work | `openspec/changes/`, then archived |
| Plan | One piece of work: why, steps, status | `docs/plans/`, then `done/` |
| Roadmap | The order and state of the plans | `docs/ROADMAP.md` |
| Decision record | Why a structural choice was made | `docs/adr/` |
| `CLAUDE.md` | Commands, conventions and traps | Root and each component |

Which work needs an OpenSpec change:

| Work | Plan | OpenSpec change |
|---|---|---|
| A feature that adds or changes behaviour | Yes | Yes |
| A change to the architecture, a dataflow, the data model or the stack | Yes | Yes |
| A fix where the spec was wrong or silent | Yes | Yes |
| A fix that restores what the spec already says | Yes | No |
| A refactor that changes no spec | Yes | No |

How the two stay in step:

1. The rules are requirements in `repo-structure`: one change per plan that changes a spec, with the plan's name, archived together with the plan. Read them there.
2. The change is two things only: `proposal.md` and the spec deltas under `specs/`. It has no `design.md` and no `tasks.md`; the CLI validates and archives it without them. The proposal is short: what changes in the specs, and a link to the plan for the why and the steps. It does not repeat the plan.
3. The spec deltas are written before implementation starts and are reviewed with the plan.
4. A delta carries requirements only. Edits to a spec's overview, open questions or sources are listed in the proposal and applied by hand when the change is synced.

## Rules

1. **Specs change only through an OpenSpec change.** The full rule is a requirement in `repo-structure`.
2. **One fact, one place.** A spec does not repeat commands from a `CLAUDE.md` or a README, the steps of a plan, or the reasoning of a decision record. It links to them. A convention is written in full once: in the spec if it needs a reason and a scenario, in the component's `CLAUDE.md` if one line is enough. The other place links to it.
3. **Behaviour and structure, not a code walkthrough.** Name components and responsibilities. Cite a file path only where a reader needs it.
4. **A requirement names what enforces it,** when a test, a hook or a deny rule does. A requirement that names nothing is checked in review only, and the spec's overview says so once (owner, 2026-12-09).
5. **Capability specs describe what a user can do and why,** never how it is built. The how belongs in `architecture`, `dataflows` and the three stack specs: `frontend`, `gateway`, `backend`.
6. **Unknowns are written down, not filled in.** Anything not confirmed from the code or by the owner goes under "Open questions".
7. **Under 300 lines each.** A spec that outgrows this is split. The one accepted exception is `repo-structure` (owner, 2026-12-07): it is a list of 41 rules.
8. **No secrets and no real user data,** including in examples and diagrams.
9. **Specs are read on demand.** No `CLAUDE.md` imports a spec with `@`. `CLAUDE.md` and path-scoped rules only point to the spec to read.
10. **Specs are what work is reviewed against.** When a plan is finished, the diff is checked against the requirements its OpenSpec change added or modified.

## Read before you change

| If you are changing | Read first |
|---|---|
| What the product is for, or what to build next | `docs/prd.md` |
| A colour, a font, a piece of copy or a screen layout | `docs/design/` |
| What a user can do, or how a feature behaves | The spec of that capability |
| How a request moves between components, or adding a component | `architecture`, `dataflows` |
| A table, a graph node or relationship, or the wire protocol | `data-model` |
| Anything under `frontend/` | `frontend` |
| Anything under `services/gateway/` | `gateway` |
| A pipeline stage, a prompt, a model call or an eval | `backend` |
| Where a file goes, or adding a folder | `repo-structure` |
| Anything that feels like a new pattern | `principles` |
