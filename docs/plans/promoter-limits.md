---
status: active
step: urgent-product-fix
next: release `feat/promoter-limits` (gateway, site, pusher last, for the voice)
---
# Promoter limits

What `done/chat-and-voice-limits.md` did for the public chat, for the promoter's chat and uploads.
They were left to session 2 of `agentic-architecture.md`; this plan holds that session's work.

## What is open today

Checked on 2026-12-30.

- No daily ceiling: `daily(...)` counts only `chat` and `voice` (`services/gateway/src/daily.ts:14`)
  and the promoter routes do not call it (`proxy.ts:141-159`). Only 120 requests a minute hold them
  (`config.ts:102`).
- No size limit of its own: a promoter's turn may carry 1 MiB, Fastify's default. The public chat
  stops at 100 KiB.
- No time limit: the pusher's three OpenAI clients are built with a key and nothing else
  (`conversation.py:39`, `converters.py:21`, `graph.py:22`), so 600 s a try and two retries.
- No cap on a reply's length, on the number of messages, or on the length of a draft's fields
  (`laiive_shared/cards.py:111-142`). A walk sent by the page is not held to 25 drafts.
- A `system` message from the browser is accepted (`services/pusher/agent/api.py:77`). The chat has
  refused it since 2026-12-28.
- A recording is limited in size, not in seconds (`laiive_shared/speech.py:27`). The chat cuts at
  90 s with ffmpeg, which the pusher's image lacks.
- Replies show links (`ProSubmit.tsx:354-359`). The chat's no longer do.

The worst case in money was worked out on 2026-12-30. It is in Claude Code's private memory on the
owner's laptop, note `private-plan-notes`: read it before session 2.

## Steps

- [x] 1. Measure, read only. Done 2027-01-02, under Findings. From `conversation_logs`: promoter turns a day and an account, the
      largest body, messages in a conversation. From Phoenix: the slowest reading, reply, flyer and
      recording, and the length of the recordings (the voice span is live since 2026-12-22). A sheet
      of 25 events is the largest honest turn: send one and note its size and time.
- [x] 2. Session 2: the owner picks the numbers below and answers the questions at the end.
      Done 2027-01-02, under Decisions.
- [x] 3. Daily ceilings for an account: promoter turns, and uploads (recordings, flyers and
      documents together). Two more kinds in `daily.ts`, with their variables in `.env.example`. A
      walk of 25 events is at least 25 turns. The page says "back tomorrow" in the five languages.
      Tests: `daily.test.ts` (the next one is refused, another account passes, a new day starts at
      zero) and `ProSubmit.test.tsx` (the words, and the form stays).
- [x] 4. A size limit on `/api/push/chat`, the way `CHAT_MAX_BYTES` is set. Twenty-five drafts and
      their conversation must fit. Test: one byte over gets a 413, the largest honest turn passes.
- [x] 5. Time limits where the clients are built, from step 1's slowest 1%. A starting guess: 60 s
      and one retry for reading a sheet, 20 s and one retry for the rest. A cap on each reply, wide
      enough for 25 events. Tests: each client carries its limit; a slow model gives the promoter an
      error to act on and leaves the form as it was.
- [x] 6. What a request may hold: only `user` and `assistant` messages, a number of them, 25 drafts,
      a length for each field. A field too long is cut, not refused. A ticket link must be a web
      address, checked by the server and not only by the page (`EventForm.tsx:72-95`): in the shared
      writer, so every way in has it. Tests: a `system` message gets a 422; 26 drafts are
      refused; a 10,000-character name is cut; a link that is no web address is refused.
- [x] 7. Recordings in seconds, by the owner's choice below. Test: a three-minute recording is not
      paid in full.
- [x] 8. Replies without links, as in the chat. Test: a reply with a markdown link shows none; the
      page's own notices keep theirs.
- [x] The four faults under "Also for the session", by the owner's answers below.
- [x] 9. Compare: the worst case again, from the shipped limits; `make evals-pusher` against step 1;
      then the audit skill on `services/pusher`.

## Findings (step 1, 2027-01-02)

Real use is still too little to set a number from, so the numbers come from the largest honest job:
a typed programme of 25 nights, invented, on the production model.

| What | Size | Time |
| --- | --- | --- |
| The sheet of 25, first turn (three runs) | 19 KB | 18 to 19 s; 16 to 17 s of it is the reading, 3,400 tokens out |
| The last form of its walk, one correction a night (three runs) | 52 KB, 99 messages | 3 s |
| The whole walk | 50 turns | about $0.05 |
| A photo of a poster with one night | 0.1 MB | 2.5 s |
| A photo of a poster with 25 nights (two runs) | 2.3 MB | 31 and 34 s, up to 2,100 tokens out |
| A chat reply | 33 to 56 tokens | 1 to 4 s |

