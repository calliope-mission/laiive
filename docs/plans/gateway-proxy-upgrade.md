---
status: active
step: urgent-product-fix
next: step 5, the deploy, on the owner's word; then the check and the pull request
---
# Gateway proxy upgrade

The gateway's proxy library, `@fastify/http-proxy`, and `@fastify/reply-from` under it, are several
releases behind. This plan brings them up to date and adds tests for the gateway's main rule: a
request reaches only the routes its prefix allows.

How to run it is in Claude Code's private memory on the owner's laptop, note `private-plan-notes`.
Read it before step 1.

| Package | Installed | Target |
|---|---|---|
| `@fastify/http-proxy` | 11.6.0 | 11.7.2 |
| `@fastify/reply-from` | 12.6.4 | 12.9.2 |
| `fastify` | 5.12.5 | 5.12.10 |

No new dependency. Seven packages move in the lock file: these three and four that come with them.

## Steps

- [x] 1. The records the note names, read only. The owner gets what they show; nothing is changed.
      Done 2026-12-31.
- [ ] 2. The tests of that rule: `services/gateway/tests/proxy-paths.test.ts`, against the stubs of
      `tests/helpers.ts`. What they send is in the note. Written; committed after step 5.
- [x] 3. The upgrade: `npm install @fastify/http-proxy@11.7.2 fastify@5.12.10`, then
      `npm update @fastify/reply-from`. `package.json` keeps the new floors. Test: step 2 is green;
      the gateway's suite, typecheck, lint and build; `make check`. Done 2026-12-31, all green; the
      parts of `make check` ran side by side.
- [x] 4. By hand on the built gateway: a chat reply still arrives piece by piece, and a voice
      message and a flyer still upload. They go through the code that changed. Done 2026-12-31 on
      the image Fly builds, in front of the real retriever and pusher: the reply came in 37 pieces,
      the voice message was written down word for word and the flyer was read.
- [ ] 5. Release and deploy the gateway alone, on the owner's word.
- [ ] 6. One check on the live site, from the note. Calls to the live gateway ask the owner first.

## Not in this plan

- A filter of our own in front of the library: the tests of step 2 hold the rule.
- A role check inside the pusher and the retriever, as a second lock: to weigh after this.

## Decisions

- Owner, 2026-12-30: first in line, step `urgent-product-fix`.
- 2026-12-30, mine: fastify goes up in the same change, because one run of the suite then covers
  both. 2026-12-31: to 5.12.10, the newest 5.x, not 5.12.6.
- 2026-12-31, seen in step 4 and left alone: an upload over 1 MB sent with `curl` gets a 500, on the
  old versions too, because of the `Expect: 100-continue` header curl adds. Browsers do not send it.
