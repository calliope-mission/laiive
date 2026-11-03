---
status: done
step: launch
next: none; try `suspend` only if a cold write ever feels too slow
---
# Pusher sleeps when idle

The pusher ran all day for a handful of hand-triggered writes: about a quarter of the
Fly bill (one shared-cpu-1x plus 256 MB extra RAM, ~$4/month). Fly can only stop an
idle machine and wake it on the next request when that request goes through its
proxy; the gateway reached the pusher at `laiive-pusher.internal:8003`, which skips
the proxy and only ever reaches a running machine. A Flycast address (a private IP
that does go through the proxy) fixes that and keeps the pusher off the internet.

## Steps
- [x] `pusher.toml`: an `[http_service]` on 8003, `force_https = false` (Flycast is
      HTTP-only), `auto_stop_machines = "stop"`, `min_machines_running = 0`.
- [x] `gateway.toml`: `PUSHER_URL = "http://laiive-pusher.flycast"`. `DEPLOY.md`: the
      Flycast IP in step 1, the cost line.
- [x] Fly (owner OK): `flyctl ips allocate-v6 --private -a laiive-pusher` first, or the
      deploy hands the pusher public IPs; `make fly-deploy-pusher`; `flyctl ips list -a
      laiive-pusher` shows only the private v6 (release anything public); then
      `make fly-deploy-gateway` straight away, since the old `.internal` URL breaks the
      first time the pusher sleeps. Done 2026-11-03: IP by the owner, pusher v20 and
      gateway v36 by Claude (`--local-only`); only the private v6 is listed.
- [x] It sleeps: stopped at 10:55 UTC, 8 minutes after it booted (10:47).
- [x] It wakes: a pro `POST /chat/stream` through the gateway started it at 11:28:20
      UTC and was answered at 11:28:24, about 4 s from machine start; two more
      requests followed on the warm machine.

## Decisions
- `stop`, not `suspend`: suspend wakes faster but resumes stale Neo4j/Redis sockets;
  try it only if the cold write is too slow.
- The retriever stays always on: a cold start would land on someone's first chat.
- The `push_records` daemon thread (api.py) runs under a second after the response,
  and Fly only stops a machine after minutes without connections: no lost records.
- Known cost: the admin console's 8 s health probe can show the pusher red on the
  first load after a sleep.
- The old standby (08019d4bd66418) lost its standby role in the v20 deploy: it is now
  a second ordinary machine, stopped, that the proxy may also start. Only its disk
  is billed while stopped.
- The owner's first deploys from the terminal left no release (cause not found;
  the checkout was also still before the merge). `--local-only` went through.
- Rollback: revert the two tomls and redeploy pusher then gateway.
- Local Docker: the leftover `laiive-retriever` container (not part of `make
  search-up`, ~570 MB) was stopped on 2026-11-03.
