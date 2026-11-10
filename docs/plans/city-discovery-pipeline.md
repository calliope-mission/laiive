---
status: active
step: supply
next: Phase 1 spike, inside the free tiers; GATE 1 table of provider x kind of search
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
- [ ] Apify: 1-2 Instagram profile-posts actors on 3 seed handles (club, collective,
      association). Record cost per profile and per 10 posts, fields, image URLs,
      timestamps, freshness, login-free, failure modes.
- [ ] SerpApi `google_maps` on "discoteche Bergamo"; `google_events` on one Bergamo query.
      Record quality, website and social links.
- [ ] Tavily on bobadilla.it and the Zero Club fourvenues page: can it read the list?
- [ ] 10 real flyers from the Apify output through Claude Sonnet 5.5 with a printed-only,
      per-field-confidence prompt (owner's model); 3 of them also through the pusher's GPT
      image agent as the baseline. Agreement with the caption per field, cost per flyer,
      failure modes. The 10 images are the first rows of the flyer dataset (metadata
      beside each).
- [ ] Fixtures (keys stripped) under `services/search/tests/fixtures/`.
- [ ] Findings in Decisions below. Counters printed for every provider.
- [ ] GATE 1: table provider x kind of search x cost x quality x verdict.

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
- Collectives: Motociclette Bergamo (concerts and parties; has a site, Instagram and
  Facebook, no Google listing; owner 2026-11-10). Its channels are Stage 2's to find.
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
