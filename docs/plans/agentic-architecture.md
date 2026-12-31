---
status: active
step: foundation
next: session 2, promoter submission (pusher), in a fresh session
---
# Agentic architecture

Turn the audit into design decisions, one AI system per session, before any code changes. Each session ends with my decisions written here and the work placed in a plan. The code changes come later, in those plans, one step at a time.

The audit is the one of 2026-12-30, in `job-reports/agentic-audit/`: `agentic-architecture-report-2026-12-30.html` for the diagrams, `report-data-2026-12-30.json` for the text, at commit `edb81c2`. Both are git-ignored, so the table keeps the main findings. It replaces the audit of 2026-12-15 (commit `28d840e`), which session 1 used: five sessions then, eight systems now.

## Status

| # | Session | Audit verdict | Main findings | Already decided or planned | Status |
|---|---|---|---|---|---|
| 1 | Chat turn (retriever) | keep (was simplify) | A failed place lookup is answered as "nothing on", and stored. Event names and descriptions reach the reply model as system text. The turn as a whole has no time limit, only its parts. | Its limits are live (`done/chat-and-voice-limits`). Lookup: `failed-place-lookup`. Event text: `guardrails` part 1. The turn's time limit is not planned. | done 2026-12-17 |
| 2 | Promoter submission (pusher) | extend | No daily ceiling, no size limit of its own, no time limits. A new draft replaces the form. The duplicate rule misses one night worded two ways. | `promoter-limits` holds this session's work. `promoter-form-keeps-edits`, `dedup`. Session 1's rules on ceilings and time limits. | next |
| 3 | City sweep (search) | extend | Auto-write is on unless the `.env` says no. A failed check counts as new, a failed question as nothing. Twin nights pass and weekly parties are held. No time limits, no tracing. | `search-failures`, `dedup`, `sweep-judge` step 4. Mine, 2026-12-30: nobody approves the weekly reports (`deeper-searches`). | todo |
| 4 | City discovery (search) | extend (was restructure) | Dates read off web pages are not checked and still score 0.9. Nights are lost and posts are paid twice. Rejected nights come back. | `city-discovery-pipeline`, blocked on my review of the queue (GATE 5). | todo |
| 5 | Graph backfill (search), new | keep | Its paid lookups are counted nowhere. An outage is stored as "no such place" for seven days. One failed status check starts a second paid job. | All three are placed: `failed-place-lookup`, `search-failures`. | todo |
| 6 | Deeper search (Claude Code), new | restructure | Different nights become one, and doubts get lost. A failed step looks like success. | The readers have no shell since #405. `deeper-searches`: the faults, and the automated run still to design. | todo |
| 7 | Offline tools | extend | The genre script writes new guesses, not the reviewed ones. The readers of flyers, captions, addresses and genres lack test cases. An edited prompt can ship unmeasured. | `genres` step 8, `guardrails` part 1. | todo |
| 8 | Voice input (retriever) | keep | How often a name is misheard is not known. The 90 s cut is not tested on the laptop. | I skipped the recordings on 2026-12-17 and again on 2026-12-30. | done 2026-12-17; the rest is last |

Outside the table: the gateway holds no AI system, but its proxy library needed an upgrade, and that came first: `done/gateway-proxy-upgrade`, live since 2026-12-31.

Findings that span systems are decided where they first come up and reused after: no time limit on model calls (pusher, search), no tracing in the search service, five rules for "the same night", a failure that reads as an empty result.

The order (mine, 2026-12-30): 1. `gateway-proxy-upgrade`, done 2026-12-31. 2. `promoter-form-keeps-edits`. 3. `promoter-limits`, with session 2. 4. `failed-place-lookup`. 5. Event text as data, in `guardrails`. 6. The sweep with `search-failures`, then discovery, the backfill, the deeper search, the offline tools and voice. Why: the upgrade is overdue, then what a promoter loses today, then the limits.

