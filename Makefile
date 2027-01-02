# .env is optional for docker targets (compose reads it via env_file);
# python services load it themselves from the repo root. Only GATEWAY_PORT is
# exported to recipes: a blanket `export` of the included .env poisons values
# for the services, because make strips inline comments but keeps the trailing
# whitespace (CLASSIFIER_MODEL became "gpt-4o-mini<14 spaces>" -> OpenAI 400
# invalid model ID) and env vars beat the env_file in pydantic and dotenv.
-include .env

# Every recipe, not just the rich-using ones: rich's cp1252 console writer dies
# on accented output on this machine *after* the command has already succeeded,
# and a per-recipe prefix only works when make's shell is a POSIX one.
export PYTHONIOENCODING := utf-8

# ----------------- docker compose ---------------------------------------------------------------
up-dev:
	docker compose up --build

down:
	docker compose down

# The trace collector alone: `up-dev` builds and starts the whole stack, which
# is a lot when all you want is somewhere for spans to land.
phoenix:
	docker compose up -d phoenix
	@echo "Phoenix UI: http://localhost:6006"

# Production traces, kept by the gateway in Supabase, into this Phoenix as
# prod-laiive-*; then Phoenix's daily costs back to the admin console. By hand,
# like evals (docs/plans/done/production-tracing.md). Run `make phoenix` first.
traces:
	cd services/retriever && uv run --no-sync python -m agent.scripts.evals.traces

# The real search service (it never goes to Fly) plus a local gateway in front
# of it, which is what serve.py's flows call (GATEWAY_URL=http://127.0.0.1:8000).
# The gateway's admin search routes need no retriever or pusher, hence --no-deps.
search-up:
	docker compose up -d --build --no-deps --wait redis search gateway

# --------------- local service starters (gateway :8000 is the only public surface) ---------------
# `uv run uvicorn` fails on some machines ("Failed to canonicalize script path");
# sync first, then run uvicorn as a module without re-syncing.
start-retriever:
	cd services/retriever && uv sync && uv run --no-sync python -m uvicorn agent.api:app --host 127.0.0.1 --port 8002 --reload

start-pusher:
	cd services/pusher && uv sync && uv run --no-sync python -m uvicorn agent.api:app --host 127.0.0.1 --port 8003 --reload

start-gateway:
	cd services/gateway && npm install && npm run dev

start-search:
	cd services/search && uv sync && uv run --no-sync python -m uvicorn agent.api:app --host 127.0.0.1 --port 8004 --reload

# The API URL is exported for this target rather than prefixed inline: make
# runs recipes through cmd.exe from PowerShell, and a `VAR=value cmd` prefix
# fails there ("'VITE_API_URL' is not recognized", 2026-11-10). GATEWAY_PORT
# always has a value (exported below), so the variable is always set.
start-frontend: export VITE_API_URL = http://localhost:$(GATEWAY_PORT)
start-frontend:
	cd frontend && npm install && npx vite --port 8081 --strictPort

# The whole chat stack in one terminal: retriever :8002, gateway :8020,
# frontend :8081. Pusher is not part of it - `make start-pusher` separately
# for the pro flow. The local gateway defaults to 8020, not 8000: VaiVia's
# uvicorn owns :8000 on this box and stays. The gateway reads GATEWAY_PORT
# from the env, and start-frontend exports the matching VITE_API_URL, which
# beats frontend/.env. Deploys are untouched (deploy/fly/gateway.toml sets
# its own port).
export GATEWAY_PORT ?= 8020
dev:
	$(MAKE) -j3 start-retriever start-gateway start-frontend

# --------------- tests ---------------------------------------------------------------------------
# One suite per package, integration tests deselected (they need a live Aura
# and real keys - see the verify-retriever skill). `check` below is the gate.
# `python -m pytest`, never `uv run pytest`: the bare script fails with
# "Failed to canonicalize script path" on this box (CLAUDE.md, Commands), which
# is how the gate died on its first run.
test-shared:
	cd services/shared && uv sync && uv run --no-sync python -m pytest -q

