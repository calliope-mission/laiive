---
status: active
step: supply
next: the weekly run of Thursday 2026-12-31 at 15:37, the eight cities with the readers that have no shell and the eight towns from their sweeps
---
# Deeper searches

A deeper search is a search of one city run from Claude Code, next to the weekly sweep.
Madrid's first one (2026-12-23) wrote 1,774 nights where the sweep of the same day found 155.

Owner, 2026-12-24: Barcelona, Madrid, San Francisco, London, Milano, Lisboa, Porto and
Bergamo get a deeper search every week. Claude Code runs it until a workflow repeats it
without Claude Code.

The step is `supply` (owner, 2026-12-24).

## Why it finds more than the sweep

- The sweep asks a search engine eight to twelve questions and reads the 25 pages that come
  back. A hall that no answer names is never read.
- The deeper search starts from the halls. It finds a city's halls, opens each hall's own
  calendar and reads every night on it, month by month.
- It costs no Tavily credit and no API call of ours: it runs on the Claude Code plan.
- It cannot run in Prefect as it is: it needs a Claude Code session. That is the gap the
  last step closes.

## Method

1. One search agent per part of the city's scene. Five for a big city: rock, pop and indie
   halls and arenas; jazz, folk and small rooms; clubs and electronic nights; listing and
   ticket sites; classical, opera and Candlelight. Four for Lisboa and Porto (listings and
   classical together). Two for Bergamo (the city and its ring; the rest of the province).
2. Each agent follows the same brief, `.claude/agents/deep-search-reader.md`, and writes the
   nights it reads as JSON, one file per hall. A date counts only if the agent read it on a
   page. The agents have no shell (see "Readers without a shell").
3. The rows of a city are merged. Twins go: against each other, against the week's sweep
   report and against the graph's upcoming nights. Hall names are brought to the name the
   graph already holds, so no hall is written twice under two spellings.
4. The rows are reviewed against the owner's rules: music only; the city or a nearby town
   under its own name; a real hall; a named night or act; a date read on a page; one row per
   night, never one for a whole festival. Madrid's answers of 2026-12-23 stand: Candlelight,
   house shows and staged opera are in; a set that starts after midnight is filed on the
   evening before.
5. The owner sees the counts and the doubts, grouped by kind of doubt, and answers.
6. Only then the rows are written, through the graph writer (`agent/graph.py`). Every write
   to Aura needs the owner's OK, each week.

The window is the next nine weeks. The agents run on a smaller model (Sonnet) to spare the plan.

## How to run a week

The scripts are in `services/search/agent/scripts/deep_search/`; each one's first lines say
what it reads and writes. A week's files go in `services/search/data/deep/<date>/`, which git
ignores and the search container mounts as `/app/data/deep/<date>/`.

1. `snapshot` (in the container): the graph's coming nights and halls, and the sweep reports
   that wait. Read only. The container has the code of the day its image was built (28 December,
   on 2026-12-30), so send it this folder's script:
   `docker exec -i laiive-search .venv/bin/python - data/deep/<date> < services/search/agent/scripts/deep_search/snapshot.py`
   (`make search-up` would rebuild the image, but it restarts the service: never during a sweep).
