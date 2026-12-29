---
status: done
step: retrieval
next: none; parallel sub-queries (step 6) come back only if traffic shows a need, and "Rock in Roma" stays as it is (owner, 2026-12-29)
---
# Retrieval accuracy (program phase 5)

No change ships without a recall or precision number from the evals step.

## Steps
In the owner's order of 2026-12-28, one PR each.

- [x] 1. Vibe search filters first, then ranks. `build_vector_query` asked the index for the 20
      nearest events of the whole graph, over ones included, and filtered those by city and date.
      Now the constraints filter and `vector.similarity.cosine` scores what is left; `vector_k`
      is gone. No Aura write. Done 2026-12-28.
      Test: two vector cases with a `crowd`, 25 nearer events that are over or in another city.
- [x] 2. A failed search is said as one (owner, 2026-12-17, `agentic-architecture.md` session 1).
      Today an embedding or query error, or one unreachable plan of two, goes to
      `result.errors`, which the composer never reads, so the reply says nothing is on
      (`pipeline.py:428-430, 506-513`, `composer.py:69-70`). The composer gets a note per
      failed search ("it could not be checked; never say nothing is on"). Failures reach the
      chat as codes it words in the reader's language, as `graph_unavailable` does; the
      classifier's and the composer's failures too (today an English toast and an English
      sentence). The 2026-10-08 rule stays: only connection errors skip the composer
      (`answers-and-direct-sweeps.md`). Test: a pipeline unit test (an embedding error reaches
      the notes), a composer eval case (a failed search is never "nothing on"), a frontend test
      per code.
      Built 2026-12-28. A broken search adds a note naming it, and with no cards the reply's
      situation is `search_failed`, not `empty` (composer prompt v7). No way out is counted after
      one: "nothing matched" is not known. A dead classifier sends the code `question_unread`, a
      dead composer `reply_failed`; both also land in `eval_records.errors`. The chat words every
      code in five languages, under whatever cards and words are already there, and an unknown
      code gets the generic line: no English toast. Left as it was: a classifier that answers bad
      JSON twice still asks what to search for.
- [x] 3. Retire the model-written Cypher path (owner, 2026-12-17, `agentic-architecture.md`
      session 1). It replaces this item: "`QueryBuilderTool`: schema-aware few-shot, `EXPLAIN`
      before execute, one repair on error or zero rows, standard return shape, cache by
      question shape". First, `done/chat-and-voice-limits.md` step 1 counts the path's share of
      plans; if it is not rare, back to the owner. Goes: `needs_custom_cypher` (field, prompt
      line, classifier prompt v17), the router branch, `_execute_llm_cypher`,
      `flexible_rows_to_cards`, `query_builder.py` and its tests, `validate_read_only`,
      `get_schema`, the query-generation eval set (10 cases), the bench's `query_builder` role
      and the admin console's bench tabs: 33 files. Count and exclusion asks then get a plain
      search. Test: the unit suites, then `make evals` against that plan's baseline.
      Why: the word check misses a `//` inside a string (`safety_guard.py:64`), read mode was
      never tested on Aura, reads have no time limit, counts are dropped, and the
      query-generation set was flaky on develop (qg_002 and qg_003 failed in 4 of 7 runs,
      2026-10-20, `done/event-groups-and-scenarios.md`).
      The condition is met: none of the month's 54 queries was model-written
      (2026-11-17 to 2026-12-17, `done/chat-and-voice-limits.md`, Findings).
      Done 2026-12-28 as listed: about 1,200 lines fewer. The four Cypher-guard safety cases went
      with the guard; the injection and moderation cases stay. The admin console loses its query
      builder tab. Old bench rows and eval runs stay in Supabase, so its role check is unchanged,
      and the Experiments tab still draws the old query-generation runs.
- [x] 3b. "Not rock" leaves rock out (owner, 2026-12-29: before 4a). The ask was a plain search
      and the reply claimed the exclusion. A new constraint, `not_genres`, holds genres and event
      formats; every leg applies it as the negation of the genre filter, so "not rock" leaves
      indie-rock out too, by the event's own genres or its artists'. It carries over to the next
      turn; a genre asked for and left out at once keeps the newer one (`settle_genres`). A thin
      answer counts "with rock included". Classifier prompt v18, composer unchanged.
      An event with no genre stays in the answer, and the reply is told how many there are.
      Test: ten classifier cases, three template and nearby cases, one vibe case, two turns
      (one is the closed gap `follow-up-leaves-a-genre-out`), unit tests. Done 2026-12-29.
