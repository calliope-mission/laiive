---
status: blocked
step: supply
next: serve.py runs since 2026-12-24 (the discovery review is a hand run now, `make discover`: `scheduler.md`); GATE 5, the owner reviews the queue (247 pending) and the new bar sources; then `make pipeline-eval` and Phase 5
---
# City discovery pipeline (Bergamo first)

Owner, 2026-11-10: a city-extensible pipeline that finds the sources of live music in a
province, learns where each one publishes, collects twice a week, extracts (caption first,
flyer vision second), dedups, and parks everything in a review queue in dry run. Goal: a
Bergamo agenda that misses as little as possible, with the yield and the cost of every kind
of search measured. Bergamo (province) is the first city profile.

## What exists and what this adds
- Today: `sweep.sweep_city` (one city, 5 Tavily queries + vouched `SEED_SOURCES`
  pages) -> gpt-4o-mini extraction -> dedup -> `search_reports` -> auto-write. Sources
  are a Python dict, queries are code, nothing reads Instagram, no per-field review, no
  seen-post memory, no gold set, the search service is not traced.
- This adds: a source registry as data, a query taxonomy as data, two new providers
  (SerpApi, Apify), a run registry, incremental collection, a shared flyer agent, a
  field-level review queue behind admin auth, a gold set and an evaluation command.
- It reuses: `laiive_shared.EventDraft` as the only output shape, `neo4j_writer` as the
  only write path, the three dedup rings (page identity, intra-run key, graph probe +
  vector), the writer's own probe, the gateway admin proxy and the admin console.

## Hard constraints (owner's brief, 2026-11-10)
- $30-50/month all-in. Every provider added comes with a monthly estimate.
- Keys only in the root `.env` (`SERPAPI_API_KEY`, `APIFY_TOKEN`, `TAVILY_API_KEY`); empty
  placeholders in `.env.example`; never printed, logged or committed.
- Search runs in local Docker only. All graph writes through `neo4j_writer.py`; Aura
  writes with explicit OK; Supabase migrations handed to the owner.
- Code owns dates, radius, dedup. Models only extract and name. Names go through the
  resolver approach (`retriever/agent/stages/resolver.py` + `clarifier.py`), no new matcher.
- Dry run first. `SEARCH_SWEEP_AUTO_WRITE` default unchanged. A per-source "trusted" flag
  may be proposed, not implemented without OK. (Owner, 2026-12-30: that default becomes off,
  `search-failures.md`.)
- No GitHub Actions. Cadence is a make target or a local OS scheduler.
- Instagram only through Apify actors on public data, no login, no instagram.com fetch.
- Tracking files: this plan only. Registries and queues are product data.

## Phases
### Phase 0: read and plan
- [x] Read search, shared, pusher, retriever resolver/clarifier, admin console, roadmap,
      plans, dev-box (2026-11-10).
- [x] Branch `feat/city-discovery-pipeline` from `develop`.
- [x] This plan. Roadmap step: `supply`.
- [x] GATE 0 passed (owner, 2026-11-10): answers in Decisions.

### Phase 1: spike (caps: 15 SerpApi searches, $2 Apify, 20 Tavily calls, 10 vision flyers)
- [x] Apify: `apify/instagram-post-scraper` and `apify/instagram-scraper` on bolgia.official,
      kendasoundsystem, circoloalbafo, 10 posts each; `onlyPostsNewerThan` on one handle.
      Findings in Decisions (2026-11-10).
- [x] SerpApi: `google_maps` x3, `google_events` x2, `google` x1 (6 of 15). Findings below.
- [x] Tavily: extract on bobadilla.it (home, /discoteca), the fourvenues Zero Club page, RA
      and Rockol; 2 searches (6 credits of 20). Neither seed site can be read; findings below.
