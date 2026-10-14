---
status: done
step: supply
next: none; browser work continues in search-browser-render.md
---
# Marseille sweep

Owner (2026-10-13): a deep search for Marseille, France: live music, clubs (DJs, parties),
venues with live music. Plan the search, then extract the events.

## What the code says today
- The sweep is Italian-only: `QUERY_TEMPLATES`, `TRIAL_TEMPLATES`, `_ITALIAN_MONTHS`,
  `SWEEP_COUNTRY = "italy"` and `SWEEP_LANGUAGE = "it"` in `services/search/agent/discovery.py`.
  The comment there measured it: queries in the wrong language reach 2-3/9 local sites
  instead of 7/9. Run as is on Marseille, it would mostly find Eventbrite and Songkick.
- `city_sweep.py` says Bergamo and Torino are "the whole discovery surface, deliberately".
- Auto-write is on: a sweep writes its "new" candidates straight into Aura. A first Marseille
  run must be a dry run (`SEARCH_SWEEP_AUTO_WRITE=false`, run locally, not the Fly secret).

## Steps
- [x] 1. Research the sources by hand (web search, budget about 40 searches): city agendas,
      club and party listings (DJ nights), live venues. For each: URL of its programme page,
      does the page carry dates and year, does it need `advanced` depth.
      22 searches. Blocked: ra.co, infoconcert, agendaculturel (403); shotgun, myprovence (429).
      JavaScript, no dates: lemakeda.com, lechapiteau-marseille.fr. Baby Club has no own site.
- [x] 2. Make the language a per-city setting: French templates and months, country
      `france`, language `fr`, picked from the city. Italian cities unchanged (tests pin it).
      `FOREIGN_CITIES` in `discovery.py`; 8 French phrasings, all run (8 credits).
- [x] 3. Add the vouched Marseille sources to `SEED_SOURCES` with `cities: ["Marseille"]`.
      Songkick, dome-marseille, JDS (one page per day 19-25 Oct + electro), Fest (clubbing),
      La Friche, Le Molotov, Espace Julien.
- [x] 4. Local dry run on Marseille. Check a sample of drafts against the pages (dates,
      invented events), per the inkclub lesson.
      Run 1 (basic depth): 109 candidates, but Fest and La Friche dated today/tomorrow at 00:00
      (page says 17 and 23 Oct); JDS and the Dome listing skipped as dateless.
      Run 2 (advanced on those six): 139 candidates; dates match the pages (Omerta 17 Oct,
      Club Cabaret 23 Oct, Say My Name 23 Oct, Syndrome 81 22 Oct, Saf 25 Oct). Dome listing
      still dateless. Curated by hand to 108 (41 in 19-25 Oct): dropped Paris pages
      (pointephemere.org, concerts.paris), a New York Shotgun page, a Lyon post, comedy,
      Songkick "Tickets" titles, and cross-source twins. Writer rejects the ~10 without venue.