- [x] 3c. Small fixes before 4a (owner, 2026-12-29), no prompt change. A word that is a genre and
      a format ("dj-set", "jam-session") matches either. A kind of night the classifier files as a
      vibe ("jam sessions", "open mic", "parties") is asked for as a genre (`format_is_no_vibe`).
      The note about searches over the cap names only the ones that did not run. Done 2026-12-29.
- [x] 4a. `router.route` picks one leg, and `free_text` beats structured constraints. A plan should
      carry several legs whose results fuse.
      Built 2026-12-29 as a sort, not a fusion: the measurements below say the vibe score orders
      well and cuts badly. Beside a city, a genre, a date or a position, the vibe sorts what the
      template or nearby search finds (`build_template_query`, `build_nearby_query`, the box) and
      drops nothing; "near me" no longer ignores it. A town's own 20 km come before better fits
      further out, and the other nights of a show come after the rest (`repeats_last`). The
      likeness search with its 0.70 stays for a festival name the graph does not hold
      (`free_text_is_name`) and for a vibe with nothing beside it. If the vibe cannot be embedded,
      the plain results stand and the reply says so. No prompt change.
      Owner, 2026-12-29: when nothing fits the mood, show the normal results and say so. So the
      reply says the closest come first, never that the events are that (`vibe_note`).
      Test: three graph cases (same events, best fit on top), one turn, one composer case, unit.
- [x] 4a2. A venue with no kind on file is not hidden (owner, 2026-12-29: before 4b). "Clubs in
      Milano" kept 9 of 757 events, since 734 are at a venue whose `venue_type` nobody recorded.
      For club, bar and concert hall such a venue now comes in after the known ones, the closest
      first (`UNTYPED_LIKE`), and the reply says some may not be that (`venue_kind_note`). A venue
      filed as another kind stays out. Arena and open air stay strict: the sort does not find
      them. A thin answer counts "any kind of venue". No prompt change, no Aura write.
      Test: one graph case, one composer case, unit tests. Done 2026-12-29.
- [x] 4b. Full-text index over event name/description and artist names, as its own leg.
      Built 2026-12-29 without the index and without a leg: the names people miss are in the
      event's own name, and reading every title costs 0.1 s at most. An artist's name now matches
      the line-up or the event's name, by whole words (`title_regex`). The nights the artist plays
      come first, then those that name them, then names it is a part of (`PLAYS_RANK`), and the
      reply says the middle ones may be tributes (`title_note`). A name only titles hold is no
      longer unknown, and "The Jazz Room" filed as a venue is looked for there. "A Queen tribute"
      drops the tribute filter: 58 of 87 Queen nights are not marked as one. Descriptions are not
      read: over 24 names they added 2 events. Classifier prompt v19: "music by X" and "a tribute
      to X" name the artist, and "where is X?" is not near me. No Aura write.
      Test: three retrieval cases, one ranking case, one resolver case, three classifier cases,
      unit tests; the known gap `named-event` is closed. Done 2026-12-29.
- [x] 4c. The slow name check (owner, 2026-12-29: before step 5). The resolver reads each list of
      names as one row instead of a row per name. Same lists, no cache, so a new artist is known at
      once. No prompt change, no Aura write. Done 2026-12-29.
