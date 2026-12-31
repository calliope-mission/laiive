---
status: todo
step: urgent-product-fix
next: step 1, the records; then the tests and the upgrade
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
| `fastify` | 5.12.5 | 5.12.6 |

No new dependency. Tried on a copy on 2026-12-30: the gateway's tests pass (164, 1 skipped) and
the typecheck is clean. Not run there: lint, build, `make check`.

## Steps

- [ ] 1. The records the note names, read only. The owner gets what they show; nothing is changed.
- [ ] 2. The tests of that rule: `services/gateway/tests/proxy-paths.test.ts`, against the stubs of
      `tests/helpers.ts`. What they send is in the note.
- [ ] 3. The upgrade: `npm install @fastify/http-proxy@11.7.2 fastify@5.12.6`, then
      `npm update @fastify/reply-from`. `package.json` keeps the new floors. Test: step 2 is green;
      the gateway's suite, typecheck, lint and build; `make check`.
- [ ] 4. By hand on the built gateway: a chat reply still arrives piece by piece, and a voice
      message and a flyer still upload. They go through the code that changed.
- [ ] 5. Release and deploy the gateway alone, on the owner's word.
- [ ] 6. One check on the live site, from the note. Calls to the live gateway ask the owner first.

## Not in this plan

- A filter of our own in front of the library: the tests of step 2 hold the rule.
- A role check inside the pusher and the retriever, as a second lock: to weigh after this.

## Decisions

- Owner, 2026-12-30: first in line, step `urgent-product-fix`.
- 2026-12-30, mine: fastify goes to 5.12.6 in the same change, because one run of the suite then
  covers both.