- [x] 5. Second search (owner, 2026-10-13), write only after it:
  - [x] a. Venue census: 116 places (scratchpad `venues.csv`). Tarpin Bien venue pages carry
        no events. 26 programme pages fetched (advanced): 21 came back, 71 upcoming drafts.
        New: Le Makeda's whole programme via scenesdusud.fr/salle/le-makeda-marseille (gives
        real venue to Fest's "Marseille 5e" nights), L'Embobineuse, L'Affranchi, GMEM,
        La Chaudronnerie, Petit Cab. Merged and curated: 153 events, 43 in 19-25 Oct.
  - [x] b. Local cultural agendas: 21 found. Readable: Curieux (best, dates and venues right),
        Ticketle, AMI. Le Mensuel dropped (every venue "La Palestre", invented times).
        Alentoor and By Night gave nothing. Ventilo empty even in Chrome (403).
  - [x] c. JavaScript pages through headless Chrome (owner's pick), own throwaway profile.
        Shotgun works once the text is cut to "Upcoming events" .. "Past events" (43k of
        consent banner before it): Baby Club, Danceteria, Le Chapiteau, Unité.22, Trolleybus,
        Scandal, Sport Beach. La Caravelle and the Opéra work. RA still blocks (bot check).
        La Caravelle's page carries schema.org dates: Alfred Yellow 16 Oct, as extracted.
  - Merged all five runs and curated: 268 events, 56 in 19-25 Oct.
- [x] 6. Owner OK given (2026-10-13) to write after step 5; write the curated list to Aura.
      268 sent through `graph.write_event`: 259 created, 9 invalid (no venue). Census after:
      events 600, upcoming 405; Marseille upcoming 232, 77 in the next 14 days.
- [x] 7. Owner: commit `feat/marseille-sweep` and PR to `develop` (2026-10-13).
- [x] 8. Playwright on what is still missing: RA (La Dame Noir), Ventilo, Cri du Port,
      Le Moulin, infoconcert venue pages, Lollipop.
      RA 403 (bot check) and Ventilo (connection refused) fail in Playwright too; Cri du
      Port's site is down (OVH 503). Infoconcert opens: its Marseille city page is 240
      concerts over 10 pages, each "NAME / Jeudi 22 octobre 2026 à 20h30 / venue / status",
      read in the page and dated in code (no model). 151 not yet in the graph (2 in
      19-25 Oct, the rest to 2027). L'Intermédiaire and Dar Lamifa show only past concerts.
      Infoconcert marks 4 written events cancelled or postponed: Patrick Bruel 30 Oct
      (annulé), NEJ' 4 Nov (annulé), Camille Yembe 14 Nov (annulé), Jazzy Bazz 22 Oct
      (reporté to 18 Feb 2027).
- [x] 8b. Owner: OK to write the 151 infoconcert events; and how to remove the 4 above.
- [x] 10. Owner (2026-10-13): every agenda, small ones too, and the underground scene.
  - Underground sources found (scratchpad `underground.csv`): Leda Atomica (via
    concertandco.com), Agenda LGBT soirées, Mille Bâbords, Concerts-Metal, Quai M and
    Le Talus open mics. Le Vortex (the live underground agenda) is Facebook only; Radar
    (squat.net) has a bot check; Démosphère asleep since 2016.
  - New agenda routes: sortiramarseille.fr (the city's own agenda, /concerts/), Curieux
    `?page=N` and 16 genre pages, marseille.fr "que faire cette semaine", Gomet agenda.
  - First runs stopped for low system memory; rerun in batches of 8 (owner asked).
    Underground 53 drafts, agendas 213; after dedup against written + infoconcert + graph:
    97, then Bouches-du-Rhône only and without Alentoor (wrong year: Ycare 2026 for 2027),
    Quai M (it is in La Roche-sur-Yon) and Agenda LGBT (drag show dated 00:00): 49.
    New: Leda Atomica (6 nights), Data, La Caverne du Jazz, Hypérion, Musicatreize,
    La Meson, L'Intermédiaire, metal nights at Molotov. Spot checks match (LAM 16 and
    24 Oct, Data 24 Oct). Nothing from OpenAgenda, Radar, Métropole, Radio Grenouille.
- [x] 11. Owner OK (2026-10-13) to write all together: 151 infoconcert + 49 = 200 created.
      Census: events 800, upcoming 605; Marseille upcoming 411, 100 in the next 14 days.
- [x] 12. Owner (2026-10-13): keep them, make it clear. Through `update_event`: Bruel,
      NEJ', Camille Yembe set `status: cancelled` with "ANNULÉ / CANCELLED" and the source in
      the description; Jazzy Bazz 22 Oct cancelled with "REPORTÉ au 18 février 2027"; the
      18 Feb copy says "NOUVELLE DATE". Cancelled ones drop out of search
      (`status = 'scheduled'`) but stay on saved cards. Embeddings refill nightly.
- [x] 13. Owner (2026-10-13): Tavily sweep again (dry run, 16 credits): 170 candidates, 86
      exists, 21 similar, 63 new; after filters 12 worth writing (Club 27 jazz club, 8
      nights, new source; Nina Uzan at La Mesón; a Molotov metal night; two Shotgun nights
      with venue set by hand). Owner OK: 12 created.
- [x] 9. Owner (2026-10-13): browser rendering inside the search service. Moved to its own
      plan, `search-browser-render.md` (branch `feat/search-browser-render`).

## Decisions
- Owner (2026-10-13): French sweep, but as a single search to feed next week (19-25 Oct).
  Not a roadmap item and not added to the weekly schedule in `serve.py`.
  Superseded 2026-10-14: owner added Marseille to the weekly schedule (`scheduler.md`).
- French phrasings bypass the learning store (no record, no promote, no trial): the store has
  no language column, so a promoted French phrasing would run in Bergamo. Domains are still
  recorded. The first-slot "trusted domains" focus is off for Marseille: those are Italian.
- Dry runs were local, with every learning-store write stubbed out: no Supabase write, no
  report row. The write (step 5) goes straight through `graph.write_event`, the call approve
  makes, for the curated list only. Auto-write was not used: it would have written the Paris
  and comedy rows.
- The extractor's date check (`extraction._DATE`) misses French forms: weekdays jeu/sam/dim
  and months févr/mai/juin/juil/août/déc. Not fixed (one-off); fix before a French schedule.
  Fixed 2026-10-14 with the schedule (avr too).
- Chrome rendering and the agenda/venue fetches are scratchpad scripts, not service code.
- Known gaps: Fest gives only a district ("Marseille 5e") as venue on club nights it alone
  carries; out-of-town JDS rows (Aix, Velaux, La Ciotat...) are kept and geocode to their towns.
