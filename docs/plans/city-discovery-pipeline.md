---
status: active
step: supply
next: Phase 2 design (data model, migration SQL, cadence, budgets, review UI, eval, cost); GATE 2
---
# City discovery pipeline (Bergamo first)

Owner, 2026-11-10: a city-extensible pipeline that finds the sources of live music in a
province, learns where each one publishes, collects twice a week, extracts (caption first,
flyer vision second), dedups, and parks everything in a review queue in dry run. Goal: a
Bergamo agenda that misses as little as possible, with the yield and the cost of every kind
of search measured. Bergamo (province) is the first city profile.

## What exists and what this adds
- Today: `discovery.sweep_city` (one city, 5 Tavily queries + vouched `SEED_SOURCES`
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
  placeholders in `.example.env`; never printed, logged or committed.
- Search runs in local Docker only. All graph writes through `neo4j_writer.py`; Aura
  writes with explicit OK; Supabase migrations handed to the owner.
- Code owns dates, radius, dedup. Models only extract and name. Names go through the
  resolver approach (`retriever/agent/resolver.py` + `clarifier.py`), no new matcher.
- Dry run first. `SEARCH_SWEEP_AUTO_WRITE` default unchanged. A per-source "trusted" flag
  may be proposed, not implemented without OK.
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
      `services/search/tests/fixtures/spike/`; `scripts/spike.py` is the runner, its ledger
      in `data/spike/ledger.json` (gitignored) enforces the caps.
- [x] Findings in Decisions below. Counters printed for every provider (`spike.py ledger`).
- [x] GATE 1: table provider x kind of search x cost x quality x verdict. Passed 2026-11-10;
      the owner's answers are in Decisions.

### Phase 2: design
- [ ] Data model: source registry, run registry, seen posts, review queue, gold set; owner
      of each; where it lives (Supabase migration SQL for the owner, or local files).
- [ ] Cadence mechanism, budget guards per provider (run, month, hard stop).
- [ ] Query taxonomy structure and city profile shape.
- [ ] Review UI plan (reuse the admin console), evaluation metrics, recall target.
- [ ] Flyer image dataset: where the images live, the manifest fields (source, post,
      caption, extraction, review verdict as the label), how it grows into a training set.
- [ ] Monthly cost estimate against $30-50.
- [ ] GATE 2: list of decisions for the owner.

### Phase 3: implement (one small commit per step, service tests after each)
- [ ] 1. City profile + query taxonomy + source registry loader + seeds as data + tests.
- [ ] 2. Provider wrappers (SerpApi, Apify, Tavily), keys from env, credits + budget guards
      + tests.
- [ ] 3. Run registry + tests.
- [ ] 4. Stage 1 discovery runner (1a intense, 1b review) + source dedup + fixture tests.
- [ ] 5. Stage 2 source profiling -> chosen channels + tests.
- [ ] 6. Stage 3 collectors: Tavily web, Apify Instagram (incremental, seen posts) + tests.
- [ ] 7. Stage 4: caption-first extraction, shared flyer agent (Claude Sonnet 5.5), dates
      in code, parser to `EventDraft`, existing dedup, dry-run output to the review queue;
      every image read is saved to the flyer dataset with its metadata + tests.
- [ ] 8. Review queue backend + UI (field-level validate / change / comment, reject
      reasons, missed event) behind admin auth + gateway and frontend tests, typecheck.
- [ ] 9. Gold set + evaluation command + weekly improvement summary + tests.
- [ ] 10. Make targets (discovery-1a, discovery-1b, collect, eval); docs only if a command
      or env var changes. `make check`.
- [ ] GATE 3: show what changed before any real run.

### Phase 4: first real run, dry run only
- [ ] 1a within budgets: sources found (new vs seeds), registry size, credits, cost, best
      and worst queries by yield. GATE 4: owner reviews the registry.
- [ ] Stage 2 profiling, then one Stage 3+4 cycle: review queue + credit report.
- [ ] GATE 5: owner reviews for a week; then the evaluation and the weekly summary.
- [ ] Aura writes only with explicit OK, approved items only, through `neo4j_writer.py`.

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

## Decisions
- 2026-11-10 (owner, GATE 0): step `supply`. `SERPAPI_API_KEY` and `APIFY_TOKEN` are in the
  root `.env` (the owner updated `.env`, not `.example.env`). Phase 1 stays inside the free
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
- 2026-11-10 (Phase 0 reading). The dedup layer today and its gaps, for the design:
  - Ring 1, page identity: a `/en/` twin of a page is never read (`discovery.page_identity`).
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
