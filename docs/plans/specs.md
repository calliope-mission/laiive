---
status: active
step: foundation
next: step 1, docs/prd.md, in a fresh session
---
# Specs

Set up OpenSpec and write the specs described in `openspec/README.md`, one per session, each derived from the code or from me and reviewed before the next one starts.

## Status

| # | Step | When | Status | Branch | Notes |
|---|---|---|---|---|---|
| 0 | Set up OpenSpec | First of everything | done | `docs/specs-0-setup` | Reviewed 2026-12-07. The root draft was deleted on 2026-12-09 |
| 1 | `docs/prd.md` | After step 0 | todo | `docs/spec-prd-overview` | |
| 2 | PRD capability list | After step 1 | todo | `docs/spec-prd-list` | Adds one row per capability |
| 3 | `architecture` | After Stage 0 of the repository-structure plan | todo | `docs/spec-architecture` | |
| 4 | `dataflows` | After step 3 | todo | `docs/spec-dataflows` | |
| 5 | `data-model` | After step 3 | todo | `docs/spec-data-model` | |
| 6 | `principles` | After steps 3 to 5 | todo | `docs/spec-principles` | |
| 7 | `gateway` | After the gateway stage is merged | todo | `docs/spec-gateway` | |
| 8 | `backend` | After the retriever and search stages are merged | todo | `docs/spec-backend` | |
| 9 | `frontend` | After the frontend stage is merged | todo | `docs/spec-frontend` | |
| 10 | Wire specs and plans together | Last | todo | `docs/specs-10-wiring` | |

Why this order: PRD and system specs describe behaviour and components and barely mention file paths, so they come first and inform the restructuring. The stack specs are full of file paths, so each waits until its files have moved. PRD capability specs (the rows step 2 adds) can be written at any point after step 2.

## 0. Set up OpenSpec

- [x] 1. Run `openspec --version`. If it is missing, ask me before installing it (`npm install -g @fission-ai/openspec@latest`, Node.js 20.19 or later).
- [x] 2. Run `openspec init --help`, then initialise it for Claude Code only. Leave the skills and commands it generates where it puts them. If it creates or changes a `CLAUDE.md`, show me.
- [x] 3. Test these four things in a scratch spec and a scratch change, validate with the strictest mode of the CLI, and report the results before going on:
   - nested capability folders such as `openspec/specs/system/architecture/spec.md`
   - an "Overview" section with diagrams and tables inside `spec.md`, next to "Purpose" and "Requirements", plus the "Open questions" and "Sources" sections
   - a `README.md` directly inside `openspec/`
   - the smallest change the CLI accepts: can a change consist of a short proposal and spec deltas only, with the steps left to the plan?
- [x] 4. From the results, propose the conventions: flat or nested names; where the overview sits (its own section in `spec.md`, or inside "Purpose" if the CLI rejects extra sections, never a separate file); the shape of a plan-linked change. Wait for my approval, then update `openspec/README.md` to match and delete the scratch files.
- [x] 5. Move `openspec-README.md` from the repository root to `openspec/README.md`, and this file to `docs/plans/specs.md`. Reshape this plan to the project's plan format and register it as the roadmap workflow requires.
- [x] 6. Fill `openspec/config.yaml` with a short project context: what laiive is, the components, the stack in one line each, and the rule that plans live in `docs/plans/` and a change's proposal links to its plan.
- [x] 7. Convert `repo-structure.md` from the repository root into `openspec/specs/system/repo-structure/spec.md` in the agreed format: trees and tables go in the overview, each numbered rule becomes a requirement with at least one scenario. Do not change the meaning of any rule. Validate it, show me, then delete the original file.
  - [x] Delete `repo-structure.md` from the root. The owner said "later" on 2026-12-07 and "the OpenSpec spec only" on 2026-12-09; it was never committed.

Note: the layout spec states the target layout. The repository-structure plan tracks how far the code complies with it.

