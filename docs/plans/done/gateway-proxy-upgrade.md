---
status: done
step: urgent-product-fix
next: nothing; live since 2026-12-31
---
# Gateway proxy upgrade

The gateway's proxy library, `@fastify/http-proxy`, and `@fastify/reply-from` under it, were several
releases behind. This plan brought them up to date and added tests for the gateway's main rule: a
request reaches only the routes its prefix allows.

| Package | Before | Now |
|---|---|---|
| `@fastify/http-proxy` | 11.6.0 | 11.7.2 |
| `@fastify/reply-from` | 12.6.4 | 12.9.2 |
| `fastify` | 5.12.5 | 5.12.10 |

No new dependency. Seven packages move in the lock file: these three and four that come with them.

## What the old versions let through

Written after the deploy, because this repository is public.

- A path written with backslashes climbed out of its prefix and reached another route of the same
  service, with the gateway's internal key on it: `/api/events/x\..\..\venues` arrived at the
  retriever as `/venues`. Shown on the gateway's own code in front of stubs, never on the live site.
- So the checks the gateway makes for one route could be walked around through another: the role,
  the seat and ownership checks on a publish or an edit, the `WRITES_DISABLED` switch, and the daily
  chat ceiling.
- The advisories: CVE-2026-85124 (`@fastify/http-proxy`, fixed in 11.6.2) and CVE-2026-117518
  (`@fastify/reply-from`, fixed in 12.8.1).
- `fastify` 5.12.9 fixed two more: CVE-2026-135218 (a body sent in tiny chunks fills the memory) and
  CVE-2026-133326 (a refused caller who hangs up at once can still run the handler).

## Steps

- [x] 1. The records of the live site, read only. The owner got what they show; nothing was changed.
      Done 2026-12-31.
- [x] 2. The tests of that rule: `services/gateway/tests/proxy-paths.test.ts`, against the stubs of
      `tests/helpers.ts`. Seven cases by six ways to write the path, sent byte for byte, because
      every HTTP client tidies a path first. 6 of the 8 tests fail on the old versions, all pass on
      the new.
- [x] 3. The upgrade. `package.json` keeps the new floors. The gateway's suite, typecheck, lint and
      build, and every part of `make check`, are green. Done 2026-12-31.
- [x] 4. By hand on the image Fly builds, in front of the real retriever and pusher: a chat reply
      came in 37 pieces, a voice message was written down word for word and a flyer was read.
      Done 2026-12-31.
- [x] 5. The gateway alone deployed, on the owner's word. Done 2026-12-31, Fly release v48. No version
      tag: the site did not change, so it goes in with the next release.
- [x] 6. One check on the live site: `/healthz` answers 200, and a visitor's
      `GET /api/events/x\..\..\venues` gets a 400 from the gateway itself. Done 2026-12-31.

## Not in this plan

- A filter of our own in front of the library: the tests of step 2 hold the rule.
- A role check inside the pusher and the retriever, as a second lock: to weigh after this.
- `npm audit` still lists `fast-uri` and `semver` (moderate), which come with fastify. The gateway
  declares no schema, so nothing a caller sends should reach `fast-uri`. Not looked into further.

## Decisions

- Owner, 2026-12-30: first in line, step `urgent-product-fix`.
- 2026-12-30, mine: fastify goes up in the same change, because one run of the suite then covers
  both. 2026-12-31: to 5.12.10, the newest 5.x, not 5.12.6.
- Owner, 2026-12-31: deployed from the local branch first, pushed after. The tests and this page say
  how the gap worked, so they went out only once it was closed.
- 2026-12-31, seen in step 4 and left alone: an upload over 1 MB sent with `curl` gets a 500, on the
  old versions too, because of the `Expect: 100-continue` header curl adds. Browsers do not send it.
