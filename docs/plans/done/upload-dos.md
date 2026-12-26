---
status: done
step: urgent-product-fix
next: nothing; live since 2026-12-26 (v0.27.0)
---
# One upload request can take down the chat

Found 2026-12-26 while reading the 31 "high" Dependabot alerts of the retriever and the pusher.

## Problem

- `POST /api/transcribe` is open without an account. The gateway passes any content type through.
- A plain web form instead of audio goes to Starlette's form reader, which had no limit on the
  number of fields for that type (GHSA-82w8-qh3p-5jfq).
- Measured on the dev box, on a stand-in with the retriever's versions: one 10 MB request (the
  gateway's cap) took 24 s and the memory went from 50 to 481 MB. The Fly machine has 512 MB.
- Confirmed on the production image, run locally with Fly's 512 MB: that one request killed the old
  retriever (out of memory, after 49 s). The new images refuse it at once with a 400 and stay
  under 150 MB. Never tried on production.
- `POST /api/push/ingest` has the same hole for promoters, and anyone can become one. There a
  crafted PDF can also hold the pusher (`pypdf`, 19 alerts, about 12 on the path we use).

## Steps

- [x] Tests: a form with 5,000 fields is refused by both routes (red on the old versions), and the
      text of a two-page PDF is read (green on `pypdf` 6 and on 7).
- [x] Retriever: `fastapi` 0.141.1, `starlette` 1.6.0, `urllib3` 2.8.1, `protobuf` 7.37.1.
- [x] Pusher: `fastapi` 0.141.1, `starlette` 1.6.0, `python-multipart` 0.0.37, `pypdf` 7.4.2.
- [x] Both services deployed (2026-12-26, v0.27.0). On production a form with 5,000 fields gets a 400
      in 0.2 s, and a chat turn and a voice upload answer as before.

## Decisions

- `fastapi` and `starlette` go to the versions search already runs, not to the newest.
- `urllib3` and `protobuf` cannot be reached by a caller. They move to close their six alerts.
- The locks are written with uv 0.5.6. uv 0.13 rewrites every line of them in its newer layout.
- No content-type rule in the gateway: the limit in Starlette closes the hole for both routes.
- Left open: the medium and low alerts, and the ones of search, the frontend and the gateway.
