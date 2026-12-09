## MODIFIED Requirements

### Requirement: Model calls live in agent packages
A model client SHALL be built only inside a Python service's `agent/` package. A model call SHALL happen there too, with one exception: a call that two services need MAY live in `services/shared/laiive_shared/`, and it MUST take its client from the caller.
Enforced by: review only.

#### Scenario: A new model call
- **WHEN** new code calls a model for one service
- **THEN** that code is inside `services/<service>/agent/`

#### Scenario: A model call two services need
- **WHEN** a function in `services/shared/laiive_shared/` calls a model
- **THEN** the calling service passes the client, and the shared module builds no client and reads no key

### Requirement: One entry point into the agent logic
A chat turn SHALL enter the retriever's agent logic through `pipeline.py`. A step module MUST NOT be called from `api.py` to answer a chat turn. The pusher and search have no single entry module: a handler calls the module that owns the work, and `graph.py` in both is the graph access, not an entry point.
Enforced by: review only.

#### Scenario: A handler that needs one step
- **WHEN** a chat handler in the retriever's `api.py` needs what a step module does
- **THEN** it calls the entry-point module, not the step module

#### Scenario: A lookup that is not a chat turn
- **WHEN** a retriever route only reads the graph by id or by name
- **THEN** it may use the query builders directly, without going through `pipeline.py`

### Requirement: Scripts live in agent/scripts
Scripts SHALL live in `agent/scripts/` in every Python service. `ops/` and `evals/` under it are created only in a service that has at least three scripts of that kind. The gateway keeps its scripts in `services/gateway/scripts/`.
Enforced by: review only.

#### Scenario: Two maintenance scripts
- **WHEN** a service has two data maintenance scripts
- **THEN** they sit directly in `agent/scripts/` and there is no `ops/` folder

### Requirement: Both protocol sides change together
A change to one side of the wire protocol SHALL change the other side in the same commit. The Python side is every model the parity test mirrors, in `protocol.py`, `cards.py` and `checks.py`.
Enforced by: review only.

#### Scenario: A new field
- **WHEN** a field is added to a mirrored model in `protocol.py`, `cards.py` or `checks.py`
- **THEN** the same commit adds it in `protocol.ts`

### Requirement: One Fly config per deployed service
`deploy/fly/` SHALL hold one config per app deployed to Fly, named after it: one for each deployed service and one for Redis. A deploy script MAY sit beside the configs.
Enforced by: review only.

#### Scenario: A service is deployed
- **WHEN** a service is deployed to Fly
- **THEN** `deploy/fly/` holds one config named after that service

#### Scenario: A store runs as its own app
- **WHEN** a store such as Redis runs as its own Fly app
- **THEN** `deploy/fly/` holds one config named after it

### Requirement: Generated output has its own folder
Generated output SHALL NOT sit beside inputs or truth files. A runner writes into a folder that holds generated files only: `results/` inside a study, or a folder named for the kind of run, such as the retriever's `evals/runs/`, `evals/bench/` and `evals/optimizer/`.
Enforced by: review only.

#### Scenario: A study's runner writes output
- **WHEN** the runner of a study generates files
- **THEN** it writes them under that study's `results/` folder

#### Scenario: A runner that already has an output folder
- **WHEN** a runner writes to a folder that holds generated files only, such as `evals/runs/`
- **THEN** the folder keeps its name

### Requirement: Test sub-folders start above twenty files
A service with more than twenty test files SHALL group them in sub-folders. A service with tests driven by `evals/datasets/` uses `support/`, `unit/` and `cases/`. A service whose tests are all of one kind groups them by area instead, such as `tests/pipeline/`. Smaller services keep `tests/` flat.
Enforced by: review only.

#### Scenario: A small service
- **WHEN** a service has twenty test files or fewer
- **THEN** its `tests/` folder stays flat

#### Scenario: A service with one kind of test
- **WHEN** a service has more than twenty test files and none is driven by `evals/datasets/`
- **THEN** its tests are grouped in folders named after the area they test, and no `cases/` folder is created

### Requirement: Design holds text only
The files directly in `docs/design/` SHALL be text only: the rules of the brand and the interface, and the tokens. It is the one place a font, a colour or a component rule is defined. Media sits in `docs/design/assets/`.
Enforced by: review only.

#### Scenario: A new brand colour
- **WHEN** a colour is added to the brand
- **THEN** it is defined in `docs/design/` and nowhere else

### Requirement: Assets hold media only
`docs/design/assets/` SHALL hold media only: logos, icons, images, mockups and videos kept as references. Nothing in the build reads them.
Enforced by: review only.

#### Scenario: A build step needs a file
- **WHEN** a build step needs a file
- **THEN** it does not read it from `docs/design/assets/`

### Requirement: Token files are source files
The frontend SHALL read the design tokens from the token files in `docs/design/`. They are source files, so changing them changes the app.
Enforced by: review only.

#### Scenario: A token value changes
- **WHEN** a value changes in a token file in `docs/design/`
- **THEN** the app shows the new value

### Requirement: The frontend spec links to design
The frontend spec SHALL link to `docs/design/` and SHALL NOT repeat its values.
Enforced by: review only.

#### Scenario: Theming in the frontend spec
- **WHEN** the `frontend` spec describes theming
- **THEN** it points to the files in `docs/design/` and lists no colour or font values

## RENAMED Requirements

- FROM: `### Requirement: Generated output goes in results`
- TO: `### Requirement: Generated output has its own folder`
