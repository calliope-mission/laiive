---
status: done
step: evals
next: none
---
# Production tracing

Owner, 2026-10-28: "Arize should see production. This is important." This reverses
"traces stay local" (CLAUDE.md, 2026-10-16). Costs in the admin console come from
Phoenix, not from OpenAI (`docs/plans/admin-console.md`).

## Today
- `laiive_shared/tracing.py` sends one project per service (`laiive-retriever`,
  `laiive-pusher`, `laiive-search`) when `PHOENIX_ENABLED` is on. The OpenAI module is
  auto-instrumented, so token counts ride on every model span.
- Phoenix runs on the owner's laptop (`localhost:6006`, version 20.15.0). The Fly apps
  carry no `PHOENIX_*` secrets, so production sends nothing.
- Phoenix 20.15 answers cost per project and window over GraphQL
  (`costSummary(timeRange)`, `traceTokenCostTimeSeries`, `topModelsByCost`). Checked on the
  local server 2026-10-28.
- Since 2026-10-29 the retriever and pusher carry the three `PHOENIX_*` secrets and
  production sends: 244 batches were waiting in `trace_batches` on 2026-11-07
  (2026-10-29 to that morning), none pulled yet.

## Design (owner, 2026-10-28: the laptop pulls from Supabase)
Options weighed: our own Phoenix on Fly (~$6/month, live), Arize cloud free (15 days of
history, chat text at Arize), the laptop pulling from Supabase. The owner chose the last:
$0, Phoenix stays on the laptop, not live.

- Production keeps sending OTLP exactly as it would to Phoenix, aimed at the gateway:
  `PHOENIX_COLLECTOR_ENDPOINT=https://<gateway>/api/otlp/v1/traces`,
  `PHOENIX_API_KEY=<INTERNAL_API_KEY>`. No change to `tracing.py`.
- Gateway `POST /api/otlp/v1/traces`: checks the bearer against the internal key (the JWT
  hook skips this one path), stores the body untouched (base64) with its content type and
  encoding in `trace_batches`. Size-capped, not rate-limited, never logged.
- `make traces` on the laptop: reads the batches, posts each one as is to the local
  Phoenix `/v1/traces` with the project renamed `prod-laiive-<service>` (so production
  and local runs stay apart), deletes what it loaded, then writes Phoenix's daily cost
  per project to `daily_costs` for the console.
- Safety net: a pg_cron job drops batches older than 30 days, in case nobody pulls.
- Ceiling: Supabase free is 500 MB. A turn's spans carry the prompts (tens of kB). At
  today's volume that is a few MB a month; pull at least monthly.

## Steps
- [x] 1. Migration: `trace_batches`, `daily_costs`, the 30-day cron (with the console
      migration). Gateway inbox route (`src/traces.ts`) with tests.
- [x] 2. `make traces` script (`agent/scripts/traces.py`) with a check on the replay.
- [x] 3. Owner: `supabase db push`, Fly secrets on retriever and pusher
      (`PHOENIX_ENABLED`, endpoint, key), deploy gateway. I hand the commands.
- [x] 4. One chat turn and one publish in production show up in the local Phoenix with a
      cost after `make traces`.
      Checked 2026-11-11, read only:
      - Phoenix `prod-laiive-retriever` holds production turns from 2026-11-05 to
        2026-11-08, with token counts on the model spans.
      - `prod-laiive-pusher` holds 9 model calls from 2026-11-03.
      - Supabase `daily_costs` has prod costs per day from 2026-10-29 to 2026-11-08
        (pusher $0.0108 on 2026-11-03).
      The last pull was 2026-11-08: the 30-day cron drops what is not pulled.
- [x] 5. Update the CLAUDE.md decision and `DEPLOY.md` (secrets section).

## Decisions
- 2026-10-28: production is traced; costs come from Phoenix; the laptop pulls the traces
  from Supabase (owner).
- 2026-10-28: production sends to the public gateway URL, not `.internal`, so a stopped
  machine is woken. The JWT hook skips the exact inbox path only; any other spelling of it
  goes through JWT checks and fails closed.
- Not checked end to end yet: the replay into Phoenix is tested on built batches only.
  Step 4 is the first real one.
- 2026-10-29: migration 33 pushed (owner) and the gateway with the inbox deployed, released as v0.18.0. Step 3 is down to the Fly secrets.
- 2026-11-07: step 3 done (secrets listed as deployed on both apps, same digests). The
  30-day cron starts dropping the first batches around 2026-11-28 if nobody pulls.
- 2026-11-11 (owner): plan closed with step 4. `make traces` stays the owner's to run,
  at least monthly.
