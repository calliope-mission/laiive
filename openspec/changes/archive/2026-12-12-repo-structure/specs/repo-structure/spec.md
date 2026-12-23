## MODIFIED Requirements

### Requirement: New top-level directories need a decision record
A top-level directory that the tree in the overview does not list SHALL NOT be added without a decision record.

#### Scenario: A new top-level folder
- **WHEN** a change adds a top-level directory that is not in the tree
- **THEN** a decision record for it exists in `docs/adr/`

### Requirement: Directories hold real content
A directory SHALL exist only when it holds real content. `contracts/`, `packages/`, `infra/` and a top-level `tests/` are deliberately absent and MUST NOT be created until there is something to put in them.

#### Scenario: An empty placeholder
- **WHEN** a change would add `infra/` with nothing to put in it
- **THEN** the directory is not created

### Requirement: Sub-folders start at three files
A sub-folder SHALL be introduced only when it will hold at least three files. Smaller groups stay flat. Folders that already exist stay as they are. In the gateway this covers `middleware/` and `lib/`: neither is added before there are three modules of that kind.

#### Scenario: Two related files
- **WHEN** two new files form a group
- **THEN** they stay in the parent folder and no sub-folder is added

#### Scenario: Two middleware modules
- **WHEN** the gateway has two middleware modules
- **THEN** they stay at the top of `src/`

### Requirement: Dependencies point one way
Dependencies SHALL point one way: `frontend` → `gateway` → Python services → `shared`.

#### Scenario: An import against the direction
- **WHEN** a module in `services/shared/` would import from a Python service, or a Python service from the gateway
- **THEN** the change is rejected

### Requirement: Services do not import each other
A service SHALL NOT import code from another service. Code needed by two services MUST move to `services/shared/laiive_shared/`.

#### Scenario: A helper two services need
- **WHEN** the pusher needs a helper that lives in the retriever
- **THEN** the helper moves to `services/shared/laiive_shared/` and both services import it from there

### Requirement: Shared is a library
`services/shared/` SHALL be a library. It has no Dockerfile and no Fly config.

#### Scenario: Deploy files for shared
- **WHEN** a change adds a Dockerfile or a Fly config for `services/shared/`
- **THEN** the change is rejected

### Requirement: The gateway never calls a model
The gateway MAY hold account and organisation logic. It SHALL NOT call a model.

#### Scenario: A gateway feature that needs a model
- **WHEN** a gateway feature needs the answer of a model
- **THEN** gateway code does not make the model call

### Requirement: Model calls live in agent packages
A model client SHALL be built only inside a Python service's `agent/` package. A model call SHALL happen there too, with one exception: a call that two services need MAY live in `services/shared/laiive_shared/`, and it MUST take its client from the caller.

#### Scenario: A new model call
- **WHEN** new code calls a model for one service
- **THEN** that code is inside `services/<service>/agent/`

#### Scenario: A model call two services need
- **WHEN** a function in `services/shared/laiive_shared/` calls a model
- **THEN** the calling service passes the client, and the shared module builds no client and reads no key

### Requirement: One entry point into the agent logic
A chat turn SHALL enter the retriever's agent logic through `pipeline.py`. A step module MUST NOT be called from `api.py` to answer a chat turn. The pusher and search have no single entry module: a handler calls the module that owns the work, and `graph.py` in both is the graph access, not an entry point.

#### Scenario: A handler that needs one step
- **WHEN** a chat handler in the retriever's `api.py` needs what a step module does
- **THEN** it calls the entry-point module, not the step module

#### Scenario: A lookup that is not a chat turn
- **WHEN** a retriever route only reads the graph by id or by name
- **THEN** it may use the query builders directly, without going through `pipeline.py`

### Requirement: Scripts live in agent/scripts
Scripts SHALL live in `agent/scripts/` in every Python service. `ops/` and `evals/` under it are created only in a service that has at least three scripts of that kind. The gateway keeps its scripts in `services/gateway/scripts/`.