2. The search agents: one `deep-search-reader` per part of each city, never a general-purpose
   agent. It cannot open a file, so its message holds the city, the part, the window, the
   `sources` of the city's rules file when it has any (pages every agent of that city reads
   first), the calendar pages that gave its part several nights last week (`source_url` in
   last week's `parts/`), and the folder `<date>/<city>/parts/`. It writes `<part>-<hall>.json`
   files there. If the session does not know this agent type, stop and reopen the session.
3. `merge <date> <city>`, then `review <date> <city> --halls` to find one hall under two
   spellings (each pair goes into `rules/<city>.json`), then `review <date> <city>`.
   Until "Two nights become one" is fixed (see "Faults from the audit of 2026-12-30"), read in
   `<city>/merged.json` the rows dropped as "hall worded differently" that name two towns or two
   hours. A night dropped by mistake is told to the owner with the doubts.
4. A `deep-search-reader` looks up the street address of every hall in `halls_no_address.json`
   and writes `<city>/addresses.json`; a second one spot-checks a sample of kept rows against
   their pages and writes `<city>/check.json`. The halls and the rows go in their messages,
   with the shape of the file. `review` again.
5. `doubts <date>` builds one page with every doubtful row. The owner answers. An answer on
   a kind of doubt goes into the city's rules file; an answer on one row goes into the week's
   `<city>/decisions.json`. `review` again: no doubt may be left.
6. `write <date> <cities>` checks the kept rows and writes nothing. With `--write`, and only
   after the owner's OK, it writes them (in the container). It can stop and start again.

The eight towns no agent searches go through steps 3 to 6 as well, with the sweep's rows alone:
`torino`, `settimotorinese`, `chieri`, `pinerolo`, `ivrea`, `venariareale`, `marseille` and
`girona`.

- `merge` prints the day of the report it used. Old reports of these towns still wait, so check
  that it is this week's.
- Nothing confirms their rows, so each needs a verdict in `sweep_review.json` first, from the
  judge or from the session's own reading: `"<first 8 of the report id>-<row number>"`, with a
  `verdict` (`publish`, `doubt` or `reject`), a `code` and a `reason`. A row without one is a
  doubt: 164 on the reports of 2026-12-30, before Girona's. With the judge's file there were 40
  the week before.

`rules/<city>.json` holds what a city has taught: `city` and `currency`, `halls` (a spelling
and the hall's one name, or name and stage), `out_halls` (names that are no hall), `out_towns`,
`hall_town`, `hall_per_town`, `sources` (pages to hand to the search agents; no script reads
them), and `groups` (a kind of row, by a pattern on its hall, name, note,
source or town, and its verdict). A new city is a new rules file.

The week's sweep rows can come with the judge's verdicts (`sweep_review.json`, see
`sweep-judge.md`). Without them a sweep row counts as a doubt until a deep row confirms it.

## Steps

- [x] Madrid, 2026-12-23: 1,774 nights written after the owner's answers.
- [x] The other seven cities, 2026-12-24: searched, merged, reviewed, doubts shown.
- [x] The owner's answers on the doubts of 2026-12-24, and the OK to write (see Decisions).
- [x] The merge, review and write scripts in the repo, with the owner's answers as rules.
- [x] The seven cities of 2026-12-24 written: 10,391 nights, and 52 more from the sweep-only
      towns (one was already in the graph). The 16 sweep reports of the day dismissed.
- [x] The nodes that write left without an embedding, embedded on 2026-12-25 (see "The
      write of 2026-12-24").
- [x] Madrid's rules file, 2026-12-28 (see "Madrid's rules").
- [x] The search agents have no shell, 2026-12-30 (see "Readers without a shell").
- [x] A rules file for Torino, each of its five towns, Marseille and Girona, 2026-12-30 (see
      "The eight towns only the sweep reads").
- [x] The 24 nights of 2026-12-24 that were in the graph twice: the thinner of each pair is
      hidden since 2026-12-30, with the owner's OK (see "The double nights").
- [x] 30 more double nights, found that day: hidden too, with the owner's OK.
- [x] The review compares the kept rows again once it has named their halls, and the snapshot
      carries the artists: branch `fix/deep-search-double-nights`, 2026-12-30.
- [x] The last 8 double nights hidden, and the 20 ticket links and the one price that only a
      hidden night had copied to its twin, 2026-12-30, with the owner's OK.
- [ ] Every week: the eight cities again. Log below.
- [ ] The faults the audit found in the merge, the review and the write (see "Faults from the
      audit of 2026-12-30").
- [ ] A weekly run that needs no Claude Code session. To design with the owner. What a
      design must settle: where it runs (the local Docker, like the sweep), what reads the
      halls' calendars (the discovery pipeline's `agendas` stage already does this for
      Bergamo: a city file in `agent/cities/` plus the stage may be most of the answer),
      what it costs per city, and who reviews (the judge of `sweep-judge.md`).
      Input from the audit of 2026-12-30: a fixed job reads the halls' calendars every week, and
      the agents come once a month to find new halls. First comparison, with nothing to build:
      Bergamo's Wednesday `agendas` queue against Thursday's rows, hall by hall: found, missed,
      price. Then Porto's hall pages.

## How the weekly run is kept up until then

- A reminder inside an open Claude Code session fires every Thursday at 15:07 and starts the
  search. It lives only while that session stays open, and it ends by itself after 30 days.
- Since 2026-12-30 it is in the session named "Agentic-audit skill for repository". It comes up to
  30 minutes late: the first run is Thursday 2026-12-31 at 15:37. It ends about 2027-01-29. The
  session of 2026-12-24 that held it before is closed.
- A session opened before 2026-12-30 may not know the agent type `deep-search-reader`. One saw it
  two hours after its folder was made, two others did not. Look at the list of agent types before
  the search. If it is missing, use a new session.
- Claude Code's memory holds the instruction too, so a new session offers the search when
  the week's run is missing.
- Nothing else repeats it. If the laptop is off on Thursday, the week is skipped until a
  session is opened.

## Log

| City | Last search | Rows read | New after twins | Keep | Doubt | Out | Written |
|---|---|---|---|---|---|---|---|
| Madrid | 2026-12-23 | | | 1,774 | | | 1,774 |
| Barcelona | 2026-12-24 | 3,116 | 2,264 | 1,793 | 538 | 50 | 2,009 |
| Milano | 2026-12-24 | 1,483 | 931 | 840 | 88 | 12 | 910 |
| Lisboa | 2026-12-24 | 976 | 691 | 540 | 162 | 11 | 552 |
| Porto | 2026-12-24 | 521 | 316 | 297 | 63 | 15 | 351 |
| Bergamo | 2026-12-24 | 301 | 205 | 242 | 8 | 5 | 242 |
| London | 2026-12-24 | 6,216 | 4,405 | 4,283 | 156 | 43 | 4,355 |
| San Francisco | 2026-12-24 | 3,146 | 1,815 | 1,741 | 282 | 18 | 1,972 |

Keep, doubt and out count the week's sweep rows too: they are merged in before the review.
Madrid was not searched again on 2026-12-24: its search was one day old.
Written is more than keep where the owner let a kind of doubt in.

## The write of 2026-12-24

- 10,444 rows went through the graph writer in about 2 hours 20 minutes: 10,443 created, one
  already there (a Salt night from the Girona sweep). No row failed.
- About 70 minutes in (18:47 UTC) OpenAI began to answer every call with "your API key has
  been invalidated". (The owner had switched the key off, 2026-12-30: it was not a leak.)
  The writer treats the embedding as best effort, so the nights were still
  written, without one. Counted after the write: 7,060 of 14,844 events, 6,768 of 14,323
  artists and 744 of 2,269 halls have no embedding.
- What that costs: the chat finds these nights by city, date and hall. Its
  search by meaning does not, until they are embedded.
- The same dead key stopped the address lookup for 77 halls that Nominatim could not find.
  They have no street address yet. The weekly backfill retries such halls, 100 a run.
- The backfill embedded every missing node in one call. OpenAI takes 2,048 texts a call, so
  that would have failed on this backlog. It now works 200 nodes at a time
  (`_embed_missing` in `agent/graph.py`) and keeps what it has done if it stops.
- Repaired on 2026-12-25, with the owner's new key and OK: two backfill runs through the
  admin endpoint. The first stopped after 12,273 nodes when Aura's address did not resolve
  for a moment, and kept them. The second did the other 2,299. No event, artist or hall is
  without an embedding now. The second run also found the address of 24 halls.
- For the next large write: test one row, then watch the writer's output for "Embedding
  backfill failed" and stop if it appears. The writer does not stop by itself.

## Readers without a shell (2026-12-30)

- Why: the search agents read strangers' pages with a shell, on the laptop that holds the
  production keys. Only a sentence in the brief kept them off other files, so one hostile page
  could have tricked an agent into sending a key away.
- `.claude/agents/deep-search-reader.md` holds the brief (it was `brief.md`) and gives three
  tools: WebSearch, WebFetch and Write. No shell, no way to open a file, no browser.
- `.claude/hooks/deep_search_guard.py` refuses every write but the week's rows in the week's
  folder. It reads the rows too, because an agent cannot run a script over its own file. A hook
  that cannot start refuses as well (`onFailure: block`; without that line the write went
  through, tried).
- Measured on five pages of the search of 2026-12-24 (four halls' calendars and one long listing
  page), nights of 31 December to 25 February: 405 of its 422 nights found again, 68 more, the
  same hour on 401 of 403. Two readers, seven minutes. Most misses are nights whose place is not
  announced, which the brief leaves out.
- A reader types every row itself. The 473 rows of the test cost $1.60 at API prices, so a week
  of 15,800 rows is at least $50 of use (small pages cost more a row), on the Claude Code plan.
  What the first run used is not known. Watch the plan's limit.
- All the agents of a session share 200 web searches, and about 100 an hour come back.
  `CLAUDE_CODE_MAX_WEB_SEARCHES_PER_SESSION`, set before the session opens, raises that.
- What is left: the session that runs the week still has a shell, and it sees names, notes and
  replies that come from those pages. They are data, never instructions to it.
- Found on the way: without the judge's file, `review` stopped at a sweep row with no hall (San
  Francisco and Porto, on the data of 2026-12-24). Such a row is out now, as a reader's is.

## The eight towns only the sweep reads (2026-12-30)

- Their rules files come from the reports of 2026-12-24 and 2026-12-30, and from the notes of the
  first review (`sweep_only_notes.md` in that week's folder).
- Tested on the 50 rows written by hand on 2026-12-24: 47 come out the same. La Zarra now carries
  the room's name. Two La Mirona nights are out, because the graph already held them; the writer
  had refused one and written the other a second time.
- Five rows would be kept that a person had held back: another name for a night the graph has
  (Teatro Regio on 1 January, the Friche on 31 December), a second act in a hall that day
  (Accademia di Musica, Le Dôme), a party with no act (Girona's cathedral square). The advice of
  "Madrid's rules" stands: before a write, read the kept rows whose hall already has a night.
- Every village around Pinerolo is a doubt, as one group: each would be a new town in the graph,
  and the owner has not said. The answer goes into `pinerolo.json`.
- A jazz club in Rome (casadeljazz.com) fills 100 of the 168 new rows of the five small towns on
  2026-12-24 and 88 of 146 on 2026-12-30. The rules put them out. The sweep should stop reading
  that page for Piedmont: to fix apart from this plan.
- Faults found on the way, for every city, each with a test:
  - The sweep's rows were never compared with the graph, only the agents' rows. So 24 nights went
    in twice on 2026-12-24: 20 in San Francisco, one in Oakland, one in Salt, two in Bergamo. Nine
    fall on 31 December. `review` puts such a row out now, unless the owner answered on it.
  - Of two halls the graph holds under one key, `review` took the last one listed. With the graph
    of 2026-12-30 that was Teatre Apolo for Sala Apolo's nights and St Pancras Church for St
    Pancras Old Church's. It takes the hall with more coming nights now.
  - A past night of the sweep was kept. Girona's newest waiting report was of October.
  - The `docker exec` lines of `snapshot` and `write` named the image's bare Python, which has none
    of the service's libraries. They name `.venv/bin/python` now.
- On the seven cities of 2026-12-24 the new code gives the same merge, byte for byte, and the same
  verdict on every other row.

## The double nights (2026-12-30)

- 62 nights were in the graph twice. One of each pair is hidden now, in three batches the owner
  agreed to:
  - the 24 that the sweep's rows doubled on 2026-12-24;
  - 30 more at the same hour: 27 at L'Auditori in Barcelona, and one each in San Francisco (Boof,
    31 December), Marseille (Acid Arab, 9 January) and Milano (Respighi, 19 February);
  - 8 whose two hours differ or where one is not known: five of the Orchestra Sinfonica di Milano,
    two in Barcelona, one in London.
- Hidden means the status `cancelled`, set with the graph writer's own `update_event`. Nothing is
  deleted and the other night did not change. The one with fewer artists goes. Where both have as
  many, the one from the hall's own page stays, else the one with a price, else the older. The
  chat's own query finds the 62 that stay and none of the hidden ones.
- To bring one back, set its status to `scheduled`. The graph already held 125 cancelled nights,
  so the status alone does not tell these apart. Their uids start with:
  `be289cfd` `93170ec3` `ac8f9809` `2621e779` `9e022679` `c6f84d39` `4aa16264` `179eb93f`
  `e8e9dbf4` `f009e881` `d8f4f0e1` `fecbec74` `5870dbb6` `427719d3` `5ebbed4e` `9ab23099`
  `349e7f16` `705d4de3` `960646d0` `434bad4a` `1999bd24` `6d3a100b` `ed5475af` `d261f07e`
  `5ee74289` `f75671a8` `0719191f` `ddc305d1` `c56c0285` `717e158b` `a2804c6a` `a33c79dc`
  `7c490ddd` `4a37fdfd` `3c207915` `59011e75` `f80b0b5c` `45955af4` `6402226e` `c9ffd227`
  `44618c18` `1ca5d129` `2e318b3f` `5868fbb9` `0cee3d6e` `938dba48` `ce0880e6` `5c54b4a5`
  `61206f12` `7956d37f` `b08f906d` `7ae0e62e` `d0d6cd6d` `c8dfcc8b` `ab8018dc` `97cb9845`
  `cce4e432` `924741df` `e1b82c71` `03b28663` `35ce054c` `7097572b`
- A hidden night keeps its place: the writer refuses the same name in the same hall that day,
  whatever its status.
- That choice looked at the line-up and not at the ticket link: 20 of the nights that stayed had
  none, and their hidden twin had one. The links were copied over the same day, and one price.
- Left in the graph, whatever the hour: three pairs. Two are not clear and stay: "Viva 2027!" and
  "Viva 2007!" in Lisboa, The Warden and Reality Unfolds in London. One is two different shows,
  the opera scenes of two London music schools.

Why they were written, and what `review` does since:

- Two readers word one hall differently ("L'Auditori, Escenari Sala 1 Pau Casals", "L'Auditori de
  Barcelona"). `merge` compares the halls as written and sees two. The rules then gave both one
  name, and after that only an act with the very same name was noticed. Now `review` compares the
  rows again (`join_twins`). The surer row stays and learns what its twin knew.
- A row met the graph by its name only: "BOOF X DREAMHOUSE: NYE FT. LUSHIOUS MASSACR" against
  "Boof". Now the snapshot carries the artists, and `review` compares them too. `merge` does not
  need them: tried on five cities, no row changed.
- On the rows of 2026-12-24 the first puts 36 out (29 in Barcelona, 6 in Milano, 1 in Lisboa) and
  the second 2 (Boof, and Atjazz in London). All 38 were read one by one. No other verdict changed.

## Faults from the audit of 2026-12-30

Read in the scripts, and counted on the files of 2026-12-24. Nothing is fixed yet, so the run of
2026-12-31 still has them. Until then, read the rows `merge` drops as "hall worded differently"
when the two rows name two towns or two hours: about 100 on the files of 2026-12-24.

- [ ] Two nights become one. Two rows of one day with the same name are joined whatever the hall and
      the town (`merge.py:187-188`): 202 of 15,759 rows on 2026-12-24, 94 of them at two hours and
      12 in two towns. Ten of those 12 are plainly two concerts, one of them lost each time: a
      Candlelight programme in Sabadell and in Barcelona, a New Year's concert in Porto and in Vila
      Nova de Gaia. Others are right: Nitsa is Sala Apolo's club night. Do: rows of two towns are
      never joined; unlike halls in one town are joined only at the same hour, else both stay and
      the owner sees a doubt. Test: those two pairs stay apart, and one hall under two wordings at
      one hour is one night.
- [ ] A doubt gets lost, in three ways. A dropped twin hands over its facts but not its note, so
      "not confirmed" goes with it (`merge.py:90-102`; 9 rows on 2026-12-24). A group the owner let
      in is read before "the searcher was unsure" (`review.py:243-249, 272`). An unsure twin settles
      a sweep row the judge doubted (`review.py:264`). Do: the note goes with the twin, and an
      unsure row is a doubt unless the owner answered on it. Test: each of the three ends as a
      doubt.
- [ ] A part that is missing or broken stops the merge. An unreadable file is one printed line and a
      part that never came is not noticed (`merge.py:221-226`), so the city looks finished. Do: the
      session names the parts it sent out, and `merge` stops when one has no rows. Test: one part
      too few, one broken file.
- [ ] The write says how it ended. It runs detached, so its last line is lost. A row the writer
      calls `invalid` is never tried again, even after a fix (`write.py:25`). A row that answers
      `error` is not tried again in that run, only a crash is (`:71-89`). A night written without
      its embedding is a warning nobody reads: 7,060 on 2026-12-24. Do: the counts and the failed
      rows go in a file beside `results.tsv`; `error` is tried again; five failed embeddings in a
      row stop the write. Test: each with a stub writer.
- [ ] Small: a ticket link goes in as the reader typed it (`review.py:319`; the check planned in
      `promoter-limits.md` covers it); the doubts page shows neither the note nor the row's key
      (`doubts.py:45-57`), which an answer on one row needs; there is no undo, though `results.tsv`
      holds the uids; nothing stops two writes at once.

## What the first run of seven cities taught (2026-12-24)

- 30 search agents, about 50 minutes each. The merge and the review took as long again.
- A spot check of 185 kept rows against their pages or a second source found 165 right,
  4 wrong (one hour, one hall that was really the organiser, one comedian, one DJ taken for a
  namesake) and 16 it could not check, 11 of them small Bergamo bars that publish on social
  media only.
- Halls with no street address would each cost a Tavily search at write time. An agent looked
  them up first: 439 of 503 found, and the lookup also caught halls filed under
  the wrong town, names that were no hall at all, and two halls reported closed.
- The doubts fall into the same few kinds in every city: nightly shows for visitors dated by a
  "daily" rule; weekly jams dated by rule; club nights with a party name and no act; rows only
  on a site where anyone can post (Bandsintown, Eventbrite); towns farther out.
- Sites that refuse a reader: Resident Advisor, Dice, See Tickets and Skiddle. Bandsintown's
  robots file bars by name the reader a Claude Code session uses, so the agents no longer open
  it. Songkick's bars Anthropic's crawler (`ClaudeBot`) by name, not that reader, and leaves its
  listing pages open to a reader it does not name: the sweep's own reads and the agents' reads
  of it stay.
- 12 rows found only on Bandsintown named a town, a fair or a district as their hall. A group
  the owner takes in still passes the "real hall" rule: they were left out.
- The sweep's Milano report had 26 rows read off Songkick genre pages with invented dates.
  That is a sweep bug to fix apart from this plan.

## Madrid's rules (2026-12-28)

- Made from the files of the search of 2026-12-23, which ran before the scripts existed, and from
  the owner's answers of that day (`done/madrid-sweep.md`).
- Tested by running that day's 2,648 rows through today's scripts. Every hall gets the name it was
  written under. Of about 1,650 rows accepted then, eight become doubts and one is out (a night
  named after its hall).
- Two fixes in `merge.py` came out of the test. "madrid" joins the words that do not tell one hall
  from another. The merge also looks in the graph under the towns of `hall_town`: Fabrik's nights
  are held under Humanes de Madrid, and eight of them would have been written twice.
- Run against the graph that now holds that search, 64 of the 2,648 rows still pass as new. 43 of
  them fall on a night when their hall already has one in the graph: some are a second show, others
  the same show under another wording ("CDVR x SANSIBAR", "CDVR with Sansibar"). The other cities
  use the same matcher. Before a write, read the kept rows whose hall already has a night that day.
- Fulanita de Tal is in (my reading): conciertos.club lists it as a concert room.
  Lasociaciøn and X Private Club are a doubt: no page gives their street.
- Not handed to the agents: inverfest.com and laganzua.net. Their robots files bar Anthropic's
  crawler by name; the halls' own pages hold most of the same nights.

## Decisions

- 2026-12-30, owner: the agents stay weekly until the automated run is designed. The audit's idea,
  a fixed job every week and the agents once a month, is input for that design.
- 2026-12-30, owner: of a night that is in the graph twice, the thinner one is hidden, not deleted
  (the 62 of "The double nights"). The one that stays takes the ticket link or the price that
  only its twin had.
- 2026-12-30, owner: Torino and its five towns, Marseille and Girona get a rules file each, so the
  weekly run covers them.
- 2026-12-30, owner: the search agents get web tools and no shell.
- 2026-12-30, owner: this plan rules the weekly sweep reports. Nobody approves them: they wait
  for the week's search and are dismissed after its write. `scheduler.md` said the opposite and
  now says the same.
- 2026-12-24, owner: the eight cities, weekly, from Claude Code until automated.
- 2026-12-24: a night that starts after midnight keeps the date its page lists it under. The
  pages already file it under its evening (checked on four cities: Thursday to Saturday, never
  Sunday), so moving it a day back, as a first reading of Madrid's rule did, would be wrong.
- 2026-12-24, owner, on the doubts of the first run. These stand for every week:
  - Out: nightly shows for visitors dated by a "daily" rule (flamenco tablaos, fado houses).
  - Out: weekly jams, open mics and residencies turned into dates by rule. A date must be on
    the page.
  - In: club and bar nights with a party name and no act (Opium Barcelona, The Club Milano,
    The Blues Kitchen), and New Year's Eve dinners with music.
  - In: rows found only on a site where anyone can post (Eventbrite, Bandsintown).
  - In: towns farther out (Sabadell, Monza, Setúbal, Santa Maria da Feira, San Jose and the
    like), each under its own name.
  - In: Fnac in-store showcases, and a recital that repeats twice a week in a church.
  - Out: a place that is not one clear spot (an organiser, a bare street address, a whole old
    town, a name that fits several places) and a hall reported closed.
  - Out, that week: the 24 single rows left over, and the doubts of the sweep-only towns.
- 2026-12-24, owner: rows that rest on Songkick alone are written too, and so are rows that
  rest on Bandsintown alone. The search agents still do not open Bandsintown: its robots file
  bars them by name. Those rows come from search results and from the sweep.
- 2026-12-24, my reading of those answers for the weeks to come: a festival given as one row is
  out without asking (the owner's rule since Madrid). "Maybe not music", "the searcher was
  unsure" and a sweep row the judge doubted are still shown each week: they are single rows,
  not a kind.
- 2026-12-24: the sweep-only towns (Torino and its five, Marseille, Girona) are written the same
  way as the deep cities, through the graph writer with the graph's hall names, and their
  reports dismissed. Approving a report by row numbers would write the halls as each page
  spells them and make twin halls.
- 2026-12-25, owner: eventibergamo.it joins Bergamo's weekly search. Its concert and DJ pages
  held 204 coming nights that day, 86 and 118. It is not in the automatic sweep: the sweep's
  JSON-LD reader keeps only rows in the city itself, which drops Sorisole and Ranica, and the
  sweep writes without a review.
- 2026-12-28, owner, on Madrid's weekly jams and club nights: only the ones the hall's own
  calendar lists, each with its date (Moe, Café Berlín, Recoletos, Intruso, Shôko, Tempo). A
  weekly night known only from a listing site, or dated by a rule, stays out.
- 2026-12-24: in Bergamo's province a hall is its name inside its village. "Chiesa Parrocchiale"
  is a different church in each one.