All of these but `promoter-limits` can be built without a session: their choices are under Decisions, "Second audit". A session settles what its row still leaves open.

## How a session runs

1. Start in a fresh session. Read this plan, then the row's system in `report-data-2026-12-30.json`. I open the HTML report at that system for its diagrams.
2. Check the audit against the code as it is now: open every `file:lines` the system's issues and proposal cite. Mark each finding still true, changed or gone, and drop the gone ones.
3. Find what is already decided or planned on each finding: my decisions in plans (open and `done/`), in the root and component `CLAUDE.md` files and in `docs/adr/`, and open plans with steps on it. Show them before asking. A finding that goes against one of my decisions is asked as "keep the decision or change it", with the new evidence.
4. Walk the design questions below, one question dialog each. A question opens with what the code does now, with `file:line`, and one [bracket] line on the idea behind it. Two to four options, the recommended one first; each states its cost in money, speed, work and new ways to fail; "keep as is" is always one of them. Skip a question with no finding and no proposed change, and write "no change".
5. Write each answer under Decisions: the question, my choice, why, and the cost I accepted.
6. Place the work. A step on ground an open plan already covers goes into that plan; any other goes into a new plan, after asking me its roadmap step. Measuring comes first: tracing and an eval baseline before the change they judge, starting from the audit's `validate` line for the system. Each step names its test.
7. Tick the row and set `next:`, then stop: the next row gets its own session. A session changes no code and writes nothing to Aura or Supabase.
8. When a system's steps have shipped, re-run the audit skill on its folder and compare.

## Design questions

Ask them in this order. Reuse an answer an earlier session gave for every system, and ask only whether this system is an exception.