### Decisions (step 0, 2026-12-07)

- OpenSpec 2.3.0 was already installed. `openspec init --tools claude --scope project` left `CLAUDE.md` alone, added seven `openspec*` skills under `.claude/skills/` and wrote the same seven to `.agents/skills/`, which is git-ignored and stays local.
- The four tests ran in a scratch project outside the repository, so there were no scratch files to delete here. All four passed `openspec validate --all --strict`, and an archive kept the extra sections. Strict mode does reject a requirement with no scenario.
- Conventions (owner): nested names; the overview is its own section in `spec.md`; a plan-linked change is `proposal.md` plus spec deltas only.
- The CLI says its own spec merge on archive is "in maintenance mode" and points agents to the `openspec-archive-change` skill. Step 10 decides which one the plan workflow uses.
- Roadmap step (owner): `foundation`. The Status section of `docs/ROADMAP.md` is generated; the owner runs `/roadmap` to list this plan.
- The layout spec is over the 300-line limit and the owner accepted that: 45 rules, one requirement each. `openspec/README.md` rule 7 names the exception.
- Owner's corrections to the layout spec: the `tests/` folder rule covers the Python services and the gateway, and the frontend's `test/` holds only shared helpers; the three large-file exclusions already in `.pre-commit-config.yaml` stand, and a new one needs a decision record; git-ignored tool folders such as `.agents/` are outside the layout; requirements keep no "Why" where the source gave none.
- One fact, one place: the rules on plans and OpenSpec changes live in the layout spec; `openspec/README.md` links to them and keeps only the shape of a change and "deltas before implementation".
- Left open in the spec for Stage 0 of the repository-structure plan: the check against the code, and whether "one Fly config per deployed service" covers the Redis config and the secrets script.
- Step 0 is committed as `fe7bfd6`, not pushed. The secrets hook read the content hash in `.claude/skills/openspec/SKILL.md` (`references:` in the front matter) as a key; the line carries `# pragma: allowlist secret`. `openspec update` may rewrite the file and drop the mark, and the hook then fails on that line again.
- `repo-structure-plan.md` is still in the root, staged and uncommitted, with no front matter. The owner decides whether it moves to `docs/plans/`.
- The working tree was not clean at the start (the owner's staged brand and design files). The owner said to carry on; commits on this branch name their paths.

### Decisions (owner, 2026-12-09)

The owner's document "Repository Layout: Docs, Specs and Changes" replaces two of the conventions above. Applied in Stage 1 of `docs/plans/done/repo-structure.md`.

- Spec names are flat, one folder per domain. The `prd/`, `system/` and `stack/` groups are dropped, and `system/repo-structure` is now `repo-structure`. Steps 3 to 9 keep their content under the flat names.
- The product direction is a plain document, `docs/prd.md`, not the spec `prd/overview`. Step 1 writes it. The capability specs of step 2 sit directly in `openspec/specs/`.
- Unchanged: plans stay in `docs/plans/`, and a change is `proposal.md` plus spec deltas, with no `design.md` and no `tasks.md`.
- The layout spec is the one rulebook for how the repository grows, and it is shorter: 41 rules, not 45, after four pairs were merged. A requirement names its enforcement only when a test, a hook or a deny rule checks it; the overview says once that the others are checked in review. This replaces "every requirement is marked" of 2026-12-07 and holds for every spec written from now on (`openspec/README.md`, rule 4).

## What goes into every spec

Each content list below is a ceiling, not a checklist to fill. For every item apply the two questions from `openspec/README.md`: could Claude find this by reading the code, and would it go and look? Write the item only if the answer to one of them is no. Leave out dependency lists, version numbers, file listings and descriptions of what a function does.

## 1. docs/prd.md

This is the top of the product requirements, and most of it is not in the code. Build it with me:

1. Draft what you can from the README, `docs/ROADMAP.md`, the brand documents and the finished plans.
2. Interview me about what you cannot find, a few questions at a time, until you could write the overview: the problem laiive solves, who it is for, what success looks like and how it is measured, what laiive deliberately does not do, and what matters most in the next months.
3. Write `docs/prd.md` after my answers: the vision, the problem, users and their goals, scope and non-goals, success measures, then one section per initiative. It is a plain document, not an OpenSpec spec, so it has no requirements. A product-wide rule that needs a scenario, for example languages supported or what is free and what is paid, goes into a capability spec.

## 2. PRD capability list

1. From the frontend pages and routes, the gateway routes, the service APIs and the roadmap, list what a user can do, grouped by kind of user (visitor, promoter or organisation, admin).
2. Propose a set of capabilities, each with a short name, one sentence, and the user it serves. Aim for a set small enough to maintain.
3. After I approve the list, add one row per capability to the status table. Do not write them in this step.

Each capability spec, when its row comes up, contains:

1. **Overview:** who uses it, what they are trying to achieve, the main path in a few steps, and what is out of scope.
2. **Requirements:** what the user can do and what the product guarantees, in terms a user would recognise, with scenarios for the main path, the important variations and the failure cases.
3. Nothing about how it is built. Link to `dataflows` for that.

## 3. architecture

Overview:

1. **Context:** who uses the system and which outside systems it depends on (model providers, search and scraping providers, hosting, auth, databases).
2. **Component diagram:** frontend, gateway, retriever, pusher, search, shared library, and each data store.
3. **One paragraph per component:** its responsibility and what it owns.
4. **How components talk:** for each connection, the direction, the protocol, whether it is synchronous, streamed or scheduled, and how the caller is authenticated.
5. **Data stores:** what each holds and which component may write to it.
6. **Deployment:** what runs where, from the deploy configs and compose files, including anything that scales to zero or runs on a schedule.
7. **Cross-cutting concerns:** authentication and roles, request identifiers and tracing, configuration, rate limiting, languages.
8. **Known limits and risks.**

Requirements: the boundaries. What each component must and must not do, which component may write to which store, and how components may depend on each other.

## 4. dataflows

One section per flow. Find the flows in the code; expect at least:

- a visitor asks a question in the chat and gets a streamed answer
- a promoter submits or edits an event
- a city sweep or discovery run collects events from the web
- an admin reviews extracted events or answers
- sign-in, and how a user becomes a promoter or joins an organisation
- feedback, traces and eval records

Overview, per flow: the trigger, a sequence diagram, the steps component by component, the stores read and written, where a model is called and what it decides, and which personal data moves through it.

Requirements, per flow: what must always hold, with scenarios for the normal path and for failure (timeouts, retries, partial results, what the user sees).

## 5. data-model

Overview:

1. **The event graph:** node types, relationships, key properties, indexes including vector indexes.
2. **The relational database:** each table from `supabase/migrations/`, its purpose and owner.
3. **The wire protocol:** the message types exchanged between the services and the TypeScript code.
4. **Identifiers:** how a user, an organisation, a venue and an event are identified across stores.
5. **Lifecycle:** how an event moves from discovered or submitted, through review, to published, and how it is corrected or removed.

Requirements: identity and deduplication rules, access rules, the rule that keeps both sides of the wire protocol in step, and the rule that merged migrations are never edited.

## 6. principles

Principles are mine to decide, so this spec is built differently:

1. Collect candidate principles from the root `CLAUDE.md`, the service READMEs, the titles and conclusions of plans in `docs/plans/done/`, and patterns that repeat in the code.
2. Present them as a list. For each: the principle in one sentence, the evidence, and whether the code follows it everywhere.
3. Ask me to accept, reword or reject each one. Do not write the spec until I have answered.
4. Write ten to fifteen principles at most, each as a requirement: the rule, why it exists, what it rules out, how it is enforced, and a scenario showing it applied.
5. Where an accepted principle is broken somewhere in the code, list the place under "Open questions" as a possible plan.

## 7. gateway

Overview:

1. **Stack decisions:** the choices that were deliberate, what must not be introduced, and why. Versions and dependency lists stay in the manifest.
2. **Request lifecycle:** the order in which a request passes through authentication, rate limiting, logging and routing.
3. **Authentication and roles:** how a token is verified, which roles exist, how a route declares what it requires.
4. **Route groups:** for each, its purpose and whether it is handled locally or proxied to a service.
5. **Proxying and streaming:** how requests reach the Python services, how streamed responses are relayed, how the gateway authenticates itself to the services.
6. **Limits:** rate limits, quotas, timeouts, payload sizes.
7. **Errors:** the error shape returned to the frontend and how upstream failures are mapped.

Requirements: the conventions a new route must follow, the auth rules, and the rule that the gateway never calls a model.

## 8. backend

Overview, shared part:

1. **Stack decisions:** the choices that were deliberate (web framework, agent and model libraries, orchestration, graph and vector access), what must not be introduced, and why. Versions and dependency lists stay in the manifests.
2. **Service anatomy:** what the entry point, stages, tools, clients and scripts are for, referring to `repo-structure` for locations.
3. **Model use:** which models are used for which task, how a model is chosen, how prompts are stored, how outputs are validated, and what is deliberately computed in code and not by a model.
4. **Configuration,** by variable name only.
5. **Errors, retries and timeouts.**
6. **Tracing and logging.**
7. **Testing and evals:** the kinds of tests and what each eval suite measures.

Overview, per service (retriever, pusher, search): its purpose in two sentences, a pipeline diagram stage by stage, each stage's input, output and whether it calls a model, and what each script and scheduled flow is for.

Requirements: the invariants each stage guarantees, the rules for adding a stage or a model call, and what must be run before a prompt or model change.

## 9. frontend

Overview:

1. **Stack decisions:** the choices that were deliberate (framework, build tool, styling, test tools), what must not be introduced, and why. Versions and dependency lists stay in the manifest.
2. **Structure:** the feature folders and the shared folders, referring to `repo-structure` for the rules.
3. **Routing and access:** the routes, which roles each requires, and how that is enforced.
4. **Data access:** how the app calls the gateway, how streamed answers are consumed, how errors are shown.
5. **State:** where state lives and what is persisted in the browser.
6. **Languages:** how translations work and how a language is chosen.
7. **Theming and brand:** how the tokens in `docs/design/` reach the app, light and dark modes, accessibility checks.
8. **Testing:** the kinds of tests and the helpers.

Requirements: the conventions a new page, component or API call must follow, including translations, access rules, accessibility and tests.

## 10. Wire specs and plans together

1. Add the "Read before you change" table from `openspec/README.md` to the root `CLAUDE.md`, as plain pointers. Do not import specs with `@`, because imported files load in every session.
2. Propose one path-scoped rule per area in `.claude/rules/` that loads only when Claude works on matching files and says which spec to read first, for example a rule scoped to `services/gateway/**` that points to `gateway`.
3. Propose a review step for finished plans: a subagent that did not write the code checks the diff against the requirements the plan's OpenSpec change added or modified, confirms each one is implemented and its scenarios are tested, reports gaps that affect correctness, and skips style.
4. Propose how the plan workflow links to OpenSpec: a "Specs affected" section in the plan format naming the OpenSpec change, and how the `roadmap` skill and the plan hooks could remind about creating the change and about archiving it when the plan moves to `done/`. Change the workflow only after I approve.
5. Check that no spec repeats a command from a `CLAUDE.md` or a README, or the steps of a plan, and that no convention is written in full in two places. Replace repeats with links.
6. Collect every "Open questions" entry from all specs into one list and propose which ones deserve a plan.
7. Close this plan as the workflow requires.