- [x] 10 real flyers from the Apify output through Claude Sonnet 5.5 with a printed-only,
      per-field-confidence prompt (owner's model); 3 of them also through the pusher's GPT
      image agent as the baseline. Agreement with the caption per field, cost per flyer,
      failure modes. The 10 images are the first rows of the flyer dataset (metadata
      beside each).
- [x] Fixtures (keys stripped, commenters and tagged users dropped) under
      `services/search/tests/fixtures/spike/`; `scripts/spike.py` was the runner, its ledger
      in `data/spike/ledger.json` (gitignored) enforced the caps. On 2026-12-11 the runner
      and the fixtures that no test reads were deleted, and the six that tests read moved
      up to `services/search/tests/fixtures/` (`repo-structure.md`, Stage 5).
- [x] Findings in Decisions below. Counters printed for every provider (`spike.py ledger`).
- [x] GATE 1: table provider x kind of search x cost x quality x verdict. Passed 2026-11-10;
      the owner's answers are in Decisions.

### Phase 2: design
- [x] Data model: source registry, run registry, seen posts, review queue, gold set; owner
      of each; where it lives (Supabase migration SQL for the owner, or local files).
- [x] Cadence mechanism, budget guards per provider (run, month, hard stop).
- [x] Query taxonomy structure and city profile shape.
- [x] Review UI plan (reuse the admin console), evaluation metrics, recall target.
- [x] Flyer image dataset: where the images live, the manifest fields (source, post,
      caption, extraction, review verdict as the label), how it grows into a training set.
- [x] Monthly cost estimate against $30-50. All in "Design" below (2026-11-10).
- [x] GATE 2: list of decisions for the owner (asked and answered 2026-11-10, in Decisions).

### Phase 3: implement (one small commit per step, service tests after each)
- [x] 1. City profile + query taxonomy + source registry loader + seeds as data + tests.
      Migration 37 (owner runs `npx supabase db push`), `agent/cities/bergamo.json`,
      `agent/pipeline/{store,profile,registry}.py`, provider keys and pipeline settings in
      `config.py` (2026-11-10).
- [x] 2. Provider wrappers (SerpApi, Apify, Tavily), keys from env, credits + budget guards
      + tests. `agent/pipeline/providers.py`; Tavily stays `agent/tavily.py` (2026-11-10).
- [x] 3. Run registry + tests. `agent/pipeline/runs.py`: `Run` is the registry row and the
      guard in one; one commit with step 2 (2026-11-10).
- [x] 4. Stage 1 discovery runner (1a intense, 1b review) + source dedup + fixture tests.
      `agent/pipeline/discover.py`, the `/discovery` router (`agent/pipeline/routes.py`: a stage
      is a 202 job row the caller polls), a Maps "website" that is an Instagram page becomes
      that channel (Zero Club) (2026-11-10).
- [x] 5. Stage 2 source profiling -> chosen channels + tests. `agent/pipeline/profiling.py`:
      one Tavily search per source (SerpApi web only when it names no handle), one Apify run
      of 6 posts for every handle found, one Tavily extract for every own site; code chooses
      (Instagram at >= 0.5 posts/month within 180 days, a site when `_dated`); `active`,
      `silent` or `candidate` with the reasons on the note (2026-11-10).
- [x] 6. Stage 3 collectors: Tavily web, Apify Instagram (incremental, seen posts) + tests.
      `agent/pipeline/collect.py` (one actor run for every active handle, `onlyPostsNewerThan`
      a day before the oldest last-seen post, 14 days on a first look, 60 at most),
      `dataset.py` (every image once by content hash: local folder, `flyers` bucket,
      `flyer_images` row). The web agendas were left to the weekly Tavily sweep (2026-11-10),
      which never read them; Stage 3b below (`agendas.py`) does, since the same day.
- [x] 7. Stage 4: caption-first extraction, shared flyer agent (Claude Sonnet 5.5), dates
      in code, parser to `EventDraft`, existing dedup, dry-run output to the review queue;
      every image read is saved to the flyer dataset with its metadata + tests.
      7a (2026-11-10): the shared agent `laiive_shared/flyer.py` (the spike's prompt and
      schema, `resolve_date` in code), `anthropic` in shared's dependencies, the four locks.
      7b (2026-11-10): `agent/pipeline/extract.py`: caption (gpt-4o-mini, `caption-v1`)
      first, poster for what it lacks (`SEARCH_FLYER_READ` always|needed), merge in code
      (caption wins price/time/ticket, poster wins lineup/venue/address, day+month must
      agree, year from the post date, town through the comuni list, weekday via
      `check_draft`, past dropped), dedup rings 2 and 3, `review_items` rows `pending` or
      `duplicate`, the confidence number, the trusted gate (`SEARCH_TRUSTED_CONFIDENCE`);
      `/discovery/collect` runs Stage 3 then 4 in one job. Pusher wiring to the shared
      agent: a later micro step, with its conftest patch.
- [x] 8. Review queue backend + UI (field-level validate / change / comment, reject
      reasons, missed event) behind admin auth + gateway and frontend tests, typecheck.
      `agent/pipeline/review.py` + `/discovery/review/*` routes (approve writes one event
      through `graph.write_event`, the click is the OK; reject with a reason; missed rows;
      source status and trusted edits), types in `services/shared/ts/protocol.ts`,
      `frontend/src/admin/api/review.ts`, `admin/reviews/AdminReview.tsx` at `/admin/review` (Queue, Runs,
      Sources tabs), strings in `admin/strings.ts`. The gateway needs no change: the
      admin-only `/api/admin/search/*` proxy already covers `/discovery/*` (2026-11-10).
- [x] 9. Gold set + evaluation command + weekly improvement summary + tests. The gold set is
      `review_items` itself (decisions, reject reasons, missed rows). `agent/pipeline/evaluate.py`
      + `GET /discovery/eval?city=&days=&week=`: precision, recall against the target,
      duplicate rate, field accuracy (kept vs changed), per source, cost per accepted event,
      plain-rule suggestions; one `discovery_runs` row (stage eval) per evaluation (2026-11-10).
- [x] 10. Make targets (discovery-1a, discovery-1b, collect, eval); docs only if a command
      or env var changes. `make check`. `make discover [MODE=intense]`, `make profile-sources`,
      `make collect`, `make pipeline-eval [DAYS=]` over `flows/city_discovery.py` (thin HTTP clients
      of the local gateway, also the Prefect flows); `serve.py` schedules `bergamo-collect`
      (Tue, Fri 09:00), `bergamo-discovery-review` (1st every second month) and
      `bergamo-evaluate-weekly` (Mon 08:00); the compose volume `./services/search/data`,
      `**/data` in the dockerignore; the Task Scheduler command in `services/search/README.md`
      (2026-11-10). `make check` runs at GATE 3.
- [x] GATE 3: show what changed before any real run. `make check` green on 2026-11-10 (hooks
      over the tree, gateway and frontend typecheck, lint and build, every unit suite, the
      graph tier); the report went to the owner the same day; the owner ran the migration
      and asked for the stack to be started (2026-11-10).

### Phase 4: first real run, dry run only
- [x] Migration 37 applied by the owner; `make search-up` rebuilt the search image with
      `anthropic` and the data volume (2026-11-10).
- [x] 1a ran 2026-11-10: 55 searches (SerpApi 66 of 200 this month), 781 places, 94 outside
      the fence, 338 new candidates next to 35 seeds. Real finds: Druso (keyed `drusobg.com`,
      its Maps site; the sweep's row is `drusobg.it`), NXT Bergamo, Keller Factory 2.0, Paprika
      Jazz Club, Edoné, Spazio Polaresco, ChorusLife Arena, Tiky Klub, Under Music Club, Monangi
      Brew Pub, Disco Kiss, Dal Randa, Feeling Club, Red Club, Luxor Club, Terminal Club,
      Macao, Officina dell'Ozio, Rock sul Serio, Malpaga Sounds. Noise: "centro sociale" is
      social services in Maps Italian (cooperatives, town halls, clinics), "pub musica live"
      is every bar. Fix the same day: `drop_categories` and `quiet_categories` in the city
      profile (code drops or de-prioritises by the Maps category), "centro sociale" capital
      only, `POST /discovery/prune` for the rows already written, Stage 2 priority by tier.
      PDF Motociclette came in from Maps as a second row next to the seed; the seed is now
      named "Punto di Fuga (PDF) Motociclette" so the two match from here on; the extra row
      is the owner's to drop in Sources.
- [x] Prune 2026-11-10: 112 noise rows `dropped`; 245 candidates left (136 music tier, 90
      bars) next to 16 active seeds.
- [x] Stage 2, first run of 40 (2026-11-10): 35 active, 1 silent (Giardino La Crotta, last
      post 498 days ago), 4 candidates with nothing found. Tavily 40 credits, SerpApi 5,
      Apify 209 posts $0.57. Every seed's handle checked and chosen; Bobadilla's and Dieci10's
      handles found by search; Daste, Ink Club and Dieci10 keep their dated agendas too. Found
      wrong: `@instagram` taken as a handle (Instagram's own account, now reserved), a
      pensioners' association and a town-hall office set active because they have an
      Instagram (now dropped by name: `drop_names` in the profile; the prune also covers
      probed rows the owner has not reviewed), a 6-posts-in-a-day rate read as 152 a month
      (capped at 60). The poller died on one SSL cut to Supabase while the job finished in the
      service: it retries transient errors now.
- [x] Prune by name 2026-11-10: 26 more rows `dropped` (the pensioners, the town hall office,
      the band, the music school, the sports fields); 7 cafés taken by a prefix match ("caf")
      were given candidate status back through the review API, and drop words match whole
      words since `4996f51`.
- [x] Stage 2, second run of 40 (2026-11-10): Tavily 44, SerpApi 5, Apify 209 posts $0.56.
      Druso (`@drusobg`, dated agenda), ChorusLife Arena and Bergamo, Decibel Club, CaPoGiRo,
      Scaccomatto, Cascina Due Torri, Divina, Doppio Senso, CULT!, Charleston, the brew pubs
      active; Disco Kiss, Bulldog, Beer Garage silent (years). Wrong: a sports centre, a
      medical centre, a riding school, a town band and a generic "Circolo Arci" (the national
      ARCI account) went active; `drop_names` grows (sportivo, medico, psico, ippico, banda,
      comune); Divina's "site" was bergamonews.it because its name carries "Bergamo": the
      site heuristic now ignores comuni names. Scaccomatto has two active rows (seed and
      Maps): to look at.
- [x] First collect (2026-11-10, `--cap 60`): 49 active sources, 309 posts since 2026-10-27
      (Apify $0.85), 60 processed, 124 images saved to the dataset, 59 captions ($0.01) and 59
      flyers ($0.76, $0.013 each) read; 26 items: 25 pending, 1 duplicate; 25 posts undated
      (recaps, photo dumps), 9 past. The 249 posts over the cap were paid for and not read:
      the cap now sizes the actor's `resultsLimit` per source and every fetched post is read
      (captions are near free, the flyer budget caps the model). One image lost to a DNS blip
      before the download retry.
- [x] First queue read (2026-11-10, 25 pending): the music nights read right (Bafo, Bolgia
      with 5 to 9 DJs from the poster, Sabbie Mobili, Zero Club, Circolino); three items
      carry the weekday doubt ("the flyer says Saturday but 12 November is a Thursday") at
      0.4; two miss a venue (0.0); non-music posts came through (an embroidery course, a
      surgery talk, two cinema programmes, a vintage market), which the reject reasons will
      count. Fixed the same day: a date line taken as the name ("Sabato 21 Novembre" next to
      "UBOA" for one night) and "@handle" as the venue of the source's own post. Still to
      do, from the review: a room ("SALA 1", "Lab Room") read as the venue when the source is
      the venue; resolving an Italian weekday-day-month claim in code instead of only doubting.
- [x] GATE 4 (2026-11-10): the owner reviewed the queue: 15 approved (all written to Aura
      through the writer, approve raises on a refusal), 11 rejected (the course, the talk, the
      cinema, a wrong date). Decisions: probe the remaining candidates now; flyer read stays
      `always`; the Apify cap stays 4.5 for now; sources are judged later, with a few weeks of
      collects and `make pipeline-eval` numbers, not one by one today.
- [x] Stage 2, batches 3 to 8 (2026-11-10): 176 candidates probed. Registry now 160 active
      (152 with an Instagram handle), 31 silent, 40 candidate (12 unchecked: the Apify month
      cap bound at $4.39 of 4.5 during the last two batches), 142 dropped. Month: SerpApi 90,
      Tavily 294, Apify $4.39. Wrong handle picks seen in the readout (Michele Bellagente ->
      @michelevilletti, LOFT -> @juiceclubit, JClub -> @popular, BAR SPRITZ -> @bambar_taormina,
      Caffè Loto -> @zen.lounge.bar, La Passerella -> the town hall): the sources tab is where
      they get muted; a stricter name-token rule for handle choice is on the list.
- [x] Apify month cap raised to $8 by the owner (2026-11-10, `SEARCH_BUDGETS` in `.env`,
      container recreated, read back from the container). Still open, for the plan review:
      the 152 chosen Instagram channels post about 2,270 times a month (26 sources at 30 or
      more a month make 1,260 of them; Daste alone 152); fetched whole that is ~$7 of Apify
      and, read `always`, ~$30 of Claude a month against a $5 cap, so the flyer run would stop
      after ~385 posters and the rest would be caption-only. `POST_CAP` 150 with 152 handles
      asks one post per source per run. The owner's choices: mute the plain bars, `needed`
      instead of `always`, a higher Claude cap, a per-source post cap in code, or a mix.
- [x] Gap found 2026-11-10 (owner: "every event is an Instagram flyer, right?"): 33 active
      sources have a website with a dated agenda, chosen `tavily_extract` by Stage 2, and
      nothing read them. The collector's docstring said the weekly Tavily sweep covers the
      web agendas; it does not: `learning.agenda_urls` only knows the hand list in
      SEED_SOURCES, never the registry. Owner OK the same day.
- [x] Stage 3b, web agendas (2026-11-10): `agent/pipeline/agendas.py` fetches every active
      source's `tavily_extract` page (Tavily extract, 1 credit per 5 pages, 60 pages a run),
      reads it with the sweep's page extractor (`page_reader.extract_events_from_page`,
      vouched, gpt-4o-mini) and queues each draft through `extract.enqueue`, the writer
      the flyer stage now shares: past dropped, dedup rings, confidence, trusted gate. The
      page's town is kept only when it names a comune the city knows, else the source's.
      Items carry `platform: web`, `origin: page`, a stated field at 0.9 like a caption's.
      New: `extract.pending_keys` seeds the intra-run dedup with the queue's pending nights,
      so a flyer and a web agenda for the same night make one item ("already queued").
      `POST /discovery/agendas`, `make agendas`, flow `agendas-city`, deployment
      `bergamo-agendas-weekly` (Wednesday 09:00 Rome). Tests: `test_pipeline_agendas.py`.
- [x] First Stage 3b run (2026-11-10): 33 pages fetched (Tavily 7 credits, gpt-4o-mini
      $0.10), 11 with events, 46 items: 37 pending, 9 duplicates (Dieci10's six nights and
      ChorusLife's Papa Roach, Mannoia, Fratello Sole already in the graph from the sweep:
      ring 2 works across the two paths), 9 past, 2 undated. Pending: Quei Bravi Ragazzi 8
      tribute nights, Ink Club 10, Daste 5, NXT 4, Kraken 4, Teatro Donizetti 3 (opera,
      "similar"), ChorusLife 2, Tiky Klub 1. Seen: Ink Club's page labels its own room
      "club" and that became the venue (the room-as-venue rule, same fix as "SALA 1");
      22 pages gave nothing, several because Stage 2 kept the home page, not the agenda
      page (drusobg.com, not /eventi/): Stage 2 should prefer the dated sub-page.
- [x] Plan review, the volume (owner, 2026-11-10): 1. the plain bars, cafés and shops muted
      for now: 24 sources `silent` through the review API with a dated note (a name that
      says bar, café, pasticceria, tabacchi, ristorante, pizzeria, lounge, wedding, scout,
      piscine; no dated agenda; no music word; Sprint, a hi-fi listening bar, kept), 164
      posts a month less, reversible on the Sources tab; 2. `SEARCH_FLYER_READ` defaults to
      `needed` (config.py); 3. the Claude month cap is $15 (BUDGETS); 4. `POSTS_PER_SOURCE`
      10 is the actor's ceiling per source and the Apify guard is charged the expected
      volume (each source's measured posting rate over the days asked, `expected_posts`)
      instead of the worst case, which at 152 x 10 posts would have stopped every run; the
      Apify run cap is $2 (a collect of about four days). Opera does not count as live
      music for now: Teatro Donizetti's three pending items rejected `not_music` through the
      review API. The muting takes 164 of ~2,270 posts a month: the volume is the venues,
      so `needed` and the caps are the levers that matter.
- [ ] Backlog from the first runs (plan review with the owner, 2026-11-10; order agreed:
      1, 3, 5, 2, 6, 4, 7):
      1. [x] Rooms (2026-11-10): "SALA 1", "Lab Room", "club" read as the venue. Owner: a
         room is neither the venue nor the source; it is shown as "Venue - Room" and a
         bare "club" is mostly part of the venue's name. `extract.split_room`, in code,
         for both paths: the venue text that starts with the source's own name and goes
         on is the source plus a room ("BOLGIA LAB ROOM" -> Bolgia, Lab Room); a text of
         room words only, under a source that is a place, is a room of that place ("SALA
         1" -> Sabbie Mobili, Sala 1); a piece of the source's name is the source ("club"
         under Ink Club). Anything else, a real other place, stays as read. The room goes
         to `EventDraft.stage`, which the writer already keeps as a Scenario INSIDE the
         venue; the review page shows "Venue - Room" and a `stage` row. A promoter's bare
         "SALA 1" names no place and is left alone. Tests: `test_pipeline_rooms.py`.
      2. [x] Weekday claims (2026-11-10): `extract.resolve_claim` reads the claim's
         weekday (the shared `claimed_weekday`, it/en/es/ca), day and month (Italian and
         English names and abbreviations; the month already read when the claim has
         none) and looks for the one date in the post's year, the next or the one
         before, not older than a week, where the three agree; `merge` takes that date
         over the model's (origin `code`) and the time already read. A claim no year
         can satisfy, a weekday alone, or a date without a weekday changes nothing and
         `check_draft`'s doubt stands as before. Tests: `test_pipeline_claims.py`.
         Websites re-check the same day (93 sites, 28 Tavily credits): 43 dated, 13 of
         them now on a sub-page (Druso /event-list, Bolgia /eventi/, ChorusLife
         /it/events/, Kraken /eventi-live-music, NXT, Revel, Spazio Fase, Be up, Edoné,
         Keller, Libera la Festa /line-up/). Two bad picks fixed in code: a calendar
         plugin's CSS (Ninfea) and one night's page (Botèp /event/brigade-loco-live);
         archives and assets are never candidates; Maite's /archivio-eventi-maite/ too.
      3. [x] Not music (2026-11-10): the course, the talk, the cinema programmes, the
         magician, the car meet, the Christmas lights, the gin fest and opera passed the
         prompts (11 of the owner's 14 rejects were `not_music`). Now the caption prompt
         carries the page prompt's definition of live music and asks each entry for a
         `kind` (live-music | not-music) with the words that say so; and code decides in
         `extract.music_verdict`, for both paths: a word that says course, screening,
         talk, market, meet, tasting, comedy, theatre (an English core plus the city's
         `not_music_words` in `bergamo.json`), a non-music genre or format, or the
         caption's "not-music", with no act named and no word that says music (`music_words`),
         is not live music; opera and screenings never are (owner). A mixed night with an
         act stays. The item is kept as a `rejected` row with `reject_reason: not_music`
         and the reason in `extraction.not_music`, by code (no reviewer), so the owner sees
         it and the evaluation counts it; the source approval rate reads the owner's
         decisions only. Tests: `test_pipeline_music.py`.
      4. [x] Stage 2 handle choice (2026-11-10): `profiling.handle_matches`: a handle the
         search surfaces is the source's only when its letters hold the whole name, the
         name holds the handle, or one of the name's two longest own words (not a comune
         part, not a generic word, four letters or more) is in it. The photographer, the
         Taormina bar, the town hall (twice), @popular, @zen.lounge.bar for Caffè Loto,
         @michelevilletti and @the_dreaming_home_dolomiti all fail it; the real handles of
         the first runs all pass. A passed-over handle is on the note. The wrong picks
         already in the registry are the owner's to mute; the next Stage 2 will not add
         more. Tests: `test_pipeline_handles.py`.
      5. [x] Stage 2 agenda page (2026-11-10): the home page is rarely the agenda (22 of
         33 dated sites gave the first web run nothing; Druso's nights are on
         /event-list). `profiling.agenda_candidates`: the hand list's agenda URL for a
         domain `learning.SEED_SOURCES` knows, else the home page's own links whose path
         says agenda (eventi, events, agenda, calendario, programma, concerti,
         event-list, cartellone; weaker: live, serate, gigs, spettacoli), the listing
         over one night on it, two at most, then the page itself; `check_websites`
         extracts all candidates in one Tavily call (1 credit per 5) and answers the
         first dated page per site; `choose` points the channel at it and notes
         "dated agenda at /path". Tracking parameters and fragments are cut from URLs.
         `profile_sources(websites=True)` (API `websites`, `--websites` on the CLI)
         re-checks every known website alone: no search, no Instagram, the
         Instagram channels untouched. Tests: `test_pipeline_agenda_pages.py`.
      6. [x] The 12 candidates the Apify cap left unchecked, probed 2026-11-10: 6 active
         (Qb, RockyBar, Sottovoce Speakeasy, The Floor is Lava, Zen Lounge Bar, and Il
         Binario on the town hall's handle, see 4), 3 silent, 3 with nothing found.
      7. Micro: `make start-frontend` from PowerShell [x] (2026-11-10: the API URL is a
         target-specific `export`, like PYTHONIOENCODING, instead of a `VAR=value` prefix
         cmd.exe cannot run). The pusher's flyer read through the shared agent: not a
         micro step, it changes the pusher's conversational path (the image becomes a
         structured read, not a description) and needs the `anthropic` key in the pusher's
         Fly secrets; its own small plan step, after GATE 5.
- [x] Second web agendas run (2026-11-10, after the re-check): 41 pages (33 before), 17 with
      events (11), 57 items: 23 new pending, 34 duplicates of what was already queued
      (the queue seed works), 3 turned away as not music by code, 11 past. Tavily 9
      credits, gpt-4o-mini $0.12.
- [ ] Province search (owner, 2026-11-11): two thirds of the sources are outside the city
      but Stage 1 searched 10 comuni, none in the valleys or on the lake. "Extend stage 1 to
      more than towns: search discoteche in the province, and live music in the province;
      the presearch should look for venues or events, then find the sources." Then "start
      with the new rules for Instagram, flyer just if needed; a complete search now", for
      the owner's review over the next days.
      - [x] Code (2026-11-11). The profile holds ISTAT's 243 comuni of the province (40
        before), so a venue in Gandino or Castione della Presolana keeps its town and the
        fence knows it; a postcode decides alone ("Via Caravaggio 3, 20144 Milano" named a
        comune and was inside). Maps: 7 more comuni (Clusone, Lovere, Sarnico, Trescore
        Balneario, Zogno, San Pellegrino Terme, Caravaggio) and 10 `areas` (provincia di
        Bergamo, Valle Seriana, Val Brembana, Valle Imagna, Val Cavallina, Val di Scalve,
        Lago d'Iseo, Isola Bergamasca, Bassa Bergamasca, Val Calepio) with the
        everywhere-terms; `MODE=extend` searches only the pairs no run has searched. Events
        first: the `event_search` taxonomy (3 templates x the 10 areas, Tavily, 5 pages a
        query), each dated page read once by the sweep's page extractor; every night's
        venue inside the province becomes a candidate ("live music (event page)", so
        Stage 2 probes it first; squares and streets are not sources), and the night goes
        to the queue (platform web, the page's domain as source). 1b's ranking reads its
        history by kind (the latest 50 rows no longer held the 1a run). The collect's
        estimate before the call counts each source's ceiling of 10: 132 handles since
        2026-10-28 were 1,010 posts ($2.22, over the $2 run cap, so the run would have
        refused itself); now 675 ($1.49). Tests: `test_pipeline_discover.py`,
        `test_pipeline_profile.py`, `test_pipeline_collect.py`.
      - [x] Stage 1 extend (2026-11-11/12): 68 Maps searches in two runs (SerpApi 161 of
        200 this month), 184 new candidates: the 7 comuni 12 to 24 each (many bars), the
        areas 1 to 14 each (mostly places already known). Event search: 30 Tavily
        searches, 67 dated pages read ($0.20), 57 nights in the province, 44 queue items
        (31 pending, 13 duplicates of the graph or the queue), 23 new sources. Seen in the
        event items: comune concerts, choirs, a brass quintet in Sarnico and a series in
        Costa Volpino that no other path had; noise too: a talk, a history evening, news
        headlines read as names, and the town read as the venue when a page names none.
      - [x] Two fixes after the readout (2026-11-12). A name that is only a comune ("Strozza",
        "Berbenno (BG)") is no source. A bare "club" no longer counts as music: football,
        rugby, chess, cycling and ski clubs had reached the music tier. The drop lists gain
        the valleys' shops, parks, museums, churches, spas, bus stops, rehearsal rooms,
        choirs and bands. Prune: 9, then 42 rows dropped (5 of them active or silent: a
        kids' club, a town park, a referees' section, a supermarket, a record shop).
        Left to probe: 56 music-tier candidates and 109 plain bars.
      - [x] Stage 2 on the 56 music-tier candidates (2026-11-12, two runs): Apify $0.43,
        Tavily 60, SerpApi 6; most went active (clubs, festivals and pubs of the valleys and
        the lake: Cocò, Delú, Grizzly, HYPE, Night Club Astoria, Estafestarock, Bum Bum
        Festival, Ambria Music Festival, Accademia Tadini's concert season...). Wrong and
        muted through the review API: the CAI's valley section (`dropped`; "C.A.I." now a
        drop word) and Officina Panarari on a pastry shop's handle (`silent`). The 109
        plain bars stay candidates (plain bars are muted, owner 2026-11-10).
      - [x] One collect over every active source (2026-11-12, flyers `needed`). The per-run
        caps for captions (300) and flyers (60) are sized for a twice-weekly collect: on a
        first look at 151 sources they would have left most of the posts paid for and never
        read. For this one run they were raised in a scratch compose override (captions
        1,000, flyers 250), the month caps unchanged, and the container recreated on the
        `.env` after. 627 posts from 149 sources since 2026-10-28, 577 new, 976 images
        (Apify $1.52); 564 captions ($0.09), 249 flyers ($3.18, stopped at 250); 142 items:
        139 pending, 3 duplicates; 341 posts undated (recaps, photos, and the posts left
        caption-only after the flyer cap), 81 past, 13 not music.
      - [x] Agendas (2026-11-12): 42 pages, 18 with events, 59 items: 22 pending, 37
        duplicates, 7 not music, 11 past (Tavily 9, gpt-4o-mini $0.13).
      - [x] Readout (2026-11-12). Registry: 161 active (118 outside the city, 46 towns, 15
        with no town), 163 candidates (109 plain bars), 62 silent, 194 dropped. Queue: 247
        pending, 192 of them from this search: 82 in Bergamo, 110 in about 28 other towns
        (Alzano 13, Treviglio 14, Sorisole 8, Brembate 7, Ranica 5, Vilminore 4...). 6
        pending nights are outside the province (Turin, Cannes, Orleans, Treviso: touring
        acts' own posts). Month left: SerpApi 33 of 200, Tavily 150 of 600, Apify $12.5 of
        $19 (owner's cap), Claude $11 of $15, OpenAI $1.36 of $2. No scheduled collect has
        fired since 2026-11-10: `serve.py` is not running.
      - Open, for the owner: (1) a fence for queue items: a night whose town is outside the
        province could be kept as `rejected` with `not_in_province` by code, but ISTAT's
        list has no frazioni (Grignano is Brembate's), so it needs the geocoder or a
        frazioni list; (2) the 109 plain bars: probe them (~$1.3 Apify, ~110 Tavily
        credits, most of the month's Tavily left) or keep them muted; (3) the flyer run cap
        of 60 for the twice-weekly collects, since `needed` read 249 of 577 here; (4)
        start `serve.py` so Tuesday's and Friday's collects run.
      - [x] Owner's answers (2026-11-12): "2.profile them. 3dont reject htem. 4 go with
        all the runs, but flyier read just if needed. 5start it". (1, the retriever's 20 km
        ring, is `done/wider-city-radius.md`, PR #311.)
        - Fence (3): no code rejects a night by its town; out-of-province nights stay in
          the queue for the owner.
        - Caps (4): `runs.BUDGETS` run caps raised for every collect, flyers 60 → 250 and
          captions 300 → 1,000; the month caps stay the limit; flyers still only `needed`.
        - Plain bars (2), Stage 2 in two runs (cap 50, then 55): 105 of the 128 rows left
          (19 music, 109 bars) probed; Tavily 128 (4 of them on a run a network blip
          failed), SerpApi 4, Apify $1.19. The first run
          showed generic bar names taking other towns' accounts (Bar sole →
          @bar.sole.livorno, BCCafé → @bccafe.fabriano, Bar Amadeus → @amadeus_maratea), so
          two fixes came before the second: a plain bar's Instagram is chosen only when one
          of the six posts read is geotagged in the province or a caption names its town or
          the city (`profiling.posts_are_here`); and a source the search found nothing for
          waits 60 days before it is searched again (it was searched by every run, 16 of
          the first 50). The 14 bars the first run made active were re-probed: 6 went back
          to candidate. The second run made 23 of 55 active.
        - The last 22 bars (owner, 2026-11-12: the Tavily account had spent 737 of its
          2,200 credits, "go with the 22 bars"): the pipeline's Tavily month cap rose from
          600 to 1,000 (`runs.BUDGETS`). (Owner, 2026-12-30: Tavily gives 1,000 a month in
          all, not 2,200.) One run: 13 active, 2 silent, 7 candidate (four
          of them because no post is from the town or the province); Tavily 24 (602 of
          1,000 this month), Apify $0.26. Every row of the province is probed now.
        - Not targets (owner, 2026-11-12), dropped through the review route with a note:
          "Ai portici" (San Pellegrino, it took a clothes shop's account in the same town;
          the guard cannot tell), Macloud (`macloud.hotele1.top`), Piccolo Bar di Laura
          (a `locallya.com` directory page), Caffè San Pellegrino (the town's tourism
          agenda, and InCaffè's account, which its own row already collects).
        - Sweeps (owner, 2026-11-12): Bergamo only, `serve.py` dropped the Torino,
          Marseille and San Francisco sweeps (`scheduler.md`).
        - `serve.py` (5): the "laiive flows" Task Scheduler task is registered (README) and
          started, and stops at once: Prefect Cloud answers 401, the saved API key is no
          longer valid. The owner logs in again (`prefect cloud login`), then
          `Start-ScheduledTask -TaskName "laiive flows"`.
- [x] Owner, 2026-11-13: "extracted data and review should include event description if it
      is in the post. and price and link to ticket." Measured on the queue's 179 Instagram
      captions, re-read read-only (~$0.10 on gpt-4o-mini, nothing written):
      - Description: 125 of 179; 4 of the 123 music nights lack one, and their captions say
        nothing more. Unchanged.
      - Price: 73, of which 16 a 0 ("free") on captions that never say free. Code now keeps
        a caption's 0 only when it says gratis, gratuito, free or libero.
      - Ticket link: 10 stored; 15 once the caption is read in plain letters (NFKC: Druso
        writes mailticket.it in Instagram's bold "font") and a bare ticket site gets
        `https://`. 2 of the 15 were `https://dice.fm` built from "su Dice": code drops a
        caption's link whose site the caption never wrote. 11 music nights say "link in
        bio": the ticket is on the profile, which the collect does not read.
      - A rewrite of the two prompt lines (a fuller description, ticket sites) lost
        descriptions (125 → 118) and links (15 → 11) and moved 9 music verdicts and 8
        dates on the same captions, so the words stayed: `caption-v2` is v1's words read in
        plain letters.
      - The review shows description, price and ticket link always, "not in the post" when
        empty, so a missing one can be typed in (`admin-reviews.md`).
      - The items already in the queue keep their drafts; the next collect reads with v2.
- [x] Owner, 2026-11-13: "collect also fetch each account bio link, yes ticket link as link
      in bio. yes, re-read captions already in the queue with new rules."
      - Bio link: the collect asks the same Apify actor for the `details` of the profiles
        whose new posts say "in bio" / "nella bio" (one run, ~$0.002 a profile measured);
        Stage 4 takes the profile's link as the ticket link when the caption and the
        poster wrote none, origin `bio`, confidence 0.6 (often a page of links for every
        night).
      - Re-read (`extract.reread_queue`): the 142 open Instagram items rebuilt from their
        stored caption and poster read (no new Claude call). The first dry run changed 76:
        read again, the same caption drifts (names reworded, a city and a start time moved,
        an act lost), so a re-read keeps the first read and applies only the rules: no
        "free" the caption never said, no caption link to a site it never wrote, the new
        read's description, price and ticket link where the first had none, bold letters
        made plain. Written after a clean dry run: 34 items, 23 ticket links (10 from
        bios), 10 invented "free" dropped, 3 bare `dice.fm` dropped, 4 descriptions, 2
        names out of bold. Status, dedup and confidence untouched; each changed item keeps
        the draft it replaced under `extraction.previous`. Cost: OpenAI $0.03 and Apify
        $0.02 a pass, five passes in all.
      - Worth a look: two items took `https://ninfamily.app/login` from a bio, a login page.
- [ ] 1a within budgets: sources found (new vs seeds), registry size, credits, cost, best
      and worst queries by yield.
- [ ] GATE 5: owner reviews for a week; then the evaluation and the weekly summary.
- [ ] After GATE 5, the pusher reads a flyer through the shared agent (owner, 2026-11-11; a
      small step of its own, not micro: it changes the pusher's conversational path and
      touches a Fly secret).
      - What: `services/pusher/agent/converters.image_to_text` describes a poster in plain
        prose with the OpenAI conversation model; the conversation then re-extracts the
        fields from that prose. Instead, the image goes through `laiive_shared.flyer`
        (Claude Sonnet 5.5, the structured read, `resolve_date` in code with today's date
        as the post date) and the fields come back typed: name, acts, date and time,
        venue, address, town, price, ticket link, with the model's confidences and the
        printed date beside the resolved one.
      - How, in order: (1) a module-level `anthropic.Anthropic` client in `converters.py`,
        built once from `settings.anthropic_api_key` (new pusher setting, alias
        `ANTHROPIC_API_KEY`, optional: without it the OpenAI path stays); patched in
        `services/pusher/tests/conftest.py` beside `agent.converters._client` (CLAUDE.md
        rule). (2) `image_to_text` returns the read rendered as the short labelled text the
        conversation already consumes, with the `start_at_claim` kept, so `check_draft`'s
        weekday doubt reaches the promoter as it does for a typed date; nothing else in
        the conversation changes. (3) `anthropic` added to the pusher's `pyproject.toml`
        (it is already a shared dependency) and its lock. (4) Tests: one read through
        `flyer_response()` from the search conftest's shape, the fallback without a key,
        the claim surviving to the doubt. (5) `docs/deploy.md`: `flyctl secrets set
        ANTHROPIC_API_KEY=...` on the pusher app, the owner's hand.
      - Cost: $0.013 a flyer at Phase 1's measure; the pusher sees a few a week. Budget
        guard: none beyond the key (no run registry in the pusher); say so in the plan.
      - Decision for the owner at the time: keep the OpenAI description as the fallback
        when Claude refuses or the key is missing (proposed), or fail loud.
- [ ] Aura writes only with explicit OK, approved items only, through `neo4j_writer.py`.

### From the audit of 2026-12-30, before Phase 5
Read in the code; measured only where it says so.
- [ ] A date off a web page is checked by code before it counts. The agenda stage gives every field
      0.9 because the page stated it (`agendas.py:31, 56-65`) and hands on an empty list of doubts
      (`:143`). On the Ink Club page the model alone returned 101 nights, 35 of them wrong and still
      to come (`evals/inkclub_dates`). The sweep reads that site with its own rules; this stage does
      not know them. Do: compare the weekday beside the date with the date, as for a caption
      (`check_draft`); a mismatch is a doubt and lowers the confidence; a date with no weekday gets
      less than 0.9. Test: the study's Ink Club page raises its wrong weekdays as doubts.
- [ ] The hand-listed sites are left to the sweep (owner, 2026-12-30; replaces "every active dated
      site" of 2026-11-10). It has each site's reading rules. `agenda_pages` (`agendas.py:41-53`)
      skips a site of `SEED_SOURCES` or a subdomain of one (`learning._seeded`). Cost accepted:
      their nights come with the weekly report, not in this queue. Test: a listed site is not
      fetched, a bar's own site is.
- [ ] A caption that announces several nights gives them all. `merge` keeps the first
      (`extract.py:502`) and the post is marked as read, so the others are lost. One item a night.
      Test: a caption with three dates gives three items.
- [ ] A post whose poster could not be read comes back. It waits for the next run only when its
      caption said nothing (`extract.py:994-1000`). When the caption gave the name and the poster
      held the date, the post counts as undated and is marked as read. Test: such a post stays
      unread after a failed poster read.
- [ ] No post is paid for twice. First count how many were, read only. The code has two causes:
  - The memory of read posts asks for 20,000 rows in one request (`collect.py:58-70`). Supabase
    gives 1,000 at most unless told otherwise, so older posts look new: bought, read and queued
    again. Read it in pages, and the two other long reads too (`extract.py:746, 777`).
  - All accounts are asked from one date, a day before the quietest one's last post, up to 60 days
    back (`collect.py:73-83`). The busier accounts are billed again for posts already read. Ask in
    groups of accounts with a like date.
- [ ] A night turned down stays turned down. A new read is compared with the pending nights only
      (`extract.py:767-789`), so a rejected one comes back. Compare with every night still to come,
      whatever its status. Test: reject one web night, run `make agendas`: no new row.
- [ ] Small: the weekday check does not know "mer", "gio" and "ven", the short days of Italian
      posters (`laiive_shared/checks.py:29-42`); the review page does not say which required field
      is missing, though the row holds it (`extract.py:890`); nights already past stay in the queue
      (`review.py:69-82`); after a long pause the estimate passes the run's $2 and every collect
      stops before it starts (`collect.py:151-156`).

### Phase 5: finish
- [ ] Plan to done, moved to `docs/plans/done/`. PR to `origin develop`.

## Seeds (Bergamo, owner 2026-11-10; data, not code; tracking strings stripped)
- Instagram: inkclub_bergamo, kendasoundsystem, csapacipaciana, ninfeasocialclub,
  sabbiemobili_official, zeroclub.bg, bolgia.official, crp_pignolo, giardinolacrotta,
  maite_bergamo_social_club, daste_bergamo, circoloalbafo (Seriate),
  circolinomalpensata_bergamo, utopia.direction.
- Websites: https://bobadilla.it/ , https://site.fourvenues.com/en/zero-club ,
  livemusicdieci10.it (already a vouched source; two rooms under one name in two towns).
- Collectives: Punto di Fuga (PDF) Motociclette, via Grumello 61, Bergamo: concerts and
  parties (owner 2026-11-10). Found by one Tavily search: an Eppen organiser page
  (ecodibergamo.it/eventi/eppen/organizzatore/punto-di-fuga-pdf-motociclette_1850_76),
  facebook.com/PDFMOTOCICLETTE, an Instagram location page. Its own site and handle are
  Stage 2's to find.
- Clubs from Google Maps: Bolgia (Osio Sopra), Zero Club (Via Evaristo Baschenis 9,
  Bergamo), Vibe Club (Treviolo), Thanka (Seriate), Discoteca Cascina Due Torri (Stezzano),
  Bobadilla Feeling Club (Dalmine), Setai (Orio al Serio), CaPoGiRo Joy Club (Curno),
  Garota De Ipanema (Curno), JClub (Ponte San Pietro), Queen Club (Cassinone), Decibel
  Club (Chignolo d'Isola), Discoteca Scaccomatto (Predore), Ritrovo Brasil (Ponte San
  Pietro), Life Club (Vogno Industriale), Sabbie Mobili (Chignolo d'Isola), Nikita
  (Grumello del Monte), Divina Bergamo (Grassobbio), Jam Live Studio (Nembro), Ama Club
  (Urgnano).
- Seeds are a floor, not a ceiling; the registry records seed vs discovery.

## Design (Phase 2, 2026-11-10; for GATE 2)

### Where each thing lives
| Thing | Lives in | Why |
|---|---|---|
| City profile, query taxonomy, seeds | `services/search/agent/cities/bergamo.json` (data file, no new dependency) | Config the owner edits; a new city is a new file. |
| Source registry | Supabase `discovery_sources` | Product data; reviewed in the UI; survives a laptop. |
| Run registry | Supabase `discovery_runs` | Credits and cost per run and per month, read by the UI and the eval. |
| Seen posts | Supabase `seen_posts` | Incremental Instagram runs pay only for new posts. |
| Review queue, gold set, missed events | Supabase `review_items` (one row per candidate; the owner's per-field decisions are the labels; a missed event is a row with `status='missed'`) | One table instead of three; the eval reads it. |
| Flyer dataset | Images in `services/search/data/flyers/<profile>/<post>.<ext>` (gitignored), mirrored to Supabase Storage bucket `flyers`; metadata in `flyer_images` | See "Flyer dataset" below. |
| Budgets | `config.py` settings with env aliases, defaults in code | Per provider, per run and per month; a change is an `.env` line. |
| Tavily agenda sources | `learning.SEED_SOURCES` + `search_sources`, unchanged | The existing weekly extract keeps working; a registry row links by `domain`. |

Existing code reused: `laiive_shared.drafts` (JSON -> `EventDraft`), `checks.check_draft`,
`normalize`, `sweep.page_identity`, `graph.probe_duplicate` / `similar_event`,
`graph.write_event` -> `neo4j_writer`, the admin proxy `/api/admin/search/*`
(`requireRole("admin")`), `frontend/src/admin/api/admin.ts` + `admin/ui.tsx`. Nothing in the dedup
layer changes; the seen-posts table and a source dedup by handle/domain are the only additions.

### Migration (one file, `supabase/migrations/20261110000037_discovery_pipeline.sql`)
RLS on, no user policies: written only by the search service with the service role, like
`search_reports`. The owner runs it (`supabase db push`), never me.

```sql
create table public.discovery_sources (
    id text primary key,                         -- slug: 'bolgia-osio-sopra'
    city_profile text not null,                  -- 'bergamo'
    name text not null,
    kind text not null check (kind in
        ('venue', 'collective', 'association', 'agenda', 'festival', 'municipality')),
    town text,
    domain text,                                 -- joins search_sources when it has a site
    -- [{type: website|instagram|facebook|agenda_page, url, handle, last_post_at,
    --   posts_per_month, info: text|flyer|both, method: tavily_extract|apify_ig|browser|none,
    --   chosen: bool, checked_at}]
    channels jsonb not null default '[]'::jsonb,
    status text not null default 'candidate'
        check (status in ('candidate', 'active', 'silent', 'dropped')),
    added_by text not null check (added_by in ('discovery', 'seed', 'manual')),
    found_by_run uuid,
    notes text not null default '',
    last_reviewed_at timestamptz,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);
create index discovery_sources_queue_idx on public.discovery_sources (city_profile, status);
alter table public.discovery_sources enable row level security;

create table public.discovery_runs (
    id uuid primary key default gen_random_uuid(),
    city_profile text not null,
    stage text not null check (stage in ('discover', 'profile', 'collect', 'extract', 'eval')),
    kind text not null,          -- the taxonomy's kind of search: venue_discovery, source_probe,
                                 -- web_agenda, instagram_posts, caption_read, flyer_read, eval
    provider text not null,      -- serpapi | tavily | apify | anthropic | openai | code
    request jsonb not null default '{}'::jsonb,   -- query, actor, input; never a key
    result jsonb not null default '{}'::jsonb,    -- counts, found items, eval metrics
    status text not null default 'running'
        check (status in ('running', 'done', 'failed', 'budget_stop')),
    units real not null default 0,                -- searches, credits, posts or images
    usd real not null default 0,
    month_units_after real,                       -- the provider's own counter after the run
    month_usd_after real,
    results integer not null default 0,
    new_sources integer not null default 0,
    candidates integer not null default 0,
    duplicates integer not null default 0,
    error text,
    started_at timestamptz not null default now(),
    finished_at timestamptz
);
create index discovery_runs_month_idx on public.discovery_runs (provider, started_at desc);
alter table public.discovery_runs enable row level security;

create table public.seen_posts (
    source_id text not null references public.discovery_sources (id),
    platform text not null,                       -- 'instagram'
    post_id text not null,                        -- the shortcode
    posted_at timestamptz not null,
    seen_at timestamptz not null default now(),
    run_id uuid,
    primary key (source_id, platform, post_id)
);
alter table public.seen_posts enable row level security;

create table public.flyer_images (
    sha256 text primary key,
    path text not null,                           -- <profile>/<post_id>.<ext>, local and bucket
    bytes integer not null,
    media_type text not null,
    width integer,
    height integer,
    city_profile text not null,
    source_id text,
    platform text,
    post_id text,
    post_url text,
    posted_at timestamptz,
    caption text,
    location_name text,
    reader jsonb,                                 -- {model, prompt_version, effort}
    extraction jsonb,                             -- the structured read, per-field confidence
    usd real not null default 0,
    collected_at timestamptz not null default now()
);
alter table public.flyer_images enable row level security;

create table public.review_items (
    id uuid primary key default gen_random_uuid(),
    city_profile text not null,
    run_id uuid,
    source_id text,
    platform text,
    post_id text,
    source_url text,
    image_sha256 text,
    raw_text text,                                -- caption or page text
    extraction jsonb not null default '{}'::jsonb, -- per field {value, confidence, origin}
    draft jsonb not null default '{}'::jsonb,      -- the EventDraft as code resolved it
    missing text[] not null default '{}',
    dedup jsonb not null default '{}'::jsonb,      -- {status, matched_uid, matched_name, similarity}
    status text not null default 'pending'
        check (status in ('pending', 'approved', 'rejected', 'duplicate', 'missed')),
    decisions jsonb not null default '{}'::jsonb,  -- per field {verdict: ok|changed, value, comment}
    reject_reason text,
    reviewed_by uuid,
    reviewed_at timestamptz,
    written_uid text,
    created_at timestamptz not null default now()
);
create index review_items_queue_idx on public.review_items (city_profile, status, created_at desc);
alter table public.review_items enable row level security;

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('flyers', 'flyers', true, 4194304, '{image/jpeg,image/png,image/webp}')
on conflict (id) do nothing;
```

Accepted and rejected per run are computed from `review_items` by `run_id` at read time, not
counted in `discovery_runs` (no counter drift). Owner of every row: the search service.

### City profile and taxonomy (`cities/bergamo.json`)
```json
{"id": "bergamo", "country": "IT", "languages": ["it", "en"],
 "province": {"code": "BG", "postcode_prefix": "24", "center": [45.6983, 9.6773]},
 "comuni": ["Bergamo", "Seriate", "Dalmine", "Treviglio", "Osio Sopra", "Ranica", "..."],
 "taxonomy": [
  {"kind": "venue_discovery", "provider": "serpapi_maps", "per": "comune",
   "terms": ["discoteca", "live club", "circolo arci", "centro sociale", "pub musica dal vivo",
             "sala concerti", "birreria live", "live music bar", "festival musica"]},
  {"kind": "source_probe", "provider": "tavily_search", "fallback": "serpapi_google",
   "templates": ["{name} {town} instagram", "{name} {town} eventi concerti",
                 "{name} {town} programma serate"]},
  {"kind": "event_search", "provider": "tavily_search",
   "templates": ["concerti {comune} {month_year}", "serate live {comune}", "djset {comune}",
                 "live music {comune}", "sagra musica {comune}", "aperilive {comune}"]}],
 "seeds": [{"id": "bolgia-osio-sopra", "name": "Bolgia", "kind": "venue", "town": "Osio Sopra",
            "channels": [{"type": "instagram", "handle": "bolgia.official"}]}, "..."]}
```
Each taxonomy entry is one "kind of search"; a run carries the kind, so the run registry and
the eval can say which kind pays. Province filter in code: a Maps place is kept when its
postcode starts with `24` or its address names a comune of the list; the model never decides
the radius.

### Stages, in code
- Stage 1a (`make discover CITY=bergamo MODE=intense`): Maps terms x comuni (cap 60 searches),
  province filter, dedup by normalised name + town against the registry -> `candidate` rows.
  1b (`MODE=review`, every 2 months): the same with the 10 terms that yielded most, cap 20.
- Stage 2 (`make profile CITY=bergamo`): for each `candidate` or `active` source without a
  checked channel: Tavily search (1 credit), SerpApi google only when it finds nothing; the
  found Instagram handle gets one Apify run of 5 posts (~$0.015) to read last post date,
  posts per month and whether posts carry flyers; the website gets one Tavily extract to see
  if it is an agenda (`_dated`) -> `channels[]` filled, `chosen` set by rules: Instagram when
  it posts >= 2/month, website when it is a dated agenda, both when both. Names of towns and
  venues pass through the resolver approach (`resolver`-style difflib against the graph and
  the comuni list), never a new matcher.
- Stage 3 (`make collect CITY=bergamo`, twice a week): Apify `instagram-scraper` on all
  `active` Instagram channels in one run (`directUrls`, `onlyPostsNewerThan` = the source's
  max `posted_at` in `seen_posts`, cap 100 posts); keyed on `inputUrl`, co-author posts kept
  under the asked handle; new rows in `seen_posts`; every image downloaded at once from the
  CDN (signed URLs expire) into the dataset.
- Stage 3b (`make agendas CITY=bergamo`, weekly): every active source's website chosen as a
  dated agenda by Stage 2, fetched with Tavily extract, read by the sweep's page extractor,
  queued through the same writer as the flyers (`extract.enqueue`). Not the auto-writing
  sweep: this pipeline stays dry-run with review until a source is trusted.
- Stage 4 (`make collect` continues): caption first (gpt-4o-mini, the existing text prompt +
  `drafts.entries_from_json`); the flyer agent (Claude Sonnet 5.5, the spike's prompt and
  schema, `laiive_shared/flyer.py`) runs when the caption lacks a date or a venue, or names
  no act and the post has an image. Merge in code: caption wins for price, time and ticket;
  poster wins for lineup, venue and address when the caption lacks them; day and month must
  agree where both have them, else the item goes to review with a doubt; the year comes from
  the post date (next occurrence on or after `posted_at`); past filter; `check_draft`; dedup
  rings 2 and 3 -> `review_items` row, `status='pending'`, nothing written. A per-source
  `trusted` flag is proposed (write without review when dedup is new, fields complete,
  confidence >= 0.9); not implemented without an OK.
- Stage 5: run registry rows are written at run start and end by one `Run` context manager;
  it also enforces the budget (below). `make pipeline-eval CITY=bergamo` is the evaluation.

### Budget guards (settings, env aliases; defaults for Bergamo)
| Provider | Per run | Per month | Provider counter read |
|---|---|---|---|
| SerpApi | 60 (1a) / 20 (1b) / 10 (probe) | 200 of 250 searches | `GET /account.json` |
| Tavily | 60 credits | 600 of 1000 (the sweeps keep 400) | `GET /usage` |
| Apify | $1.00 | $4.50 of $5 | `GET /v2/users/me/limits` |
| Anthropic (flyers) | 60 images | $5.00 | none; local sum of `usage` |
| OpenAI (captions) | 300 calls | $2.00 | Phoenix; local sum |

Before every call the guard checks both the local month sum (`discovery_runs`) and the
provider's own counter where one exists; the stricter wins; at the cap the run ends with
`budget_stop` and prints, per provider, used this run, used this month, left. Every run prints
the same line at its end.

### Cadence
Make targets on the host venv (`cd services/search && uv run --no-sync python -m
agent.discovery.cli ...`): the collectors need no Chromium and the dataset folder is local.
Scheduling, proposal A (recommended): Windows Task Scheduler, two tasks the owner registers
once with a PowerShell command I hand over (`Register-ScheduledTask` with `StartWhenAvailable`,
so a sleeping laptop runs it at wake): `make collect CITY=bergamo` Tuesday and Friday 09:00,
`make discover CITY=bergamo MODE=review` on the 1st every second month. Proposal B: by hand,
like `make evals`. No GitHub schedule, ever.

### Review UI (admin console)
- Route `/admin/review`, page `frontend/src/admin/reviews/AdminReview.tsx`, client
  `frontend/src/admin/api/review.ts` over the existing admin-only proxy `/api/admin/search/review/*`
  (local gateway + local search, like `/admin/sweeps`). Types in `services/shared/ts/protocol.ts`
  (`ReviewItem`, `FieldDecision`, `DiscoveryRun`, `DiscoverySource`).
- Search service routes: `GET /review?status=&source=`, `GET /review/{id}`,
  `POST /review/{id}` {decisions, status approved|rejected, reject_reason} (approve writes one
  event through `graph.write_event` -> `neo4j_writer`, source `discovery`; the click is the
  owner's explicit OK; no auto-write), `POST /review/missed` {name, date, venue, town, url},
  `GET /review/runs` (run registry with month-vs-budget), `GET /review/sources`,
  `POST /review/sources/{id}` {status}.
- Item panel: source link, image (bucket URL), raw caption, each field with ok / change /
  comment, dedup verdict with a link to the matched event, reject with a reason list
  (not_music, past, duplicate, not_in_province, wrong_date, other), approve, "missed event"
  form. Strings: the admin console's `strings.ts` is English-only by decision; the brief says
  `translations.ts`: owner's call (GATE 2).

### Evaluation (`make pipeline-eval CITY=bergamo [FROM= TO=] [--week]`)
Reads `review_items` and `discovery_runs` in the window: field accuracy per field and source
(ok / (ok + changed) over approved items), precision (approved / (approved + rejected)), recall
(approved / (approved + missed), over a reference weekend the owner checks by hand), duplicate
rate (duplicate / all), cost per accepted event (sum of run usd / approved), credits per
provider against the month budget. Prints a table and writes one `discovery_runs` row
(`stage='eval'`, metrics in `result`). `--week` adds the worst source and field, the top reject
reasons and the budget line: the weekly improvement summary I propose changes from. Recall
target proposal: 80% of the reference weekend in month 1, 90% from month 3.

### Flyer dataset (the owner's training line)
- Every image the pipeline reads is saved once by content hash to the local folder and the
  `flyers` bucket (public, like `media`; 4 MiB cap; ~150 images a month at ~200 KB is ~30 MB a
  month, years inside the free 1 GB), with its `flyer_images` row: post, caption, location,
  the model's structured read with confidences, cost.
- Labels come for free from the review: `review_items.decisions` joined on `image_sha256` give
  the corrected value of every field. Each reviewed flyer is one labelled example.
- When the training line starts: `make flyers-export` writes images + one JSONL (metadata,
  model read, corrected labels) ready for a private Hugging Face dataset or a local fine-tune.
  Not built now.
- Risks, stated: the images are fetched from `cdninstagram.com` with a plain user agent
  (public post media; worked in the spike); the actor may break when Instagram changes; rate
  limits are the actor's problem, not ours; Stories are out of scope.

### Monthly cost for Bergamo (twice a week, ~40 active sources; the Phase 2 estimate)
| Provider | Volume | Cost |
|---|---|---|
| Apify | ~1,000 posts (8 runs x ~40 sources x ~3 new posts) | ~$2.5 inside the $5 free |
| Claude Sonnet 5.5 | ~150 flyers x $0.013 | ~$2 |
| gpt-4o-mini captions | ~1,000 short calls | ~$0.3 |
| Tavily | ~120 credits (probes + 1b), sweeps separate | $0 (free 1000) |
| SerpApi | 1a once ~60, 1b ~20 every 2 months | $0 (free 250) |
| Supabase storage | ~30 MB a month | $0 |
| **Total** | | **~$5 a month** on top of today |

Measured after Stage 2 (2026-11-10, 152 Instagram channels, 33 web agendas): the channels
post ~2,270 times a month. Fetched whole: Apify ~$7, captions ~$0.7, flyers `always` ~$30
(capped at $5 by the guard), web agendas ~4 x ($0.10 + 7 Tavily credits). The registry is
four times the estimate; the owner decides between fewer sources and fewer flyer reads.

## Decisions
- 2026-11-10 (owner, GATE 0): step `supply`. `SERPAPI_API_KEY` and `APIFY_TOKEN` are in the
  root `.env` (the owner updated `.env`, not `.env.example`). Phase 1 stays inside the free
  tiers: SerpApi 250 searches/month, Apify $5 platform credit/month, Tavily 1000
  credits/month. SerpApi and Apify are called with `httpx` against their REST APIs: no new
  dependency for either.
- 2026-11-10 (owner): flyers are read by Claude Sonnet 5.5 (`claude-sonnet-5-5`). The
  `anthropic` SDK is a retriever dependency already; search or shared would need it too,
  which is a GATE 2 question. The pusher's GPT image agent is the baseline, not the target.
- 2026-11-10 (owner): every flyer image the pipeline reads is kept, with metadata, as a
  dataset for a later own extraction model (a separate line of experiments, not this plan).
  The design is Phase 2's; saving starts with the spike's 10 images.
- 2026-11-10 (owner): Dieci10 is one site with two rooms of one name in two towns (Bergamo
  and Grassobbio). Venue identity in the graph is the name within its city, so they are two
  Venue nodes; the extractor must carry each night's town and the source registry holds
  one source with two venues.
- 2026-11-10 (Phase 1, Apify): the two official actors return the same posts (30 of 30
  shortcodes) with the same fields: caption, displayUrl (a reel's thumbnail for videos),
  images[] for carousels, timestamp, shortCode, url, type Image | Video | Sidecar,
  locationName (the tagged place: "Circolo al Bafo", "Ink Club", "Ninfea Social Club"),
  ownerUsername, inputUrl. Public data, no login, 20 s a run. Charged on the Free plan:
  $0.0756 (post-scraper) and $0.0594 (instagram-scraper) for 30 posts, about $2 to $2.50
  per 1,000; the plan's $5 a month is some 2,000 posts. `onlyPostsNewerThan` works (5 posts
  since 1 Nov) so an incremental run pays only for new posts. A profile's feed carries
  collaborative posts under the co-author's name: key on `inputUrl`, never `ownerUsername`.
  Captions state weekday, day, month, hour and act ("Sabato 7 novembre, dalle 21, NEESKENS
  live"); recaps of past nights and a language course sit beside them, so "a future event or
  not" is code's call on the resolved date. Risks: the CDN image URLs are signed and expire
  (download at collection time, which is a fetch of cdninstagram.com, not instagram.com);
  the actors break when Instagram changes its pages; a private profile yields nothing.
- 2026-11-10 (Phase 1, SerpApi): `google_maps` answers 20 places a call with address,
  category, rating and a website flag, no social links: "discoteche Bergamo" found every
  seed club and two more (HYPE Club, Kristall Night Club). `ll` is a bias, not a fence:
  "circolo arci" near Bergamo answered 18 of 20 in Milan, Lecco, Monza; and "circolo arci
  Bergamo" answered 0 (Maps reads it as a place name). So a Maps query carries the comune's
  name or point and code keeps only addresses in the province (postcode 24xxx, "BG").
  `google_events` answered 8 big-hall shows for "concerti Bergamo" (ChorusLife, Donizetti,
  Candlelight; all on Eppen already) and 0 for "musica dal vivo provincia di Bergamo": not
  worth a search. `google` (web) found Punto di Fuga's Facebook page and Instagram location
  in one search: good for source profiling. 6 of the 250 free searches spent.
- 2026-11-10 (Phase 1, Tavily): bobadilla.it (home and /discoteca) is hours and prices, no
  agenda, at basic and advanced; site.fourvenues.com (Zero Club) fails at both depths and
  shows headless Chromium a bot check ("No bots on the guest list"); ra.co and rockol.it
  fail too. The clubs' channel is Instagram. Tavily search earned its credit twice: it found
  Punto di Fuga's Eppen organiser page and Bobadilla's handle (@bobadillafeelingclub).
  6 credits of 20.
- 2026-11-10 (Phase 1, flyers): 10 posters (4 circoloalbafo, 2 bolgia.official, 4
  kendasoundsystem) through Claude Sonnet 5.5, printed-only prompt, JSON schema output,
  effort low: $0.130 for the 10 ($0.013 a flyer, 3.5k-7k input tokens each). All 10 were
  recognised as event posters. Dates: 9 of 10 read and agree with the caption on day and
  month; the tenth poster prints no date (a weekly Tuesday night) and the model returned
  none instead of inventing one, the caption carries it. Only 4 posters print the year, so
  code resolves the rest from the post date. Venue on 9 of 10; the Bolgia posters add the
  address, postcode and town the caption lacks. Lineups: 13 of the 14 Bolgia DJs are on the
  poster only, so vision adds names the caption never had. Times on 7 of 10, prices on 0 of
  10 (the "Lista 20€" lives in the caption). The confidence field is informative: 0.3 on a
  banner line read as the name ("Seriate antifascista"), 0.6 on a co-headliner read as the
  name ("BLK Donuts"). Failure modes: a stall label filed as an artist ("Prodotti Locali",
  0.85), one OCR slip in free text ("Sariate"). Baseline, the pusher's GPT image agent on 3
  of them: two names mangled ("The House of Wax" -> "House Wax", "La Isla del Perreo" ->
  "La del Perreo"), one date lost ("20 NOV" without a year -> none), one time invented
  (midnight where the poster prints none), no confidence. Verdict: Sonnet 5.5 with the
  structured prompt is the shared flyer agent; caption first, the poster for lineup, venue
  and address, code for the year and the merge. Fixtures `flyers_claude.json` and
  `flyers_baseline.json`; the 10 images and their manifest rows sit in
  `services/search/data/flyers/` (gitignored), the first rows of the dataset.
- 2026-11-10 (dev box): the shell carries an empty `ANTHROPIC_API_KEY`, and dotenv keeps an
  existing variable by default, so the key in the root `.env` was invisible. `spike.py`
  loads the file with `override=True`; the pipeline's settings must do the same.
- 2026-11-10 (GATE 1, owner): the verdict column stands. SerpApi `google_maps` finds venues
  per comune (province filter in code); Tavily search probes a source, SerpApi `google` only
  when Tavily finds nothing; Tavily extract reads text agendas only; `apify/instagram-scraper`
  reads Instagram; Claude Sonnet 5.5 reads flyers; `google_events` is dropped. Flyer images
  are downloaded from Instagram's CDN at collection time for the dataset (yes). Zero Club and
  Bobadilla are Instagram-only sources for now (`zeroclub.bg`, `bobadillafeelingclub`).
- 2026-11-10 (GATE 2, owner): the migration as designed, minus `discovery_sources`: the
  registry extends `search_sources` (new columns name, kind, town, city_profile, channels,
  registry_status, added_by, found_by_run, notes, last_reviewed_at, trusted, updated_at). The
  key stays `domain`: the source's own website domain when it has one (Daste and Eppen merge
  with their Tavily rows), else `instagram.com/<handle>`, else `facebook.com/<page>`, else a
  name-town slug; platform domains (fourvenues, linktr.ee, eventbrite, dice.fm, ra.co) are
  never a key, they are channels. The Tavily ranking (`status`, the counters, `cities`) is
  untouched; `registry_status` is the pipeline's own column. `anthropic` goes into
  `services/shared` (yes). Cadence: A with Prefect: new flows in `services/search/flows/`
  (collect Tuesday and Friday, discovery review on the 1st every second month) served by
  `serve.py`; a Windows Task Scheduler task starts `serve.py` at logon, with `make search-up`
  running; the flows knock on the local gateway like `city_sweep` does. So the stages run
  inside the search container as 202 endpoints (`/discovery/discover`, `/profile`, `/collect`,
  `/eval`), and the dataset folder is a compose volume (`./services/search/data:/app/data`).
  Strings: the admin console's English-only `strings.ts`. Dataset: local folder plus the
  `flyers` bucket; the image id (sha256) keys `flyer_images` and links from `review_items`.
  Trusted flag: yes, with a confidence metric computed in code (the lowest of the model's
  per-field confidences on the required fields, caption/poster agreement, dedup clarity, the
  source's approval rate so far); auto-write only when the source is `trusted` and the
  confidence is at least 0.9 (a setting); every source starts untrusted. Jev (TypeSafe AI's
  decision model with calibrated confidence) was looked at: early access, a new vendor and
  key, not now; a possible later gate for "is this post an event?".
- 2026-11-10 (Phase 0 reading). The dedup layer today and its gaps, for the design:
  - Ring 1, page identity: a `/en/` twin of a page is never read (`sweep.page_identity`).
  - Ring 2, intra-run: norm(name or first artist) + day + norm(city) is one event; the copy
    with a real venue wins. Ceiling: two different shows with one generic name on one day.
  - Ring 3, graph: `probe_duplicate` (same name_norm + same day + same venue_norm OR same
    city) -> "exists"; `similar_event` (vector cosine >= 0.92) -> "similar", advisory only.
  - Ring 4, the writer: name_norm + venue_norm + same day -> `duplicate` (adopted when a
    promoter publishes an unowned sweep night). Strict on purpose.
  - Gaps: a show under two names across two sites is only caught by the vector ring;
    venue spelling forks ("Chorus Life Arena" / "ChorusLife Arena", dedup.md, blocked); no
    dedup of sources or venues by name; no memory of pages or posts already read, so every
    run re-extracts and re-probes. The new seen-posts table and the source dedup fill the
    last two; the first two stay with dedup.md.
- 2026-11-10. The pusher's image agent (`converters.image_to_text`) is one vision call that
  answers in prose; the pusher's text prompt then makes drafts of it. No per-field
  confidence, no "printed only" rule, no per-day lineup. The shared flyer agent of step 7
  replaces that prose step for both services; `laiive_shared.drafts` already holds the
  JSON-to-draft coercion both use.
- 2026-11-10. The search service is not traced (no `setup_tracing`), so its model cost is
  invisible to Phoenix and `daily_costs`; Tavily is the only provider counted today
  (`search_reports.stats.tavily_credits`, budget 1000 in `stats.py`). The run registry
  must count every provider itself.
- 2026-12-27. A post is marked in `seen_posts` once Stage 4 has read it, not once Stage 3 has
  collected it. On 2026-12-25 a model key had expired: both tries of the collect job paid Apify,
  marked 722 posts and read none. Stage 4 now reads oldest first, leaves a post it could not
  read for the next run (`unread` in the summary), and fails the job after three in a row. The
  owner lets the 722 go; they stay marked.