#### Scenario: Two maintenance scripts
- **WHEN** a service has two data maintenance scripts
- **THEN** they sit directly in `agent/scripts/` and there is no `ops/` folder

### Requirement: No near-duplicate module names
Two modules in one service SHALL NOT share a name or a near-name, such as `discovery.py` and `discover.py`. When an old and a new implementation coexist, the old one MUST be removed or renamed so its status is obvious.

#### Scenario: A new implementation beside the old one
- **WHEN** a new implementation is added while the old module still exists
- **THEN** the old module is removed, or renamed so that its status is obvious

### Requirement: Spikes do not stay
One-off experiments ("spikes") SHALL NOT live in `scripts/` or `tests/fixtures/`. When they are finished they are deleted, or kept as an eval suite if they are still useful.

#### Scenario: A finished spike
- **WHEN** a spike is finished
- **THEN** it is deleted, or it becomes an eval suite

### Requirement: Route handlers live in routes
In the gateway, a module that defines route handlers SHALL live in `src/routes/`. Everything else stays at the top of `src/`.

#### Scenario: A new route group
- **WHEN** a new route group is added to the gateway
- **THEN** its module is created in `src/routes/`

### Requirement: Feature files stay in the feature
A frontend file used by one feature SHALL live in that feature's folder, including its API calls, fixtures and tests. A file used by two or more features SHALL live in a shared folder (`components/`, `api/`, `lib/`, `hooks/`).

#### Scenario: An API call for one feature
- **WHEN** an API call is used only by the admin console
- **THEN** it lives under `admin/`, not under `api/`

#### Scenario: A component gains a second user
- **WHEN** a component in `chat/` starts to be used by `pro/`
- **THEN** it moves to `components/`

### Requirement: Frontend tests sit beside their file
A frontend test file SHALL sit next to the file it tests. The frontend's `test/` folder holds only shared test helpers.

#### Scenario: A test for a chat file
- **WHEN** a test is written for a file in `chat/`
- **THEN** the test file is in the same folder as that file

### Requirement: Features do not import each other
A frontend feature folder SHALL NOT import from another feature folder. If it needs to, the imported file is shared and MUST move.

#### Scenario: A feature needs another feature's file
- **WHEN** `account/` needs a file that lives in `auth/`
- **THEN** the file moves to a shared folder and both features import it from there

### Requirement: Both protocol sides change together
A change to one side of the wire protocol SHALL change the other side in the same commit. The Python side is every model the parity test mirrors, in `protocol.py`, `cards.py` and `checks.py`. The parity test SHALL pass before the change is merged.
Enforced by: test (`services/shared/tests/test_ts_contract.py`).

#### Scenario: A new field
- **WHEN** a field is added to a mirrored model in `protocol.py`, `cards.py` or `checks.py`
- **THEN** the same commit adds it in `protocol.ts`

#### Scenario: The two sides differ
- **WHEN** the parity test fails on a change
- **THEN** the change is not merged

### Requirement: Model-calling services have evals
Every service that calls a model SHALL have an `evals/` folder.

#### Scenario: A first model call
- **WHEN** a service gains its first model call
- **THEN** the service has an `evals/` folder

### Requirement: Prompt and model changes run the evals
A change to a prompt, a model or a tool definition SHALL come with a run of that service's evals.

#### Scenario: A prompt change
- **WHEN** a prompt in the retriever changes
- **THEN** the retriever's evals are run for that change

### Requirement: Generated output has its own folder
Generated output SHALL NOT sit beside inputs or truth files. A runner writes into a folder that holds generated files only: `results/` inside a study, or a folder named for the kind of run, such as the retriever's `evals/runs/`, `evals/bench/` and `evals/optimizer/`.

#### Scenario: A study's runner writes output
- **WHEN** the runner of a study generates files
- **THEN** it writes them under that study's `results/` folder

#### Scenario: A runner that already has an output folder
- **WHEN** a runner writes to a folder that holds generated files only, such as `evals/runs/`
- **THEN** the folder keeps its name

### Requirement: Service tests live in their component
Tests of a Python service or of the gateway SHALL live inside the component they test, in a folder named `tests/`.

