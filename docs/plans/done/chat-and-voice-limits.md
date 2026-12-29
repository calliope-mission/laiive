---
status: done
step: urgent-product-fix
next: nothing; live since 2026-12-28 (v0.28.1). In production: 200 anonymous turns a day, 20 per address (Decisions)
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
- [x] 1. Measure before changing. Done 2026-12-22.
  - Done 2026-12-18: voice is priced. `laiive_shared.speech.transcribe` opens a span with the
    recording's bytes and seconds and counts each started second as one prompt token; `whisper-1`
    costs $100 a million of them in `PRICES`, which is $0.006 a minute. The default reply already
    carries the seconds (a real call: `UsageDuration(seconds=2.0, type='duration')`), so the call
    is unchanged. The function is shared, so the pusher's voice notes are priced too. Test:
    `test_puts_size_and_billed_seconds_on_its_span` in `services/shared/tests/test_speech.py`.
  - Done: a month's read from Supabase (2026-12-18) and Phoenix (2026-12-22), under Findings.
    Recordings per day and their length are not in it: production does not run the voice span
    yet. That read moves to step 4.
  - Done 2026-12-22: `make evals LABEL=chat-limits-baseline`, counts under Findings; steps 2 to
    7 compare against them.
- [x] 2. Chat size. Done 2026-12-22. The gateway refuses a `/api/chat/stream` body over about 100 KiB with a 413
      (number from step 1; 20 full messages must fit). The other routes keep Fastify's default,
      so the trace inbox and publish are untouched. The page sends only its last 20 messages
      (`frontend/src/chat/api/chat.ts:76`); `previous` and `shown` still come from the whole list.
      Test: gateway tests (an oversize chat body gets 413, a large trace batch still passes); a
      frontend test (25 messages post 20); the turn suite with a 20-message window against the
      baseline.
  - As built: the limit is 100 KiB (`CHAT_MAX_BYTES`, `services/gateway/src/proxy.ts`), for a
    body with no declared length too. A cut that lands on an answer drops that answer, so the
    models always read a conversation that opens with a question: 19 or 20 messages go.
  - The turn suite was not run: the window is in the page, the suite plays the retriever
    directly, and its longest case sends 3 messages. It would have measured nothing new. How
    answers hold up past 20 messages is unmeasured; no real conversation got there.