1. **Shape.** Who decides the next step: code (a workflow), the model (an agent), or nobody (one call)? [An agent lets a model choose tools in a loop. It suits tasks whose steps cannot be known in advance, and costs more calls, time and testing. Every system here is a workflow or one call, and the audit proposes no agent.]
2. **Entry.** Who may start it, how much text one request may carry, how often, and the most one caller may spend in a day. [A per-minute rate limit does not cap a day's spend.]
3. **Loops.** For each loop: what repeats, what stops it, the limit, and what happens at the limit. [Every loop needs a number, even a generous one.]
4. **Failure.** The time limit on each model and graph call, the retries, the fallback, and what the person sees. [The OpenAI library waits up to 600 seconds per try and retries twice unless told otherwise.]
5. **Output.** How each reply is checked, and what a bad reply becomes. [JSON mode makes the reply valid JSON; a schema also fixes its fields.]
6. **Writes and people.** Which writes reach the live graph or Supabase with no person checking, and where held rows wait. [A review costs my time; no review puts wrong rows in public answers.]
7. **Untrusted text.** Which outside text (messages, pages, posts) reaches which model, and what that model's output can cause. [The risk is what the output can trigger, not the text itself.]
8. **State.** What survives a crash or a budget stop, and how the next run resumes.
9. **Measure.** What is traced and costed, which eval judges the change, and the baseline to record first. [Without a baseline, no one can show a change helped.]

## Decisions

### Setup (owner, 2026-12-17)

- Roadmap step: `foundation`, beside `specs.md`. The work each session produces goes into the plans of its own steps.
- The guide lives in this plan, not in a skill. If a later agent design needs it, copy the two sections above out then.
- Chat and voice first, then the order in the table.

### Session 1: chat turn and voice input (owner, 2026-12-17)

Checked at `e3413ba`, the trunk; the audited `28d840e` adds only docs. Every finding of both
systems is still true; none is gone. Added: each sub-query can add up to three clarifier calls,
each re-sending the whole conversation (`clarifier.py:66-69, 96-99`), and sub-queries have no cap
(`classifier.py:273`). Read from the installed libraries: driver 6.0.3 takes `timeout=8.0` as a
query parameter; openai 2.14.0 and anthropic 2.6.0 wait 600 s a try and retry twice by default.
The audit's open question on provider limits: both accounts are prepaid (owner), so the balance
is the last stop while nothing tops it up.

1. Shape: no change. No finding and no proposed change: the chat stays a workflow in code, voice
   one call.
2. Entry.
   - Chat size: the gateway refuses a chat body over about 100 KiB, and the page sends only its
     last 20 messages. Why: no cap on count, length or role (`api.py:138-146`) under Fastify's
     1 MiB default; about $30-45 an hour per anonymous address at worst. Cost accepted: a
     follow-up that needs a message older than 20 loses it; about 3 lines. Worst case after it:
     about $3-10 an hour per address, depending on clarifier calls (the question rounded it to
     about $5); the daily ceiling bounds the day.
   - Voice: the recorder stops at 60 s, the gateway refuses an upload with no declared length,
     the retriever keeps the first 90 s (ffmpeg) before the paid call. Why: 8 MiB holds about
     70 minutes at a low bitrate, about $250 an hour per anonymous address; a chunked upload is
     read whole into 512 MB. Cost accepted: ffmpeg as a new dependency of the retriever image,
     about 25 lines, a 400 for a file ffmpeg cannot read. Worst case after it: about $5 an hour
     per address.
   - Daily spend: daily ceilings in the gateway, counted in Redis: a total for anonymous turns and
     recordings, and one per signed-in account; numbers from measured traffic. Past it, "sign in
     to keep going" or "back tomorrow". The prepaid balances are the backstop. Why: per-minute
     limits allow about $10 a day per address even at ordinary turn sizes, against about
     $1-1.50 a day of budget; with Redis down nothing counts. Cost accepted: on a busy day every
     anonymous visitor pauses, not only the abuser; about 25 lines.
3. Loops: at most 4 sub-queries per ask (the rest dropped, with a note), at most 3 clarifier
   calls per turn, a composer reply of at most 300 tokens. Why: neither the sub-queries nor the
   composer's reply had a number. Cost accepted: a five-part ask answers four, a fourth doubt
   stays as typed, an over-long reply is cut mid-sentence.
4. Failure.
   - Time limits now, where the clients are built: 20 s a try and 1 retry for chat models, 60 s
     for Whisper, a real 8 s for graph reads; numbers checked against the slowest 1% in traces;
     `llm.py` keeps them later. Why: up to about 40 minutes a call today, and the graph's 8 s is
     ignored. Cost accepted: a slow but alive provider gives an error instead of a late answer.
   - A failed search is said as one: the composer gets a note per failed search, and failures
     reach the chat as codes worded in the reader's language. The 2026-10-08 rule stays: only
     connection errors skip the composer. Why: errors never reached the composer, so the reply
     said nothing is on; the toast and the fallback sentence are English. Cost accepted: a reply
     may over-explain a small failure.
5. Output: no change. No finding; the output guard stays in `guardrails` part 1.
6. Writes and people: no question asked. The chat writes nothing to the graph, and the chat body
   limit (Entry) bounds each `conversation_logs` row to about 100 KiB, which answers the audit's
   log-size finding. Left: at the anonymous daily total, worst-case rows add the total times
   100 KiB a day, against the 500 MB free tier; honest rows are a few KB.
7. Untrusted text.
   - Model-written Cypher: retire the path, templates only, once a month of traces shows it is
     rare; if not, ask again. Why: the word check misses a `//` inside a string, read mode was
     never tested on Aura, reads have no time limit, counts are dropped, and use is unknown. Cost
     accepted: count and exclusion asks get a plain search; 33 files touched, the query builder,
     its tests and the 10-case Cypher set deleted, classifier prompt v17. It replaces the
     hardening items in `retrieval-accuracy` and `guardrails` part 1.
   - Small fixes, all three: only `user` and `assistant` roles; chat replies without links; a
     failed moderation call flagged on the turn's span, moderation still failing open. Why: a
     forged `system` message reached three models as system text; a description from a promoter
     or a page could put a live link in a reply other people read; unscreened turns went
     unrecorded. Cost accepted: about 5 lines.
8. State: no change. No finding: the browser keeps the conversation, and a cut turn is asked
   again.
9. Measure: first `whisper-1` in `PRICES` and each recording's bytes and seconds on its span; one
   read of a month of traces and `eval_records` (history sizes, sub-queries per ask, the Cypher
   path's share, the slowest 1% of call times) to set the caps; a `make evals` baseline on
   today's code; each change re-runs the suites it touches. Skipped: a transcript eval in five
   languages, which needs my recordings. Cost accepted: about 10 lines, an hour of reading, one
   eval run.

- Placement changes the setup rule for this session's caps. A new plan,
  `done/chat-and-voice-limits.md`, step `urgent-product-fix`, holds the measuring, the caps, the time
  limits and the three small fixes. By the rule, the Cypher retirement and the failed-search
  wording go into `retrieval-accuracy` (step 9); `guardrails` part 1's `EXPLAIN` item and
  `repo-cleanup`'s two query-builder items are superseded. Why: by the rule the exposure would
  stay open until steps 8 to 10. Cost accepted: three or four PRs ahead of the roadmap, and a
  stretched label, since these also fit `guardrails`.
- Reused by later sessions, asked again only as exceptions: daily ceilings in the gateway with
  the prepaid balances behind them; time limits where each service builds its clients; measuring
  before each change.

### Second audit (owner, 2026-12-30)

The report reads `edb81c2`. Its findings were checked against `develop` at `52cdcdd`; since the
report only the deeper search has changed. Gone: the shell of the deeper search's readers (#405).
The others still stand. New, from checking the gateway's library versions: `gateway-proxy-upgrade`.

The repository is public, on purpose (owner, 2026-12-30). So a plan says what to build; what does
not belong in public is in Claude Code's private memory on my laptop, note `private-plan-notes`.

Decisions kept or changed, where the report went against one:

1. Auto-write (mine, 2026-10-08: on; off in the `.env` since 2026-12-24). Changed: off in the code
   too. Why: one lost line would publish a week of unread rows. Cost accepted: a new machine writes
   nothing until someone switches it on. In `search-failures`.
2. "The same night" (2026-10-08: only the search service compares across a whole town, so a promoter
   is never refused over a similar name). Kept; only the code that compares two names is shared.
   Cost accepted: the rules stay different, on purpose. In `dedup`.
3. Taking over a swept night (2026-10-16: publishing creates and verifies in one go). Changed, once
   `ownership-e3` can verify: the take-over then waits as a claim. Why: today the first promoter to
   publish it owns it, verified. Cost accepted: until then it stays so.
4. Hand-listed sites in discovery (2026-11-10: the agenda stage reads every active dated site).
   Changed: the sweep alone reads them. Why: it has each site's reading rules and discovery has
   not. Cost accepted: their nights come with the weekly report, not in the queue. In
   `city-discovery-pipeline`.
5. The weekly readers (2026-12-24: agents every week until automated). Kept until that run is
   designed. The report's idea, a fixed job every week and the agents once a month, is input for it.
   In `deeper-searches`.
6. Voice (2026-12-17: no recordings to measure with). Kept, and no ffmpeg on the laptop either. Cost
   accepted: nobody knows how often a name is misheard, and the test of the 90 s cut is skipped
   here.

Choices on new ground:

7. The promoter's form: after a hand edit the chat may still change the field, starting from the
   edited form. Not a lock. In `promoter-form-keeps-edits`.
8. Steps: `gateway-proxy-upgrade`, `promoter-form-keeps-edits` and `promoter-limits` are
   `urgent-product-fix`; `failed-place-lookup` is `retrieval`; `search-failures` is `supply`; event
   text as data is an early step of `guardrails`, with no plan of its own.

Facts from me:

- OpenAI and Anthropic stay prepaid, as in session 1.
- Tavily gives 1,000 credits a month.
- I switched off the OpenAI key on 2026-12-24. It was not a leak.