#### Scenario: A new pusher test
- **WHEN** a test is added for the pusher
- **THEN** it goes under `services/pusher/tests/`

### Requirement: Test sub-folders start above twenty files
A service with more than twenty test files SHALL group them in sub-folders. A service with tests driven by `evals/datasets/` uses `support/`, `unit/` and `cases/`. A service whose tests are all of one kind groups them by area instead, such as `tests/pipeline/`. Smaller services keep `tests/` flat.

#### Scenario: A small service
- **WHEN** a service has twenty test files or fewer
- **THEN** its `tests/` folder stays flat

#### Scenario: A service with one kind of test
- **WHEN** a service has more than twenty test files and none is driven by `evals/datasets/`
- **THEN** its tests are grouped in folders named after the area they test, and no `cases/` folder is created

### Requirement: A spec-changing plan has one change
A plan that changes anything a spec states SHALL have one OpenSpec change under `openspec/changes/` with the same name as the plan. The change carries the spec deltas and points to the plan for the why and the steps. A plan that changes no spec, such as a fix that restores specified behaviour or a refactor, SHALL have no OpenSpec change.

#### Scenario: A plan changes a requirement
- **WHEN** a plan named `foo` changes something a spec states
- **THEN** `openspec/changes/foo/` holds the spec deltas and points to `docs/plans/foo.md`

#### Scenario: A refactor
- **WHEN** a refactor plan changes nothing a spec states
- **THEN** nothing is created under `openspec/changes/` for it

### Requirement: The change is archived with the plan
When a plan is finished, its OpenSpec change SHALL be archived in the same commit or pull request that moves the plan to `docs/plans/done/`.

#### Scenario: A plan is finished
- **WHEN** a plan moves to `docs/plans/done/`
- **THEN** the same commit or pull request archives its OpenSpec change

### Requirement: Specs change only through changes
A spec SHALL be changed only through an OpenSpec change, never by editing `openspec/specs/` directly, except when a spec is first written.

#### Scenario: A correction to a committed spec
- **WHEN** a spec that is already committed needs a correction
- **THEN** the correction is made as an OpenSpec change

### Requirement: History is not edited
Files in `docs/plans/done/` and archived changes are history and SHALL NOT be edited, even when paths they mention change.

#### Scenario: A finished plan names a moved file
- **WHEN** a file moves and a finished plan mentions its old path
- **THEN** the finished plan is left as it is

### Requirement: Structural decisions are recorded
A structural decision, and every exception to this spec, SHALL be recorded as a numbered file in `docs/adr/`.

#### Scenario: An exception to a rule
- **WHEN** a change needs an exception to a rule in this spec
- **THEN** a numbered file in `docs/adr/` records the exception

### Requirement: How-to documents live in docs
How-to documents (development setup, deployment) SHALL live in `docs/`.

#### Scenario: A new setup guide
- **WHEN** a setup guide is written
- **THEN** it is a file in `docs/`

### Requirement: CLAUDE.md files stay short and distinct
Each `CLAUDE.md` SHALL stay under 200 lines and SHALL NOT repeat another one. Every command in it has been run from that directory.

#### Scenario: A new command in a component's CLAUDE.md
- **WHEN** a command is added to a component's `CLAUDE.md`
- **THEN** it has been run from that component's directory

### Requirement: Guidance uses the mechanism that fits
Guidance SHALL use the mechanism that fits: a fact or convention goes in a `CLAUDE.md`; a procedure with several steps is a skill; a self-contained task with noisy output or restricted tools is a subagent; something that must never happen is a deny rule in `settings.json`; something that must always happen is a hook.

#### Scenario: Something that must never happen
- **WHEN** new guidance says something must never happen
- **THEN** it is added as a deny rule in `.claude/settings.json`

### Requirement: The harness lives at the root
The Claude Code harness SHALL live only at the repository root, and sessions SHALL start from the repository root.
Why: project settings and hooks are read from the directory the session starts in.