RETRIEVER_TESTS = not integration
test-retriever: sync-retriever
	cd services/retriever && uv run --no-sync python -m pytest -q -m "$(RETRIEVER_TESTS)"

sync-retriever:
	cd services/retriever && uv sync

test-pusher:
	cd services/pusher && uv sync && uv run --no-sync python -m pytest -q -m "not integration"

test-search:
	cd services/search && uv sync && uv run --no-sync python -m pytest -q

test-gateway:
	cd services/gateway && npm test

test-frontend:
	cd frontend && npm test

# --------------- the frozen graph (retrieval evals) --------------------------------------
# A throwaway Neo4j on 7689, seeded per test session from
# services/retriever/evals/datasets/retrieval/graph.json. Without it the `graph`
# tier skips, which is why `test-retriever` above stays useful on its own.
test-graph-up:
	docker compose -f docker-compose.test.yml up -d --wait
	@echo "frozen graph: bolt://localhost:7689 (browser http://localhost:7476)"

test-graph-down:
	docker compose -f docker-compose.test.yml down -v

# The graph tier: needs the container, needs no OpenAI key.
test-graph:
	cd services/retriever && uv run --no-sync python -m pytest -q -m "graph and not integration"

test-all: test-shared test-retriever test-pusher test-search test-gateway test-frontend

# --------------- the gate (no GitHub CI since 2026-10-17, see CLAUDE.md Decisions) ---------------
# What ci.yml used to run, on this box: the hooks over the whole tree, typecheck
# + lint + build for the two node packages, every unit suite, and the graph
# tier against the throwaway Neo4j. The pre-push hook runs it; run it by hand
# before opening a PR. Images are not built here: `make fly-deploy-*` builds
# them at release.
#
# The parts share nothing, so they run side by side: four to seven minutes, not
# ten to fifteen. Each part prints when it ends. `make check CHECK_JOBS=1` runs
# them one after another. The graph tests run in `check-graph` alone: the
# retriever's unit suite would fill the same container at the same time.
CHECK_JOBS ?= 6
check:
	$(MAKE) -j$(CHECK_JOBS) -Otarget check-parts

check-parts: RETRIEVER_TESTS = not integration and not graph
check-parts: check-tree check-node test-all check-graph

check-tree:
	pre-commit run --all-files

# The frontend's `build` already runs its typecheck.
check-node:
	cd services/gateway && npm run typecheck && npm run lint && npm run build
	cd frontend && npm run lint && npm run build

# A red tier leaves the container up for a look; `test-graph-up` is idempotent,
# so the next run reuses it, and `make test-graph-down` removes it by hand.
# The sync is `test-retriever`'s too, so it never moves the venv under a test.
check-graph: test-graph-up sync-retriever
	$(MAKE) test-graph
	$(MAKE) test-graph-down

# The weekly batch, run by hand (owner, 2026-10-13: no schedule, no key in
# GitHub). Every eval file - the model tier (classifier, clarifier,
# composer, moderation), the graph tier (retrieval, resolver) and the
# end-to-end turns - against the frozen graph, with the root .env's
# OPENAI_API_KEY. About 250 small calls, under 8 minutes. To compare a setup,
# run it with the model in the environment (COMPOSER_MODEL=... make evals),
# three times: one run is noise. `--eval-runs` writes one row per suite to evals/runs/, and
# the second line posts it to Supabase `eval_runs` for the admin console's AI
# tab (docs/plans/done/admin-metrics.md). The `-` keeps going on a red run so the
# container still comes down; read the summary at the end. Each run is one
# experiment (`experiment_runs`, its setup written down by tests/support/manifest.py);
# `make evals LABEL=<slug>` says what it was for. A missing label blocks nothing.
evals: test-graph-up
	-cd services/retriever && uv run --no-sync python -m pytest -v --timeout=180 --eval-runs --eval-label="$(LABEL)" tests/cases/test_eval_cases.py tests/cases/test_classifier_cases.py tests/cases/test_clarifier_cases.py tests/cases/test_composer_cases.py tests/cases/test_retrieval_cases.py tests/cases/test_retrieval_vector_cases.py tests/cases/test_resolver_cases.py tests/cases/test_turn_cases.py
	-cd services/retriever && uv run --no-sync python -m agent.scripts.evals.eval_runs
	$(MAKE) test-graph-down

