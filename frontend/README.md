# laiive frontend

Vite + React 18 + TypeScript (strict) SPA. Talks to **one** backend: the gateway
on :8000 (every call goes under `/api/`) — the FastAPI services are not reachable
from the browser.

## Run

```sh
npm install
npm run dev      # http://localhost:8081  (8080 is taken by EnterpriseDB here)
```

Needs the stack up: the gateway, the retriever and, for the promoter pages, the
pusher. From the repository root: `make start-gateway`, `make start-retriever`,
`make start-pusher`. `make dev` starts the first two and this app in one
terminal, with `VITE_API_URL` set to the gateway's port.

```sh
npm run typecheck   # both tsconfig projects — plain `tsc --noEmit` is a no-op here
npm test            # vitest + jsdom, one run;  npm run test:watch to stay open
npm run build       # typecheck + vite build
npm run lint
```

Specs live beside what they cover (`src/**/*.test.ts?(x)`). `vitest.config.ts`
inherits the app's aliases and supplies fake `VITE_*` values, and every spec
that reaches Supabase mocks the client — a test run never dials out.

## Environment

Copy `.env.example` to `.env`. `src/env.ts` validates the three keys at startup
and throws with a readable message rather than rendering a blank page.

## Contracts

Protocol types come from `../services/shared/ts/protocol.ts` through the
`@shared` alias — the same file `services/shared/tests/test_ts_contract.py`
diffs against the pydantic models, so the wire format cannot drift. Never
redeclare `EventCard` or the frame payloads locally.

`src/api/sse.ts` parses the **named-event** v2 protocol (`event: message.delta`
…), not the legacy OpenAI-shaped frames.

## Layout

```
src/chat/ admin/ pro/ auth/ account/
                one folder per feature: its pages, components, tests and own API calls
src/components/ shared: EventCardView, Composer, Markdown, UserMenu, AuthProvider, ui primitives
src/api/        gateway client (auth header, ApiError) + SSE parser + calls two features make
src/lib/        shared helpers: supabase client, theme, event text, genre colours
src/hooks/      shared hooks: the recorder, the live accents
src/i18n/       translations (en/es/it/ca/fr), language context
src/test/       test helpers only
```

A file used by one feature lives in that feature, and a feature never imports
another one. `CLAUDE.md` in this folder has the rules and the traps.