- [x] 5. Empty-result ladder: drop the weakest constraint, widen dates, widen radius; report each
      rung through `Outcome.note`.
      First rung done 2026-10-14 in `conversation-improvements.md` step 3: a thin answer
      counts each constraint dropped on its own (`Executor.alternatives`) and the reply
      suggests the one with events, with its count. That is where it stays: the best rung is
      not run as the answer (owner, 2026-12-29), and combining rungs is not needed. Closed
      2026-12-29, no code change.
      Owner, 2026-10-10: when nothing matches, the reply says so plainly and suggests a
      concrete way to widen, from what the ladder found ("no rock in Torino this week;
      3 next week"). The replay's "rock in Torino" and "DJ in Bergamo" turns had no
      entries in the graph; today's reply says "none" but suggests blindly.
- [ ] 6. `pipeline.run_turn` runs sub-queries serially. Run them in a thread pool (never
      `async def` around blocking work) and fuse with reciprocal rank fusion over time,
      distance, geocode precision, text and vector score.
      Not built: only if traffic shows a need, and it does not yet (findings, 2026-12-29).
- [x] 7. The weak spots left open below (owner, 2026-12-29: fix them, then close). Classifier
      prompt v20 and code, no Aura write. Done 2026-12-29.
      - Language: a message with none of its own ("Coldplay", "jazz Milano") takes the page's,
        which the chat now sends as `language`; a misspelt word counts as the word meant.
      - An event's own name is searched by name, and a night called exactly that is not said to be
        a tribute. A surname stays as typed ("morricone").
      - Clubbing words are the genre `club-night` and DJs `dj-set`: the format, or dance music
        when the format does not say otherwise. "Clubs in X" is still the kind of venue.
      - A one-word mood is embedded as a line the classifier writes for it (`vibe_line`).
      - `not_cities`: "the towns around it, not Bergamo itself".
      - A venue with a number for a name ("dieci 10") is no hour. "Coming up" is no time window.
      Test: 14 classifier, 3 retrieval and the unit cases; the five turns known gaps are closed.

## Findings
- 2026-12-28, the vibe search on the live graph, read only (14,850 events, 11,912 upcoming, all
  with an embedding): 6 vibe asks in London, Barcelona, Madrid, San Francisco, Milano, Lisboa and
  Bergamo. 26 of the 42 came back empty, and 14 of those 26 had events at or over the 0.70 score.
  "Intimate candle-lit jazz" in Barcelona: 0, with 109 over the score.
  - The score is loose: over it means near, not right. Two vaguer asks ("somewhere small, just a
    voice and a guitar", "something to dance to with friends") stay empty in most of the cities
    with the filter first, because nothing reaches 0.70.
    The threshold is not changed here.
  - Time per read, median from the dev box, old against new: London (4,331 upcoming) 0.12 and
    0.48 s, Barcelona 0.13 and 0.28 s, Bergamo 0.12 and 0.14 s, no place named 0.15 and 1.19 s.
  - After the change, the same 42 asks through the executor: 12 empty, none with an error.
  - The owner's `make evals`, experiment `20261228T184213Z`, $0.083, against `20261228T142603Z`:
    retrieval_vector 8 of 8 (6 of 6), turns 25 passed, 1 failed, 6 known gaps (24, 1, 7),
    answer_quality 16 of 18 (18 of 18), the other suites the same. The three reds
    (`empty-suggests-the-counted-way-out`, `other-ones-get-different-ones`,
    `everything-in-bergamo`) are the language detector reading a plainly English reply as
    Italian; none ran the vibe search.
- The month 2026-11-17 to 2026-12-17 (`done/chat-and-voice-limits.md`): 61 asks had one
  sub-query and one had two, so running them in parallel would help almost nobody yet.
- 2026-12-28, three replies each to a broken search, composer v6 then v7. "Jazz in Bergamo
  tonight?": "No jazz nights turned up in Bergamo tonight" (3 of 3), then "I couldn't check
  tonight's jazz in Bergamo just now" (3 of 3). Torino in Italian, and Bergamo broken beside a
  Madrid that answered: the same, 3 of 3 wrong before and 3 of 3 right after.
- 2026-12-28, ten count, "most" and "not X" asks on the live graph, read only, one run each, before
  and after step 3. The model-written path took 6 of the 10. "How many concerts are in Barcelona
  this weekend?": it said none, the plain search finds over 50. Two others found nothing either way.
  - Lost: "the cheapest gig in London this week" came back as one gig (not checked); now over 50,
    and the reply says it cannot tell the cheapest. "Which venue has the most events?" with no
    place gets a reply that it cannot compare venues; before, it named one from the ten rows read.
  - Closed by step 3b: a "not X" ask is a plain search, but the reply claims the exclusion.
    "Concerts in Bergamo this week but not rock" says "40 non-rock options", with an
    alternative-rock night among them.
- The same day the evals' language detector moved to `gpt-6-luna` (its own PR): the reds of
  `20261228T184213Z` were its misreadings.
- 2026-12-29, the owner's `make evals` for steps 2 and 3 together (composer v7, classifier v17),
  experiment `20261229T080320Z`, $0.083, against `20261228T184213Z`: no reds. answer_quality 21 of
  21 (16 of 18), turns 26 passed, 0 failed, 6 known gaps (25, 1, 6), classifier 110 and 1 as
  before, the other shared suites the same. query_generation is gone and safety has 3 cases (7).
  The run is unlabelled.
  - Its graph reads were slow (retrieval median 514 ms a case, 33 before): a cold test database.
    The same cases run twice on one container: up to 4 s a case, then 0.07 s for the same ones.
- 2026-12-29, the live graph, read only: 5,701 of 11,803 upcoming events have no genre, their own
  or their artists', and 708 state no format. So a genre left out is only what is filed under it.
  - "Concerts in Bergamo this week but not rock", 4 of 4 after step 3b: 39 events, none filed as
    rock, 15 with no genre, and the reply says both. Nine more asks in English, Italian and Spanish
    (techno, jazz, metal, rock, DJ sets, tribute bands): none leaked. One of them, "something loud
    in Milano but not metal", found nothing.
- Closed by step 3c, found the same day, older than this plan: a format that is also a genre slug
  was searched as a genre only. "Jam session" found 1 of the 244 upcoming ones, "dj set" 15 of
  1,227, "open mic" 0 of 17. After it, live: jam sessions in Barcelona over 50, DJ sets in Bergamo
  22, open mics in London 9, every card of the kind asked for.
- 2026-12-29, the owner's `make evals LABEL=not-rock` for step 3b, experiment `20261229T093507Z`,
  $0.094: classifier 120 passed and 1 known gap, turns 28 passed and 5 known gaps, answer_quality
  20 of 21, the rest all passed. The red, `searches-left-out-are-said`, was not step 3b's: 20 more
  replies all passed the check, but 4 said a town was not searched that was. 0 of 30 after 3c.
- Closed for towns by step 7: only genres and formats can be left out. "Not in Bergamo" is still the known gap
  `towns-around-not-the-city`, and a venue or an artist has no "not" either.
- 2026-12-29, before step 4a, live graph, read only, 19 vibe asks once each: 12 of 16 about a city
  found nothing while the same filters without the vibe found 6 to 50 events in all 16; 3 of 3
  "near me" asks ignored the vibe. The score is no yes or no: "intimate candle-lit" kept 0 of 80
  jazz nights in Barcelona at 0.70, and 30 once the word "jazz" was added, because they are jazz.
- 2026-12-29, the sort of step 4a, 18 asks, the first ten shows of each rated by `gpt-6-luna` twice
  (clashes 0, unclear 1, fits 2) without knowing the order they came from: 0.78 by date, 1.21 by
  vibe. Four other wordings of the embedded text scored 1.16 to 1.29, none better on clearly more
  asks than it was worse on, so the user's words are embedded as they are. Weak spots: a single
  word ("intimate" in Barcelona brings adult parties first, 0.45 against 0.80 by date; "chill" 0.35
  against 1.00) and "just a voice and a guitar" in Madrid (0.05 against 0.35).
- Open, seen the same day: the classifier sometimes adds `venue_type: club` to "un posto dove
  ballare" (2 of 3 runs, 9 results against 50), and 8,734 of 11,792 upcoming events are
  at a venue with no type, so that filter hides most of them.
- 2026-12-29, the owner's `make evals LABEL=mood-sort` for steps 3c and 4a, experiment
  `20261229T102928Z`, commit `e09c4b0`, $0.094: 295 passed, 6 xfailed, 3 xpassed, 0 failed. Against
  `20261229T093507Z` no case got worse and `searches-left-out-are-said` passes again. Both steps
  are merged (#395, #396).
- 2026-12-29, step 4a2, live graph, read only: the first 12 untyped venues of 12 asks, judged by
  `gpt-6-luna`. For club, bar and concert hall (9 asks), 61 of the kind by closeness against 32 by
  date; for arena and open air (3 asks), 1 of 36 either way. After it "un posto dove ballare a
  Milano" finds 50 against 9 and "jazz bars in London" 50, all of those at untyped venues.
- Closed by step 7: "discoteche a Bergamo" and "clubbing" set genre `club` and venue type `club` together, so
  only events tagged with that genre come back (10, all in Milano, for Bergamo).
- 2026-12-29, step 4b, live graph, read only: upcoming nights with the name on the line-up against
  in the title only: Coldplay 5 and 49, Hans Zimmer 4 and 35, Queen 13 and 76, Morricone 1 and
  22, Ludovico Einaudi 0 and 15. "Dov'è il concerto candlelight con le musiche di morricone?" found
  it 7 of 10 times with prompt v18 and 10 of 10 with v19. A search anywhere takes 0.30 s against
  0.24, around a town 0.13 against 0.12.
- Closed by step 4c, older than step 4b: any ask with an artist, a venue or a festival name reads the names of all
  14,332 artists to check the spelling (`resolver._artists`; 707 when it was written). It takes
  1.6 to 2 s from the dev box. Six at once reach the 10 s limit, and then the check is skipped
  without a word: "Queen tribute in London" found nothing that way.
  - The time went into the driver making 14,332 rows in Python, not into the network: reading them
    without pages still failed with six at once. As one row, from the dev box: a known name 0.5 s
    (1.7), an unknown one 1.5 s (3.7), ten at once under 2 s and 5.3 s, none skipped.
  - In production it hurt less: the resolve step took 84 ms in the middle over 28 December turns,
    and 394 ms on the one with an unknown name (traces up to 2026-12-22). 12,533 of the artists
    were added in December.
- Closed by step 7: the classifier writes "Ennio Morricone" for "morricone", so the nights that say only the
  surname are missed (15 of 23 found); a prompt line did not change it. An event's own name with no
  artist in it is still read as a genre or a mood ("swing my friend milano" is genre swing). Three
  short Italian or name-only asks were answered in English or Spanish.
- 2026-12-29, the owner's `make evals LABEL=names-in-titles` for steps 4a2 and 4b, experiment
  `20261229T121624Z`, commit `3ddbe37`, $0.099: 307 passed, 5 xfailed, 3 xpassed, 0 failed. Against
  `20261229T102928Z` no case got worse, `named-event` went from known gap to passed, and the 8 new
  cases pass.
- 2026-12-29, before step 5, production traces from October to 2026-12-22, totals only: of 236 searches,
  28 found nothing and 35 found 1 to 4 events. All 28 had events with one constraint dropped, so
  combining rungs is not needed. In the order later date, any price, any genre, the user's own
  towns, the first rung with events is the date for 14, the price for 4, the genre for 4 and a
  town for 3; the other 3 had a way out only without the venue or the artist they named.
- 2026-12-29, for step 6, production traces from 2026-10-29 to 2026-12-22: of 233 turns that searched, 230
  ran one search and 3 ran two. Side by side those 3 would have saved at most 0.06, 0.24 and
  1.5 s, of turns of 5 to 9 s. A turn's searches take 0.27 s (median).

- 2026-12-29, step 7, live. Classifier v19 against v20: "discoteche a Bergamo" 10 nights, all in Milano,
  against 33 around Bergamo; "morricone" 23 of 23 nights; "coming up", "prossimi concerti" and
  "próximos conciertos" got an invented window of 10 to 30 days, or the rest of the month
  (8 of 8 on the 29th), and now none (6 of 6).
  - One-word moods, 18 asks, the first ten rated blind three times by `gpt-6-luna` (0 to 2):
    0.99 by date, 1.17 by the word, 1.56 by a written line, better on 15 and worse on 2. The
    line was written by `gpt-6-luna` there. With the classifier's own line, a second run: 0.94,
    1.20 and 1.50, better on 10 and worse on 2; it wrote none for 4 of the 18, which then go by
    the word. Longer asks keep the user's words.
  - Left as it is (decisions): a festival the graph does not hold ("Rock in Roma") shows ten nights with a
    likeness to its name under a reply that says it was not found.

- 2026-12-29, the owner's `make evals LABEL=weak-spots` for step 7, experiment `20261229T163421Z`,
  commit `519327c`, $0.122: 282 passed, 2 xfailed, 1 xpassed, 0 failed. Turns 34 of 34, from 29
  and 5 known gaps. Against `20261229T121624Z` one case moved the other way, the known gap
  `my-usual-places-are-those-places-it`, which comes and goes.

## Decisions
- Owner, 2026-12-29: "Rock in Roma" is not fixed for now. The words may ask for rock concerts in
  Rome as much as for the festival, so the events shown under it stay.
- 2026-12-29, step 7: a `dj-set` left out ("no DJ sets") leaves out the stated format only, so
  techno stays.
- Owner, 2026-12-29, step 5: an empty search only suggests, as it does now. It does not show the
  nearest events in place of an answer, and there is no button.
- 2026-12-29, step 4b: no full-text index while a scan of the titles is this cheap (14,850
  events). Worth another look if title reads pass half a second.
- 2026-12-29, step 3b: an event with no genre is kept when a genre is left out. Dropping them
  would hide about half of what is on; the reply says some nights list no genre.
- Owner, 2026-12-28: the order above. The vibe search first; parallel sub-queries last, and only
  if traffic shows a need.