# The pusher's extraction set, live (docs/plans/self-improvement-loop.md P11): promoter
# inputs with the truth written beside them, read by the production extraction model.
# The labelled set is pulled from the console first (admin-reviews.md part 2), so what
# the owner labelled is what is measured; offline, the file as committed is read.
# Then the refine set: what one message may do to a form that is already open.
# A few cases to start, about $0.01 a run; no run file or Supabase row until it grows.
evals-pusher:
	-cd services/pusher && uv run --no-sync python -m agent.scripts.extraction_cases export
	cd services/pusher && uv run --no-sync python -m pytest -v --timeout=120 -m integration tests/test_extraction_cases.py tests/test_refine_cases.py

# The model bench (docs/plans/done/model-bench.md): each role's suites over the models in
# services/retriever/evals/models.toml, through OpenRouter (OPENROUTER_API_KEY in
# the root .env, local only). Arguments are make variables, all optional:
#   make bench ROLES=composer MODELS=vendor/a,vendor/b REPEATS=1 MAX_USD=0.25 TURNS=1
#   make bench DRY=1     the plan and the preflight, no paid call
#   make bench RESUME=1  finish the newest bench folder
# The runner sets each role's *_MODEL in each run's environment itself, so the
# `-include .env` above cannot override it. The post skips rows already stored.
BENCH_ARGS = $(if $(ROLES),--roles $(ROLES)) $(if $(MODELS),--models $(MODELS)) \
	$(if $(REPEATS),--repeats $(REPEATS)) $(if $(MAX_USD),--max-usd $(MAX_USD)) \
	$(if $(TURNS),--with-turns) $(if $(DRY),--dry-run) $(if $(RESUME),--resume)

bench: test-graph-up
	-cd services/retriever && uv run --no-sync python -m agent.scripts.evals.model_bench run $(BENCH_ARGS)
	$(if $(DRY),,-cd services/retriever && uv run --no-sync python -m agent.scripts.evals.model_bench post)
	$(MAKE) test-graph-down

# --------------- the city discovery pipeline (docs/plans/city-discovery-pipeline.md) -------------
# Thin HTTP clients of the local gateway (`make search-up` first): each target
# starts a stage in the search container, waits for its job row and prints the
# summary with the budget line per provider. CITY=bergamo by default.
#   make discover MODE=intense   the first, wide search for sources (1a)
#   make discover                the review every two months (1b, the default MODE)
#   make profile-sources         each unchecked source's channels, found and chosen
#   make collect                 the new Instagram posts into the review queue
#   make agendas                 the dated web agendas into the review queue (weekly)
#   make pipeline-eval DAYS=7    the numbers and the weekly improvement summary
# The same flows run on a schedule from flows/serve.py (see services/search/README.md).
CITY ?= bergamo
MODE ?= review
DAYS ?= 7
discover:
	cd services/search && uv run --no-sync python -m flows.city_discovery discover --city $(CITY) --mode $(MODE)

profile-sources:
	cd services/search && uv run --no-sync python -m flows.city_discovery profile --city $(CITY)

collect:
	cd services/search && uv run --no-sync python -m flows.city_discovery collect --city $(CITY)

agendas:
	cd services/search && uv run --no-sync python -m flows.city_discovery agendas --city $(CITY)

pipeline-eval:
	cd services/search && uv run --no-sync python -m flows.city_discovery eval --city $(CITY) --days $(DAYS) --week

