---
status: done
step: urgent-product-fix
next: none; the switch stays in the gateway for the next time
---
# Chat maintenance switch

Some events in the graph carry wrong dates (owner, 2026-10-22), and the chat serves them as
tonight's plans. Until they are fixed, the chat answers with a maintenance note instead.

## Steps
- [x] `CHAT_DISABLED` on the gateway: exactly `"true"` answers every `/api/chat/stream` turn with a
      maintenance note in the browser's language (en/es/it/ca/fr), as a normal reply stream, and
      never calls the retriever. 120 gateway tests, typecheck and lint green. `DEPLOY.md` and
      `.example.env` document it; the root `.env` holds `CHAT_DISABLED=false` for local runs.
- [x] Deploy the gateway from `fix/chat-maintenance-switch` with the secret staged first
      (`flyctl secrets set -a laiive-gateway CHAT_DISABLED=true --stage`), then ask the live chat.
      Done 2026-10-23: release 28 on both machines, checks passing. The live chat answers with the
      note (it, en) and CORS for laiive.com. The live SPA calls this gateway's `/api/chat/stream`;
      an event lookup still reaches the retriever (200), and the pro chat
      (`/api/push/chat/stream`) is outside the switch.
- [x] Owner pushes the branch (the pre-push hook runs `make check`), then the PR to `develop`:
      #218, merged 2026-10-23.
- [x] Chat back on: `flyctl secrets unset -a laiive-gateway CHAT_DISABLED`, 2026-10-23 17:52 UTC,
      release 30 on both machines, checks passing. The live chat answers from the graph again
      ("musica dal vivo a Bergamo stasera": three events, none of the hidden ones).

## Decisions
- Owner, 2026-10-22: only the chat output goes down. Event links, saved events, voice input and
  the pro side stay up, and the sweeps keep running and writing.
- The switch sits at the gateway, next to `WRITES_DISABLED`, not in the retriever: one door, no
  retriever call, and a reply stream the production SPA (v0.13.0) already renders, so no frontend
  release is needed.
- The note's language comes from `Accept-Language`, the source of the UI's default language; the
  chat request carries no language of its own.
- The deploy ships `develop`'s gateway, so #216 and #217 ride along (the direct write route
  closes); the production SPA never calls that route.
- Until this branch merges into `develop`, a gateway deploy from `develop` drops the switch and the
  chat comes back. Merged in #218 (2026-10-23): `develop` carries the switch now.
- Owner, 2026-10-23: the chat comes back before every date is fixed. The events the review
  found wrong or doubtful are hidden (status `cancelled`) until each is corrected with the
  owner's OK (`fix-event-dates.md`).
