---
status: active
step: urgent-product-fix
next: rebuild the local search container and restart flows/serve.py after the merge
---
# One bad web page can fill the memory of the laptop

Found 2026-12-27 while reading the 9 critical and "high" Dependabot alerts of search.

## Problem

- `providers.fetch_text` reads the home page of any venue site Stage 2 finds, and httpx unpacks a
  gzip page before anyone can count it. Measured: 300 KB on the wire took 900 MB.
- `providers.download` had a 4 MB cap, checked after the unpacking (600 MB for the same page).
- httpx also reads the body of a redirect it follows, so a cap on the last page is not enough.
- The search container has no memory limit. Production is not concerned: search never runs on Fly.
- None of the alerts matters as we use the packages. `orjson` (1 critical, 2 high, 1 medium) has
  no fixed version; Prefect uses it, and in a local city sweep no text of a page reached it.

## Steps

- [x] `providers._read`: asks for gzip only, unpacks up to a cap (pages 8 MB, images 4 MB), follows
      redirects itself without reading them.
- [x] Tests with real packed bodies, a bomb as the page and as a redirect.
- [x] `urllib3` 2.8.1, `httpx2` 2.18.2, `oauthlib` 4.0.1, `semver` 3.2.2.
- [ ] Container rebuilt, scheduler restarted.

## Decisions

- A page packed in another way than gzip is refused: a site without agenda links, nothing more.
- The lock is written with uv 0.5.6, as in `done/upload-dos.md`.
- `orjson` waits for a release upstream.