# --------------- release (see README.md, Releasing) ----------------------------------------------------
# Run on main, after the release PR from develop has merged: cz reads the
# Conventional Commits since the last tag, picks the version, writes the
# CHANGELOG section, commits and tags. PYTHONIOENCODING is exported at the top
# of this file rather than prefixed here: a `VAR=value cmd` prefix is shell
# syntax, and make runs recipes through cmd.exe from PowerShell, which reads it
# as a command name and fails with "'PYTHONIOENCODING' is not recognized".
# Exporting works whatever shell make ends up with.
release:
	uvx --from commitizen==3.13.0 cz bump --changelog --yes

release-dry-run:
	uvx --from commitizen==3.13.0 cz bump --changelog --dry-run --yes

# --------------- deploy (Fly.io, see docs/deploy.md) ---------------------------------------------------
# The build context must be services/ (the Dockerfiles COPY shared/ + the service);
# the redis app deploys from a stock image, so any context works.
# Secrets first: fly-secrets-check reports missing key NAMES without touching Fly.
#
# PowerShell has no `sh` on its PATH, so make died there with "CreateProcess ...
# cannot find the file" (owner, 2026-12-25). Git for Windows ships one: its
# bin/sh.exe also puts sed and tail on the PATH for the script. Git Bash sets
# MSYSTEM and has `sh` already. ProgramW6432, not ProgramFiles: this make is a
# 32-bit program and gets "Program Files (x86)" for the latter. Git somewhere
# else on the machine: `make fly-secrets SH="D:/Git/bin/sh.exe"`.
SH ?= sh
ifeq ($(OS),Windows_NT)
ifndef MSYSTEM
SH = "$(ProgramW6432)/Git/bin/sh.exe"
endif
endif

fly-secrets-check:
	$(SH) deploy/fly/set-secrets.sh --check

fly-secrets:
	$(SH) deploy/fly/set-secrets.sh

# flyctl resolves BOTH --config and --dockerfile relative to the positional
# build-context directory, not to the shell's cwd. Passing repo-root paths made
# it look for services/services/retriever/Dockerfile and, before that, fail with
# "the config for your app is missing an app name" -- so the deploy runs from
# services/ and both paths are relative to it.
# One rule for the three service apps: gateway, retriever, pusher. Search is
# never deployed to Fly: it runs only in a local Docker (CLAUDE.md).
fly-deploy-%:
	cd services && flyctl deploy . --config ../deploy/fly/$*.toml --dockerfile $*/Dockerfile

fly-deploy-redis:
	flyctl deploy . --config deploy/fly/redis.toml

# Production models changed with no image build (docs/plans/done/model-bench.md
# step 10). TO=luna: every role on GPT-6 Luna, OpenAI only, so an Anthropic
# outage too. TO=haiku: the classifier and clarifier stay on Claude Haiku 5.5;
# since the composer moved to Luna (2026-11-11) that is the config.py defaults.
# The composer and the pusher are Luna either way: the composer streams, which
# the Claude adapter does not, and the pusher has no Claude client. Setting a secret restarts the machines. `make models-restore`
# unsets them all, back to the config.py defaults.
TO ?= luna
models-rollback:
	@case "$(TO)" in luna) c=gpt-6-luna ;; haiku) c=claude-haiku-5-5 ;; \
	  *) echo "TO=luna or TO=haiku" >&2; exit 2 ;; esac; \
	flyctl secrets set -a laiive-retriever CLASSIFIER_MODEL=$$c CLASSIFIER_REASONING=none \
	  COMPOSER_MODEL=gpt-6-luna COMPOSER_REASONING=none && \
	flyctl secrets set -a laiive-pusher OPENAI_MODEL=gpt-6-luna CLASSIFIER_MODEL=gpt-6-luna \
	  PUSHER_REASONING=none

models-restore:
	flyctl secrets unset -a laiive-retriever CLASSIFIER_MODEL CLASSIFIER_REASONING \
	  COMPOSER_MODEL COMPOSER_REASONING
	flyctl secrets unset -a laiive-pusher OPENAI_MODEL CLASSIFIER_MODEL PUSHER_REASONING