- [x] 3. Voice. Done 2026-12-22. The recorder stops at 60 s (`frontend/src/hooks/useRecorder.ts`). The gateway
      refuses a POST to an upload route with no `content-length`
      (`services/gateway/src/server.ts:117-126`), so a chunked upload is no longer read whole into
      the retriever's 512 MB. The retriever keeps only the first 90 s of a recording, with ffmpeg,
      before the paid call (`services/retriever/agent/api.py:392-420`). ffmpeg is a new dependency
      of the retriever image (owner's OK, 2026-12-17). The pusher's voice notes are session 2's
      question. Test: a unit test that a three-minute recording reaches the mock client as 90 s
      (it skips where ffmpeg is missing); a gateway test for the missing length; one real call on
      the built image.
  - As built: the 60 s stop is in `MicButton.tsx`, and only the chat sets it, because the
    promoter's page shares the recorder and its voice notes are session 2's. At 60 s the text is
    handed over as if the mic had been tapped.
  - The gateway answers 411 on the three upload routes. It now matches the route, not the URL:
    `/api/transcribe?x=1` went around the old size check. After the deploy, try one voice
    message: the edge in front of the gateway has to keep `content-length`.
  - The cut is `agent/utils/audio.py`: decoded to 16 kHz mono WAV and counted in samples, with a
    list of the formats ffmpeg may open. No ffmpeg, no paid call (502). One hour of audio in
    3.3 MB was cut in 0.3 s. The image grows by about 450 MB.
  - Real call on the built image, 2026-12-22: 180 s of webm in, `UsageDuration(seconds=90.0)`
    billed.
- [x] 4. Daily ceilings. Done 2026-12-22. In the gateway, counted in Redis per calendar day: one total for all
      anonymous chat turns, one for anonymous recordings, and the same two per signed-in account.
      Numbers from step 1 (starting guess: 1,000 anonymous turns and 100 anonymous recordings a
      day). The recordings number stays a guess until the voice span is deployed and read. Past a ceiling, an anonymous visitor reads "sign in to keep going" and an account
      "back tomorrow", in the five languages. Redis down means no counting, as today; the prepaid
      balances are the last stop. Test: gateway tests (the next anonymous turn past the total is
      refused, a signed-in turn still passes, a new day starts at zero); a frontend test for the
      two messages.
  - As built: `services/gateway/src/daily.ts`, the owner's numbers as defaults, each with an
    environment variable (`DAILY_CHAT_ANON_MAX` and five more, `.env.example`). The day turns at
    midnight in Madrid, which is Italy's midnight too. The refusal is a 429 with the
    code `daily_limit`; a request refused earlier (size, per-minute quota) is not counted.
  - Not counted: the promoter's chat and voice notes (session 2), and a turn in the moment a
    gateway has started but not reached Redis.
  - One address gets a share of the anonymous total: 100 turns and 10 recordings a day (owner,
    2026-12-22). It is counted first, so its
    refused requests take nothing from the total. Emptying the day now takes ten addresses. Cost
    of it: people behind one address (a bar's wifi, some mobile networks) share that share.
    Redis holds a keyed hash of the address, never the address. The gateway logs "daily ceiling
    reached" once per day and bucket.
  - Found on the way: on Fly `request.ip` was Fly's own address, the last one in
    `X-Forwarded-For`, so all anonymous visitors shared one per-minute quota of 10. Both quotas
    now read `Fly-Client-IP` (`services/gateway/src/address.ts`). Confirmed in production on
    2026-12-22: the quota's key in Redis is the caller's own address.
  - Checked against a real Redis: two gateways share one count, and the key expires after two
    days.
- [x] 5. Loop caps. Done 2026-12-22 (numbers from step 1): at most 4 sub-queries per ask, the rest dropped with a
      retrieval note the reply reads; at most 3 clarifier calls per turn; a composer reply of at
      most 300 tokens (`max_completion_tokens`). Test: unit tests (the classifier keeps 4 of 6, the
      clarifier stops at 3, the composer sends the cap); the classifier, clarifier and composer
      suites against the baseline.
  - As built: `MAX_SUB_QUERIES` in `stages/classifier.py` (cut before the "where are you?" rule,
    so a dropped search asks nothing), `MAX_CALLS` in `stages/clarifier.py` (a failed call
    counts), `MAX_REPLY_TOKENS` in `stages/composer.py`. The note names the searches left out and
    the reply invites asking for them next. No prompt changed.
  - The 300 tokens include reasoning: a `COMPOSER_REASONING` other than "none" needs a higher
    number, and so does a bench of such a model.
  - Live, 2026-12-22, one run each: classifier 110 passed and 1 known gap (baseline the same),
    clarifier 8 of 8, composer 17 of 17 old cases (baseline 16 of 17). New composer case
    `searches-left-out-are-said`: its first run failed on the case's own rules, not the reply;
    fixed, then 3 of 3.
  - Steps 2 to 5 deployed 2026-12-22 (retriever v40, pusher v25, gateway v43), released as
    v0.24.0. Seen in production: a chat turn answered and was counted; a voice message sent by
    the owner on 2026-12-23 was transcribed and counted, so Fly keeps `content-length`.
- [x] 6. Time limits where the clients are built (numbers checked against step 1's slowest 1%):
      chat models 20 s a try and 1 retry (`services/retriever/agent/utils/llm_utils.py:101-106`),
      Whisper 60 s, graph reads a real 8 s through the driver's transaction timeout, not a query
      parameter (`services/retriever/agent/clients/neo4j_client.py:47, 73`). That timeout stops a
      slow query on the server, not a graph the driver cannot reach: while Aura was paused, each
      turn waited 66 to 101 s (Findings). So the driver's connection and retry limits get a number
      too. `llm.py`
      (`model-routing.md`) keeps them. Test: unit tests that each client carries its limit and
      that a read passes a real timeout; the graph tier green.
  - Done 2026-12-23: the limits above, plus graph connections kept 5 minutes
    (was the driver's hour), 5 s to connect, 10 s to get a connection, 5 s of retries. The
    recording's 60 s sit on the call in `laiive_shared/speech.py`, so the pusher has them too.
    The optimizer and the feedback read ask for 600 s: their calls are long.
- [x] 7. Three small fixes. Done 2026-12-28. The request accepts only `user` and `assistant` roles
      (`services/retriever/agent/api.py:139`). The chat renders its replies without links; the
      cards keep theirs (`frontend/src/chat/Chat.tsx:377`; `ProSubmit.tsx` also uses `Markdown`
      and is session 2's question). A turn whose moderation call failed carries a flag on its span;
      moderation still fails open (`services/retriever/agent/tools/safety_guard.py:100-102`).
      Test: an API test (a `system` role gets 422), a frontend test (a reply with a markdown link
      renders no link), a unit test of the flag.
  - As built: `moderate` answers None when the call failed, and the turn's span carries
    `laiive.moderation_failed`.
  - The page's own notices ("Sign in →", "Sign in again →") are markdown links in the same list
    of messages. They carry `notice` and keep their link; a reply written by a model never does.
    `ProSubmit.tsx` keeps its links until session 2.
- [x] 8. Compare. Done 2026-12-28. the worst case per address recomputed from the shipped limits, written under
      Findings; `make evals` against the baseline; then the audit skill re-run on
      `services/retriever` (`agentic-architecture.md`, "How a session runs", point 8).
  - The three results are under Findings, 2026-12-28.

## Left open (2026-12-28)
- Live: step 6 in v0.28.0 (#381); step 7 and the pusher's 5 minute connection (owner,
  2026-12-28) in v0.28.1 (#384).
- The ceilings on recordings are still a guess: read the voice spans after a month.
- The paid extraction case `es-tomorrow` failed in one run on 2026-12-23. Cause not looked at.
- `README.md` ("Releasing"), `docs/deploy.md` and the root `CLAUDE.md` still say to push the
  version commit and the back-merge directly; the rulesets take PRs only. What worked for
  v0.25.0: `make release` on `release/vX`, one PR to `main` then one to `develop` from it, both
  merge commits, then the tag pushed.

## Findings

- 2026-12-28, the worst case, summed from the shipped limits and the price table in
  `agent/scripts/evals/traces.py` (not measured). The largest turn: a 100 KiB body read by six
  calls (classifier twice, clarifier three times, composer once), every reply at its cap, four
  written queries (their size is a guess).

  | | One turn | One address a day | One account a day | All anonymous a day |
  |---|---|---|---|---|
  | Chat, plain text (4 bytes a token) | $0.034 | $3.40 (100) | $6.70 (200) | $33 (1,000) |
  | Chat, text chosen to waste tokens (1 byte a token) | $0.080 | $8 | $16 | $80 |
  | Chat, an ordinary turn | $0.001 | $0.10 | $0.20 | $1 |
  | Voice, 90 s | $0.009 | $0.09 (10) | $0.45 (50) | $0.90 (100) |

  - Before: $30-45 an hour on chat and about $250 an hour on voice, per anonymous address.
  - Not bounded: the number of accounts one person makes. A provider retry after a timeout may be
    billed twice. With Redis down nothing counts, and the prepaid balances are the last stop.
- 2026-12-28, `make evals LABEL=chat-limits-after`, experiment `20261228T142603Z`, $0.085 (the
  baseline cost the same): answer_quality 18 passed; clarifier 8; classifier 110 and 1 known gap;
  query_generation 5; resolver 29; retrieval 30; retrieval_vector 6; safety 7; turns 24 passed, 1
  failed, 7 known gaps. No limit cut an answer. Both reds of the baseline pass now.
  - The new red, `venue-misspelt-daste`, is the language detector: it calls a plainly English
    reply German because it quotes the asker's "dasste". Run three times more on the same
    code it passed once, the rate `self-improvement-loop.md` saw in November: known noise.
  - `a-garbled-word` passed by surprise in the baseline and is a known gap again.
- 2026-12-28, the audit skill on `services/retriever`'s chat and voice, at `855be3d`, against
  2026-12-15. The report is `agentic-architecture-report-retriever-2026-12-28.html` in
  `job-reports/agentic-audit/`, git-ignored.
  - Gone: the unbounded history, the voice cap that counted bytes, the uploads read whole, the
    missing time limits, the unpriced voice, the `system` role, the uncapped loops.
  - Still there, both steps of `retrieval-accuracy.md`: a failed search is answered as "nothing
    on", and model-written Cypher can still run (now at most 8 s).
  - New, small: the turn as a whole has no deadline, only its parts; a voice message is sent
    without being read first, and no eval checks transcripts.
- 2026-12-18, read-only from Supabase: the month 2026-11-17 to 2026-12-17 of `conversation_logs`
  and `eval_records`.
  - Traffic: 61 chat requests on 9 days, 40 from the admin account and 21 anonymous. The busiest
    day had 25 turns (2026-11-18); anonymous turns peaked at 10 a day; one session made at most 9
    turns in a day. Step 4's starting guess of 1,000 anonymous turns a day is 100 times the peak.
  - Size: a chat body is at most 3,639 bytes (99% under 2,632) and holds at most 17 messages
    (99% under 15); none has more than 20. The longest message is 172 characters. The 100 KiB
    limit and the last-20 window (step 2) cut nothing a visitor sent.
  - Sub-queries: 61 asks had one, one had two. A cap of 4 (step 5) cuts nothing.
  - Model-written Cypher: none of the month's 54 queries lacks a `$` parameter, and the query
    builder's queries run without parameters (`agent/tools/query_builder.py`), so the path did not
    run once. The retirement's condition in `retrieval-accuracy.md` holds; `laiive.plan_kinds`
    in Phoenix is the second check.
  - Turn time, without errors: 4.2 s for half the turns, 7.5 s at 90%, 16.4 s at 99%, slowest
    62 s (2026-11-19, 11 cards). The 6 turns with errors are all "Failed to DNS resolve address"
    on 2026-11-18, while Aura was paused, and each took 66 to 101 s.

- 2026-12-22, Phoenix after `make traces`: 248 production turns, 2026-10-29 to 2026-12-22.
  - Recordings: none visible. The voice span is on this branch, not deployed.
  - Model calls since 2026-11-17, without 2026-11-18 (48 turns), slowest: moderation 1.8 s,
    classifier 2.8 s, composer 6.5 s, embedding 2.2 s. One composer stage took 13.5 s
    (2026-12-13). Over all 248 turns no model call passed 6.6 s, so 20 s a try (step 6) cuts
    nothing seen.
  - Graph: the execute stage's slowest was 2.6 s in that window. The resolve stage took 15 to 59 s
    in 17 turns outside 2026-11-18, the last on 2026-11-19, and the execute stage after it was
    fast. It reads the graph and may call Nominatim; which of the two waited is not known. Step 6
    has to find out, or its limits may miss it.
  - Nine turns lasted 115 to 1,106 s on paper with no reply composed: their last stage ended
    within 37 s and the turn stayed open. Probably visitors who left. Not a slow call.
  - Loop caps: `laiive.plan_kinds` holds at most 2 plans and never Cypher, which confirms the
    Supabase count. The clarifier ran in 2 turns, one call each. The longest composer reply with
    a token count is 52 tokens (the older gpt-4o replies carry none). The caps of 4, 3 and 300
    (step 5) cut nothing seen.
- 2026-12-23, the slow resolve stage: a dead graph connection, not a slow query and
  probably not Nominatim (the asks read named towns the graph should hold). Of the turns outside
  2026-11-18, by time since the last graph stage: under 30 minutes 1 slow of 150, 30 to 60
  minutes 12 of 17, over 60 minutes 4 of 53. The waits cluster at 15.4 and 31.3 s. The driver
  keeps a connection for 60 minutes by default. The 4 past an hour are not explained; other
  endpoints read the graph without a trace.
  - Reproduced against Aura from the dev box, one trivial read after idling: 15 minutes 16.0 s,
    25 minutes 16.0 s, 35 minutes 15.7 s, 45 minutes 15.7 s; 0.1 s when warm. The driver logs
    "Failed to read from defunct connection". With a 20 minute lifetime, 35 idle minutes: 0.6 s.
    The driver's liveness check (60 s) does not help: 14.5 s. Production still answered at once
    after 20 to 27 idle minutes, the dev box did not after 15, so the lifetime is 5 minutes:
    after 16 idle minutes 0.5 s, against 15.6 s with the default.
  - `timeout=8.0` on `run` was a query parameter: no read was ever limited. The graph tier now
    proves the server stops one.
  - One read of a graph that cannot be reached gives up after 7.5 to 10.9 s (no DNS name,
    refused, silent address), measured from the dev box.
  - The pusher's driver (`services/pusher/agent/graph.py`) keeps connections for the hour too.
    Not changed here.
- 2026-12-22, the eval baseline, experiment `20261222T092914Z`, $0.08: answer_quality 16 passed 1
  failed; clarifier 8; classifier 110 and 1 known gap; query_generation 5; resolver 29; retrieval
  30; retrieval_vector 6; safety 7; turns 25 passed, 1 failed, 6 known gaps.
  - Both failures (`other-ones-get-different-ones`, `everything-in-bergamo`) are the language
    detector reading a plainly English reply as Italian. Not a chat fault. One run is noise: read
    a later red against the reply, not only the count.
  - A first try the same day crashed on import (the four `.venv`s still pointed at the repo's old
    folder; `uv sync` fixed it) and `make evals` then posted the 2026-11-17 run a second time.
    `eval_runs.py` now refuses a run that is already stored.

## Decisions
- Owner, 2026-12-28: 200 chat turns a day for all anonymous visitors together, not 1,000. A full
  day of the largest turns then costs about $7, not $33; the real peak is 10 a day. Set as a Fly
  secret on `laiive-gateway` (`DAILY_CHAT_ANON_MAX`); the default in the code stays 1,000. The
  tables under Findings show the limits as shipped, before this.
- Owner, 2026-12-28: 20 chat turns a day for one anonymous address, not 100. With the total at
  200, two addresses could use up everybody's day; now it takes ten, as before. Cost: people
  behind one address (a bar's wifi, some mobile networks) share the 20. A Fly secret too
  (`DAILY_CHAT_ADDRESS_MAX`); the default in the code stays 100.
- Owner, 2026-12-22: the daily ceilings of step 4 are 1,000 chat turns and 100 recordings for all
  anonymous visitors together, 200 turns and 50 recordings for one signed-in account, and
  100 turns and 10 recordings for one anonymous address. The
  recordings numbers are looked at again once production counts them.
- Owner, 2026-12-17: the decisions and their costs are in `agentic-architecture.md`,
  "Session 1". This plan holds the money caps, the time limits and the small fixes. The Cypher
  retirement and the failed-search wording are in `retrieval-accuracy.md`.
