---
status: todo
step: urgent-product-fix
next: step 1, measure first: whisper-1 price, recording size and length on the span, a month of counts, a make evals baseline
---
# Chat and voice limits

Session 1 of `agentic-architecture.md` (owner, 2026-12-17) found that nothing bounds what one
caller can spend on the public chat and voice input. Worst case per anonymous address: about
$250 an hour on voice and $30-45 an hour on chat. Only the prepaid OpenAI and Anthropic balances
stop it. The owner put these limits here, ahead of the roadmap, instead of `guardrails` part 1
(step 10). The decisions and the costs the owner accepted are in that plan, under "Session 1".

Measuring comes first: every number marked "from step 1" is set from it. Each step names its
test. No step writes to Aura or Supabase.

## Steps
- [ ] 1. Measure before changing.
  - Price voice: `whisper-1` in `PRICES` (`services/retriever/agent/scripts/evals/traces.py:107`),
    so the console stops counting voice as $0. The `/transcribe` route puts the recording's bytes
    and seconds on its span (Whisper's `verbose_json` reply carries the seconds). Test: a unit test
    of the route with a mock client checks both attributes.
  - One read of a month of production data, through `make traces` and `eval_records`: messages
    per request (`laiive.history_turns`), request body sizes (`conversation_logs.payload`),
    sub-queries per ask (`eval_records.asked`), the `llm_cypher` share of plans
    (`laiive.plan_kinds`) and whether those turns had cards, the slowest 1% of each model call
    and graph read, anonymous turns and recordings per day. Write the numbers under Findings.
  - `make evals LABEL=chat-limits-baseline` on today's code. Write the pass counts under
    Findings; steps 2 to 7 compare against them.
- [ ] 2. Chat size. The gateway refuses a `/api/chat/stream` body over about 100 KiB with a 413
      (number from step 1; 20 full messages must fit). The other routes keep Fastify's default,
      so the trace inbox and publish are untouched. The page sends only its last 20 messages
      (`frontend/src/chat/api/chat.ts:76`); `previous` and `shown` still come from the whole list.
      Test: gateway tests (an oversize chat body gets 413, a large trace batch still passes); a
      frontend test (25 messages post 20); the turn suite with a 20-message window against the
      baseline.
- [ ] 3. Voice. The recorder stops at 60 s (`frontend/src/hooks/useRecorder.ts`). The gateway
      refuses a POST to an upload route with no `content-length`
      (`services/gateway/src/server.ts:117-126`), so a chunked upload is no longer read whole into
      the retriever's 512 MB. The retriever keeps only the first 90 s of a recording, with ffmpeg,
      before the paid call (`services/retriever/agent/api.py:392-420`). ffmpeg is a new dependency
      of the retriever image (owner's OK, 2026-12-17). The pusher's voice notes are session 2's
      question. Test: a unit test that a three-minute recording reaches the mock client as 90 s
      (it skips where ffmpeg is missing); a gateway test for the missing length; one real call on
      the built image.
- [ ] 4. Daily ceilings in the gateway, counted in Redis per calendar day: one total for all
      anonymous chat turns, one for anonymous recordings, and the same two per signed-in account.
      Numbers from step 1 (starting guess: 1,000 anonymous turns and 100 anonymous recordings a
      day). Past a ceiling, an anonymous visitor reads "sign in to keep going" and an account
      "back tomorrow", in the five languages. Redis down means no counting, as today; the prepaid
      balances are the last stop. Test: gateway tests (the next anonymous turn past the total is
      refused, a signed-in turn still passes, a new day starts at zero); a frontend test for the
      two messages.
- [ ] 5. Loop caps (numbers from step 1): at most 4 sub-queries per ask, the rest dropped with a
      retrieval note the reply reads; at most 3 clarifier calls per turn; a composer reply of at
      most 300 tokens (`max_completion_tokens`). Test: unit tests (the classifier keeps 4 of 6, the
      clarifier stops at 3, the composer sends the cap); the classifier, clarifier and composer
      suites against the baseline.
- [ ] 6. Time limits where the clients are built (numbers checked against step 1's slowest 1%):
      chat models 20 s a try and 1 retry (`services/retriever/agent/utils/llm_utils.py:101-106`),
      Whisper 60 s, graph reads a real 8 s through the driver's transaction timeout, not a query
      parameter (`services/retriever/agent/clients/neo4j_client.py:47, 73`). `llm.py`
      (`model-routing.md`) keeps them. Test: unit tests that each client carries its limit and
      that a read passes a real timeout; the graph tier green.
- [ ] 7. Three small fixes. The request accepts only `user` and `assistant` roles
      (`services/retriever/agent/api.py:139`). The chat renders its replies without links; the
      cards keep theirs (`frontend/src/chat/Chat.tsx:377`; `ProSubmit.tsx` also uses `Markdown`
      and is session 2's question). A turn whose moderation call failed carries a flag on its span;
      moderation still fails open (`services/retriever/agent/tools/safety_guard.py:100-102`).
      Test: an API test (a `system` role gets 422), a frontend test (a reply with a markdown link
      renders no link), a unit test of the flag.
- [ ] 8. Compare: the worst case per address recomputed from the shipped limits, written under
      Findings; `make evals` against the baseline; then the audit skill re-run on
      `services/retriever` (`agentic-architecture.md`, "How a session runs", point 8).

## Findings

## Decisions
- Owner, 2026-12-17: the decisions and their costs are in `agentic-architecture.md`,
  "Session 1". This plan holds the money caps, the time limits and the small fixes. The Cypher
  retirement and the failed-search wording are in `retrieval-accuracy.md`.