#### Scenario: A hook for one component
- **WHEN** a component needs a hook
- **THEN** the hook is registered in the root `.claude/`, not in a `.claude/` inside the component

### Requirement: No secrets in harness files
A settings file or a `.mcp.json` SHALL NOT contain a secret.

#### Scenario: An MCP server that needs a key
- **WHEN** an MCP server needs a key
- **THEN** the key is not written in `.mcp.json` or in a settings file

### Requirement: Development agents and product agents stay apart
`.claude/agents/` SHALL hold development subagents only. The product's own agents live in the services' `agent/` packages.

#### Scenario: A new product agent
- **WHEN** a new agent of the product is written
- **THEN** it goes in a service's `agent/` package, not in `.claude/agents/`

### Requirement: OpenSpec's generated files stay put
Skills and commands generated by OpenSpec SHALL stay where the tool puts them.

#### Scenario: The tool writes skills
- **WHEN** `openspec init` or `openspec update` writes skills or commands
- **THEN** they are not moved or renamed

### Requirement: Design holds text only
The files directly in `docs/design/` SHALL be text only: the rules of the brand and the interface, and the tokens. It is the one place a font, a colour or a component rule is defined. Media sits in `docs/design/assets/`.

#### Scenario: A new brand colour
- **WHEN** a colour is added to the brand
- **THEN** it is defined in `docs/design/` and nowhere else

### Requirement: Assets hold media only
`docs/design/assets/` SHALL hold media only: logos, icons, images, mockups and videos kept as references. Nothing in the build reads them.

#### Scenario: A build step needs a file
- **WHEN** a build step needs a file
- **THEN** it does not read it from `docs/design/assets/`

### Requirement: Token files are source files
The frontend SHALL read the design tokens from the token files in `docs/design/`. They are source files, so changing them changes the app.

#### Scenario: A token value changes
- **WHEN** a value changes in a token file in `docs/design/`
- **THEN** the app shows the new value

### Requirement: The frontend spec links to design
The frontend spec SHALL link to `docs/design/` and SHALL NOT repeat its values.

#### Scenario: Theming in the frontend spec
- **WHEN** the `frontend` spec describes theming
- **THEN** it points to the files in `docs/design/` and lists no colour or font values

### Requirement: One Fly config per deployed service
`deploy/fly/` SHALL hold one config per app deployed to Fly, named after it: one for each deployed service and one for Redis. A deploy script MAY sit beside the configs.

#### Scenario: A service is deployed
- **WHEN** a service is deployed to Fly
- **THEN** `deploy/fly/` holds one config named after that service

#### Scenario: A store runs as its own app
- **WHEN** a store such as Redis runs as its own Fly app
- **THEN** `deploy/fly/` holds one config named after it

### Requirement: Merged migrations are never edited
Database changes SHALL be new files in `supabase/migrations/`. A migration that has been merged MUST NOT be edited.

#### Scenario: A merged migration is wrong
- **WHEN** a merged migration turns out to be wrong
- **THEN** a new migration file corrects it

## REMOVED Requirements

### Requirement: Gateway folders start at three modules
**Reason**: It said for the gateway what "Sub-folders start at three files" says for every folder.
**Migration**: "Sub-folders start at three files" now names `middleware/` and `lib/` and carries the gateway scenario.

### Requirement: Shared files live in shared folders
**Reason**: It was the second half of one rule: where a frontend file lives depends on how many features use it.
**Migration**: "Feature files stay in the feature" now states both halves and carries both scenarios.

### Requirement: The parity test passes before merge
**Reason**: It was the enforcement of "Both protocol sides change together", written as a rule of its own.
**Migration**: "Both protocol sides change together" now requires the parity test to pass and names it as its enforcement.

### Requirement: A plan that changes no spec has no change
**Reason**: It was the other case of "A spec-changing plan has one change".
**Migration**: "A spec-changing plan has one change" now states both cases and carries both scenarios.

## RENAMED Requirements

- FROM: `### Requirement: Generated output goes in results`
- TO: `### Requirement: Generated output has its own folder`