- Step 5's guess of 20 s for everything but a sheet would cut the photo of a full poster: reading a
  photo belongs with reading a sheet, at 60 s.
- One short call took 11 s and one 12 s, next to larger ones. 20 s leaves room for that, 10 s would not.
- The fields read from the sheet: the longest description had 157 characters, the longest link 70.
- Recordings: none from the promoter's page in the traces, so their length is still unknown.

## Questions for session 2

- The numbers of steps 3 to 6. A starting guess: 300 turns and 50 uploads a day for one account.
- A recording's length. (a) The promoter's voice goes through the chat's own `/api/transcribe`,
  which already cuts at 90 s, has its time limit and its ceiling: nothing new to build, and 90 s is
  the most one note may last. (b) ffmpeg in the pusher's image: any length we choose, about 450 MB
  more. (a) is my pick.

Also for the session, from the audit:

- A field the form does not show is published: `venue_type`, guessed by the model
  (`EventForm.tsx:20-32, 327-330`). Show it, or leave it out.
- A flyer with no hour can be published as 00:00, stated as a fact: the writer takes a promoter's
  midnight at its word (`neo4j_writer.py:711-712`).
- A walk stops at a night that already exists: the page shows the message and never offers the next
  event (`ProSubmit.tsx:278-283`).
- After a dropped connection the second try can answer "already exists" for a night the first try
  has just written (`services/pusher/agent/graph.py:95-104`). The promoter reads a failure.
- The flyer reading has no version number and no case of its own; its cases wait for the owner's
  labelled flyers (`admin-reviews.md`).

## Decisions

- Owner, 2026-12-30: step `urgent-product-fix`, like `done/chat-and-voice-limits.md`, instead of
  waiting for `guardrails` (step 10 of the roadmap).
- Owner, 2026-12-30: OpenAI and Anthropic stay prepaid, as in session 1.
- Owner, 2027-01-02, session 2, the numbers: 300 turns, 50 files and 50 recordings a day for one
  account; 1,000 turns a day for all promoters together; 200 KB, 200 messages and 25 events in one
  request; 60 s to read a programme or a photo and 20 s for the rest, one retry; 8,000 tokens for a
  reading and 300 for a reply; 90 s for a recording, through the public chat's `/api/transcribe`.
- Owner, same day, the four faults: `venue_type` is published only for a hall the graph knows; a
  flyer with no hour leaves the hour empty and the chat asks; a set that meets a night already on
  laiive offers the next one; a publish that worked before its connection dropped says so.
- A full account is counted before the total of all promoters, so what it is refused takes nothing
  from the others. A turn refused for its size is not counted at all.
- The hour. The model wrote `T00:00` for 29 of 29 nights with no hour and for 16 of 16 at midnight,
  so nothing in its answer tells them apart. Code reads the words instead, in the five languages:
  no prompt changed. One text gets one answer: in a list with a night at midnight, the nights with no
  hour keep 00:00 too. The form shows the day and the hour apart, because one picker for both shows
  nothing for a day without an hour.
- A reading cut at 8,000 tokens keeps the events that were written to their end and asks for the
  rest. With a form open it changes nothing, and the page gives the message back.
- After a publish the next form opens at once, not with the chat's reply: a walk goes on when the
  reply fails or the day's messages are used up.
- From the review of the branch (2027-01-02): a reply that fails does not lose what was read;
  `walk.state` carries the doubts of every waiting night, so a date that does not add up is marked
  also when the chat is silent; once a form is open the page leaves out the oldest lines until the
  message fits in 200 KB; and a form cannot be published while the chat is still answering.
- Field lengths, mine: 2,000 characters for the description, 300 for the address, 200 for a name, 50
  artists. The longest description of the invented programme had 157.
- An account's own night published twice says "you already published this event" with the way to its
  organisation page: what a second sending changed was not applied, so "published" alone would hide it.
- Step 9, 2027-01-02. The refine set passes 32 of 32. In the extraction set only `es-tomorrow` is red,
  as on `develop`. The largest honest programme (25 nights, 19 kB) is read in 18 s; one of 90 nights
  takes 40 s and gives its first 25, and the chat says so.
- The audit skill on `services/pusher`, against 2026-12-30: both high findings are closed, no limits
  and a chat turn that overwrote the form. Its verdict is to keep the design. Two of
  its three medium findings are fixed on the same branch (owner, 2027-01-02): an extraction that does
  not parse is an error and no longer a blank form (60 live greetings still read as "no events"), and
  a refused request is logged without its text. The third is the duplicate rule, which has its own
  plans (`dedup`, `ownership-e3`). The report is `agentic-architecture-report-pusher-2027-01-02.html` in `job-reports/agentic-audit/`,
  git-ignored.
- From session 1, unless session 2 finds an exception: ceilings in the gateway, time limits where a
  service builds its clients, measuring before each change.
