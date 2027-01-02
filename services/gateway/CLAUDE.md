# Gateway

Fastify 5 and TypeScript. The root `CLAUDE.md` says what the gateway is for. This file holds only what is specific to this folder.

## Commands

Run from `services/gateway`.

- Dev server, watch mode: `npm run dev`. The port is `GATEWAY_PORT` (default 8000); a value in the shell wins over the root `.env`.
- Checks: `npm run typecheck`, `npm run lint`, `npm run build`, `npm test`.
- One test file: `npx vitest run tests/traces.test.ts`.

## Layout

- `src/routes/`: one module per route group. Each exports a `registerX(app, config)` that `server.ts` calls. A new group is a new file there and one line in `server.ts`.
- Top of `src/`: the plumbing. `server.ts` builds the app (CORS, auth, rate limit, the two kill switches). `proxy.ts` registers the proxied groups. `auth.ts` has the JWT hook and `requireRole`. `logging.ts` writes the conversation log. `supabaseAdmin.ts` is the Supabase client. `config.ts` reads the environment.
- No `middleware/` or `lib/` folder before three modules of that kind exist (`openspec/specs/repo-structure/spec.md`).
- `tests/`: every test builds the whole server with `buildServer` and talks to the stubs in `tests/helpers.ts`.

## Conventions

- ES modules with NodeNext: a relative import ends in `.js`, also when the file is `.ts`.
- Only `config.ts` reads the environment. A new setting is a field of `GatewayConfig`.
- A route guards itself: `{ preHandler: requireRole("pro") }`. No token is an anonymous request, not an error. A token that is present and bad is a 401 on every route.
- A route behind which a model is paid has a daily ceiling: `daily(kind)` after its `requireRole`, with the kind and its numbers in `daily.ts` and `config.ts`. An account is counted before a total, so a refused one takes nothing from the others.
- `createSupabaseAdmin` uses the service-role key, so row-level security does not apply. The route checks who may do what.
- The gateway never calls a model. A feature that needs one is proxied to a Python service.

## Traps

- A pusher route exists only if `proxy.ts` names it. No catch-all: `tests/auth-routing.test.ts` pins this.
- The proxy library, not our code, keeps a path under its prefix. `tests/proxy-paths.test.ts` pins this: run it after any upgrade of `@fastify/http-proxy` or `@fastify/reply-from`.
- Proxied uploads stream through, so Fastify's body limit never sees them. A new upload route goes into `UPLOAD_ROUTES` in `server.ts`.
- A new route that writes to the graph goes into `WRITE_ROUTES` in `server.ts`, or the `WRITES_DISABLED` switch will not stop it.
- Only the chat proxies parse the body (`proxyPayloads: false`), because the conversation log reads it. Never buffer a streamed answer.
- The trace inbox takes the internal key, not a user token: `auth.ts` skips its path and the rate limit lets it through. `auth.ts` reads that path from `routes/traces.ts`, the one import from plumbing into `routes/`.
- The image copies `package.json`, the lock file, `tsconfig.json` and `src/` only. Code the server runs lives under `src/`.
- The tests start real HTTP servers and run one file at a time. The Supabase stub knows each table by name and answers 404 for the rest: a route that reads a new table needs it added to `tests/helpers.ts`.
