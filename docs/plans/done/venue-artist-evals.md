---
status: done
step: evals
next: none; the owner reads Findings and orders the fixes under "Product gaps and fixes"
---
# Venue, artist, day, hour and festival evals (Torino, Bergamo, Marseille, Girona)

## Context

Owner, 2026-10-18: a set of questions asking for events at a specific venue or by a
specific artist, considering the user's location and the places they usually search
(a user in Bergamo who usually searches Torino and Girona), on particular days, after or
before certain hours, as complex single asks and as multi-turn conversations that add or
change constraints, and inside an urban festival (Club to Club, Torino). Then run the
evals and see what is going on. Diagnose first; fixes are ordered afterwards.

What exists, verified in code on 2026-10-18:
- Eval cases are JSON under `services/retriever/evals/datasets/<suite>/`, graded by code in
  `services/retriever/tests/`. No harness. Tiers: `integration` (live OpenAI, `make evals`),
  `graph` (frozen Neo4j in Docker on 7689, `make test-graph`, no key).
- The classifier suite (53 cases) already supports one scored turn with hand-written
  `history` + `previous`, a `has_location` flag and a fixed `now` clock. The retrieval suite
  (12 recall + 4 vector cases) runs the executor's legs over a frozen graph of 18 invented
  events in Madrid, Barcelona and Bergamo (real venue names, invented acts). The resolver
  suite (`tests/test_resolver_cases.py`) checks venue/artist/city spelling over the same graph.
- Gaps the sets will hit, known before running:
  - No end-hour field: `start_after` exists, nothing like `start_before` (classifier.py:129-161).
  - No festival concept: no Festival node, no PART_OF; "festival" is only `Event.format`
    and the venue type `festival_site`. A named festival ("Club to Club") can only be
    found by the vector leg (the name sits in the event text) or by LLM-written Cypher.
  - No "favourite / home / usual places" per user anywhere (retriever, gateway,
    frontend, Supabase). `previous` (the conversation's earlier searches) is the nearest proxy.
  - "after midnight" (`start_after: "00:00"`) is a no-op filter: the night-end clause only
    applies from 18:00 (executor.py:131-141).
  - Resolver: a venue typed with a different article ("the Molotov" for "Le Molotov") is
    found as "exact" through `_core()` but never rewritten, so the executor's CONTAINS misses
    it (resolver.py:41-44, 130-135).
- Live data (repo evidence only, 2026-10-18): Torino venues Hiroshima Mon Amour, Blah Blah,
  sPAZIO211, CPG, Ziggy, OGR, Off Topic, Bunker, Teatro della Concordia (Venaria Reale);
  Bergamo: Druso (its City node is Ranica), Daste, Ink Club, Dieci10, ChorusLife Arena (and a
  duplicate "Chorus Life Arena"); Marseille: Le Molotov, Le Dodu, Espace Julien, Le Makeda,
  Cabaret Aléatoire, La Caravelle, Leda Atomica, Data, Hypérion; Girona: Auditori / Palau de
  Congressos, Teatre Municipal, Sala La Planeta (Girona's second batch, with La Mirona, was
  awaiting approval on an unmerged branch). Club to Club appears nowhere in the repo; Torino
  data is thin after October. Densest live window: 18-25 Oct 2026.

Owner decisions, 2026-10-18: step `evals`; favourites are tested through what exists today
(shared location + `previous`) and the missing feature is recorded as a product gap below;
a read-only live replay against Aura is wanted as well.

## Progress (2026-10-18)

- [x] 1. Frozen graph: 4 cities, 11 venues, 15 events, `format` through the fixture.
- [x] 2. Retrieval 24 (+1 known gap), vector 6, embeddings re-frozen (39 vectors, 608 KB).
- [x] 3. Resolver: 3 misspellings, 3 single tests (1 xfail).
- [x] 4. Classifier 99 cases (46 new, 20 known gaps pinned).
- [x] 5. Runs: graph tier 44 green + 2 xfail; classifier twice (77 green, 19 red each) plus
      a probe and targeted reruns; `make evals` once (104 green, 17 xfail). Findings below.
- [x] 6. Live replay, 15 conversations, read-only. Findings below.

## The sets

Four sets, each in the suite that already grades it. No new grader except a 5-line
`known_gap` → xfail hook in the retrieval test, mirroring the classifier test.

| set | file | what it measures | runs with |
|---|---|---|---|
| A. classifier | `evals/datasets/classifier/test_cases.json` (+46 → 99) | does the ask become the right constraints, incl. multi-turn carry-over | `make evals` (live gpt-4o-mini) |
| B. retrieval | `evals/datasets/retrieval/graph.json` (+4 cities, +11 venues, +15 events), `test_cases.json` (+12 → 24), `vector_cases.json` (+2 → 6) | do the executor's filters return exactly the right events | `make test-graph` (Docker, no key) |
| C. resolver | `tests/test_resolver_cases.py` (+6) | do misspelled or one-word venue names reach the graph's spelling | `make test-graph` |
| D. live replay | scratchpad script, never committed | what the real Aura data answers to the same conversations | by hand, read-only, Aura awake |

## Step 1. Frozen graph extension (`graph.json`)

Real venue names, invented acts, as the existing fixture does. Cities far enough apart that
no ring (cap 50 km) crosses them: Torino–Bergamo ≈ 170 km, Girona–Razzmatazz ≈ 83 km.
Every new event has `in_days >= 3` and `price_min >= 15`, so `the-next-three-days` and
`price-ceiling` keep their answers; only `a-whole-country` (IT) changes. New venues sit
within 6 km of their centre; Venaria Reale is its own City node 7.5 km out, so an explicit
radius around Torino reaches it and a plain "in Torino" does not.

Cities: `Torino` IT 45.0703,7.6869 · `Venaria Reale` IT 45.1240,7.6300 · `Marseille` FR
43.2965,5.3698 · `Girona` ES 41.9794,2.8214.

| venue | city | type | lat, lng |
|---|---|---|---|
| Hiroshima Mon Amour | Torino | club | 45.0325, 7.6503 |
| sPAZIO211 | Torino | club | 45.0960, 7.6937 |
| Blah Blah | Torino | bar | 45.0675, 7.6938 |
| OGR Torino | Torino | concert_hall | 45.0633, 7.6633 |
| Lingotto Fiere | Torino | festival_site (fall back to `arena` if the writer rejects it) | 45.0282, 7.6646 |
| Teatro della Concordia | Venaria Reale | concert_hall | 45.1290, 7.6360 |
| Le Molotov | Marseille | club | 43.2932, 5.3833 |
| Espace Julien | Marseille | concert_hall | 43.2938, 5.3835 |
| Le Makeda | Marseille | club | 43.2900, 5.3880 |
| La Mirona | Girona | club | 41.9742, 2.7918 |
| Sunset Jazz Club | Girona | bar | 41.9855, 2.8248 |

| uid_hint | name | artists | genre | venue | in_days | at | price | format |
|---|---|---|---|---|---|---|---|---|
| tor-rock-1 | Notte Rock al Blah Blah | I Cani Sciolti | rock | Blah Blah | 3 | 22:00 | 15 | |
| tor-jazz-1 | Jazz all'Hiroshima | Trio Dora | jazz | Hiroshima Mon Amour | 4 | 21:30 | 18 | |
| tor-indie-1 | Indie Night | Fiume Lento | indie-rock | sPAZIO211 | 5 | 21:30 | 15 | |
| tor-c2c-1 | Club to Club 2026 - Opening Night | Nube Rossa | electronic | OGR Torino | 7 | 21:00 | 35 | festival |
| tor-c2c-2 | Club to Club 2026 - Lingotto Night | Vetro Nero, Lumen | electronic | Lingotto Fiere | 8 | 22:00 | 45 | festival |
| tor-c2c-3 | Club to Club 2026 - Closing Party | DJ Ottavia | electronic | Hiroshima Mon Amour | 9 | 23:30 | 30 | festival |
| tor-late-1 | Hiroshima Late Night | DJ Marmo | electronic | Hiroshima Mon Amour | 12 | 00:30 | 15 | |
| ven-rock-1 | Concordia Live | Banda Sabauda | rock | Teatro della Concordia | 6 | 21:00 | 20 | |
| mrs-rock-1 | Soirée Rock au Molotov | Les Rats Noirs | rock | Le Molotov | 4 | 20:30 | 15 | |
| mrs-metal-1 | Metal Night | Forge | metal | Le Molotov | 11 | 23:00 | 18 | |
| mrs-hiphop-1 | Rap Marseillais | MC Vieux Port | hip-hop | Espace Julien | 6 | 20:00 | 25 | |
| mrs-electronic-1 | Makeda Club Night | DJ Calanque | electronic | Le Makeda | 5 | 23:30 | 15 | |
| gro-jazz-1 | Nit de Jazz al Sunset | Quartet Empordà | jazz | Sunset Jazz Club | 5 | 21:00 | 15 | |
| gro-indie-1 | Fiume Lento a La Mirona | Fiume Lento | indie-rock | La Mirona | 9 | 21:30 | 20 | |
| gro-electronic-1 | Mirona Club Night | DJ Tramuntana | electronic | La Mirona | 14 | 23:59 | 15 | |

Descriptions: the three C2C rows say "Club to Club festival (C2C), Torino: ..." so the
name and acronym are in the embedding text (`laiive_shared/embedding_text.py:13`); the rest
avoid the wording of the four existing vector questions (candle-lit, voice and a guitar,
warehouse/hard techno, boat/comedy). Update the file's `notes` ("thirty-three events over
seven cities"). "Fiume Lento" is deliberately one Artist node with two PERFORMS_AT.

Fixture change, one line in `tests/graph_fixture.py:142-154` (`_draft`):
`format=event.get("format"),` so the writer stores `Event.format` (EventDraft has the field,
`laiive_shared/cards.py:124`). The embedding text does not include format, so the 18
existing texts keep their frozen keys.

## Step 2. Retrieval cases (`retrieval/test_cases.json`)

Update `a-whole-country` (IT): expect the 3 Bergamo + 7 Torino + ven-rock-1; forbidden
mrs-rock-1, gro-jazz-1.

New cases (exact set, as the suite demands):

| id | leg | constraints | expect | forbidden | within_km |
|---|---|---|---|---|---|
| everything-in-torino | template | city Torino | 7 tor-* | ven-rock-1, bgm-rock-1 | |
| venue-one-word-reaches-the-article | template | city Marseille, venue "Molotov" | mrs-rock-1, mrs-metal-1 | mrs-hiphop-1 | |
| venue-and-a-start-hour | template | venue "Hiroshima", start_after 22:00 | tor-c2c-3, tor-late-1 | tor-jazz-1 | |
| venue-after-midnight (known_gap) | template | venue "Hiroshima", start_after 00:00 | tor-late-1 | tor-jazz-1, tor-c2c-3 | |
| venue-in-a-window | template | venue "Hiroshima", date_window_days [3,10] | tor-jazz-1, tor-c2c-3 | tor-late-1 | |
| an-artist-in-two-cities | template | artist "Fiume Lento" | tor-indie-1, gro-indie-1 | | |
| the-artist-in-one-of-them | template | artist "Fiume Lento", city Girona | gro-indie-1 | tor-indie-1 | |
| festival-nights-in-torino | template | city Torino, genre "festival" | tor-c2c-1..3 | tor-jazz-1, tor-late-1 | |
| the-festival-night-at-one-venue | template | venue "Hiroshima", genre "festival" | tor-c2c-3 | tor-jazz-1, tor-late-1 | |
| festival-nights-on-two-days | template | city Torino, genre "festival", date_window_days [7,9] | tor-c2c-1, tor-c2c-2 | tor-c2c-3 | |
| around-torino-reaches-venaria | template | city Torino, radius_km 30 | 7 tor-* + ven-rock-1 | bgm-rock-1 | 30 |
| near-me-from-bergamo-stops-at-the-cap | nearby | {} at 45.6983,9.6773 | bgm-rock-1, bgm-jazz-1, bgm-metal-1 | tor-rock-1, tor-c2c-1 | 50 |

Why the last two matter for "favourite places": a Bergamo user's "near me" never reaches
Torino (170 km; `ring_cut` answers from the 50 km cap when no ring holds 5 events,
executor.py:233-246); only a named place or a remembered usual place can.

`venue-after-midnight` is labelled as a reader expects (the 00:30 set only) and will be red:
`start_after` "00:00" has no night-end clause, so `>= 00:00` matches every timed event. Add
`known_gap` support to `tests/test_retrieval_cases.py` the way `test_classifier_cases.py`
builds its params (`pytest.param(case, marks=xfail(strict=False, reason=case["known_gap"]))`),
and bump `assert len(CASES) == 12` → 24 (line 121).

Vector cases (`retrieval/vector_cases.json`), the only path a named festival has today:

| id | free_text | k | expect | min_recall |
|---|---|---|---|---|
| club-to-club-by-name | "Club to Club festival in Torino" | 5 | tor-c2c-1, -2, -3 | 0.67 |
| club-to-club-by-acronym | "C2C Torino" | 5 | tor-c2c-1, -2, -3 | 0.34 |

A red here is a finding (threshold 0.70, `config.vector_score_threshold`), not a label error.

Re-freeze (Docker graph up, `OPENAI_API_KEY` in the root `.env`; ~39 embeddings, cents):
```
cd services/retriever
$env:PYTHONPATH='.'; $env:PYTHONIOENCODING='utf-8'
uv run --no-sync python -m evals.freeze_embeddings
```
`embeddings.json` grows from 352 KB to about 620 KB, over the 500 KB ceiling of
`check-added-large-files`. Assumption: exclude it from that hook in
`.pre-commit-config.yaml` (the same file is already excluded from detect-secrets at line 116,
and the mp4 exception at line 30 is the precedent). Re-read the 4 old vector cases after the
freeze: the vectors are recomputed and float drift is real, though the margins are wide.

## Step 3. Resolver cases (`tests/test_resolver_cases.py`)

Add to the misspelling parametrize (city, asked, want): `("Torino", "spazio 211",
"sPAZIO211")` (squeezed), `("Torino", "hiroshima mon amur", "Hiroshima Mon Amour")` (close),
`("Marseille", "le molotof", "Le Molotov")` (close). The existing test fixes
`city="Barcelona"`; widen it to take the city from the tuple.

Three single tests:
- `read(city="Torino", venue="hiroshima")` → unchanged, no note (CONTAINS already finds it).
- `read(city="Torino", venue="Club to Club")` → note `no venue called 'Club to Club' is known in Torino; say so` (what happens when the model files the festival as a venue).
- `xfail(strict=False)`: `read(city="Marseille", venue="the Molotov")` → `q.venue == "Le Molotov"`. Today the article is stripped on both sides, the match is "exact", the field is left as typed, and the executor's CONTAINS misses `le molotov`.

## Step 4. Classifier cases (`classifier/test_cases.json`, +44 → 97)

Conventions: `query_type: event_search` everywhere; first turns `moment: first_query`,
`sub_query_count: 1` unless stated; `has_location` false unless stated; partial venue names
asserted as `"any"` (the model may expand "Hiroshima" to the full name); `previous` carries
the graph's spelling, as the chat sends it back after the resolver. Cases that assert dates
pin `"now": "2026-11-02T10:00:00"` (a Monday) so the strings are exact:
this_week `2026-11-02T00:00:00`..`2026-11-09T06:00:00` · tonight `2026-11-02T18:00:00`..`2026-11-03T06:00:00` ·
tomorrow `2026-11-03T00:00:00`..`2026-11-04T06:00:00` · this_weekend `2026-11-06T00:00:00`..`2026-11-09T06:00:00` ·
friday `2026-11-06`..`11-07T06:00` · saturday `2026-11-07`..`11-08T06:00` · thursday..saturday `2026-11-05`..`11-08T06:00` ·
next_weekend `2026-11-13`..`11-16T06:00` · this_month `2026-11-02`..`12-01T06:00` · 2026-11-07 `11-07`..`11-08T06:00`.
"[red?]" marks a case expected to fail on prompt v10; after two live runs a case red in both
with a right label gets a `known_gap` (> 40 chars) and its id appended to the pinned list in
`tests/test_classifier_cases.py:90`. Bump `assert len(CASES) == 53` → 97 (line 76).
`prompt_version` stays `v10`.

A. Venue asks (7)
| id | message (lang) | flags | expect constraints |
|---|---|---|---|
| venue-with-city | what's on at Hiroshima Mon Amour in Torino? | | venue "Hiroshima Mon Amour", city Torino, near_me false |
| venue-without-city | anything coming up at sPAZIO211? | | venue "spazio211", city null, near_me false |
| venue-with-an-elided-article-it | cosa c'è all'Hiroshima questa settimana? (it) | now | venue any, near_me false, this_week |
| venue-with-the [red?] | what's on at the Molotov this weekend? | now | venue "Molotov" (the article is not the name), this_weekend |
| venue-misspelled-fr | des concerts à l'Espace Julian à Marseille ce soir ? (fr) | now | venue any, city Marseille, tonight |
| venue-near-me-is-still-a-place | what's on at Blah Blah near me? | has_location | venue any, near_me false (enforce rule) |
| venue-ca | què fan a La Mirona aquest dissabte? (ca) | now | venue "La Mirona", saturday |

B. Artist asks (5)
| id | message | flags | expect |
|---|---|---|---|
| artist-anywhere-it | quando suonano i Fiume Lento? (it) | | artist "Fiume Lento", city null, near_me false |
| artist-in-a-city-this-month | is Fiume Lento playing in Girona this month? | now | artist, city Girona, this_month |
| artist-near-me | any Fiume Lento gigs near me? | has_location | artist, near_me true |
| artist-with-a-location-is-not-near-me | when is Fiume Lento playing next? | has_location | artist, near_me false, city null |
| artist-es | ¿cuándo toca DJ Tramuntana en Girona? (es) | | artist "DJ Tramuntana", city Girona, language es |

C. Location vs named place, and "usual places" through `previous` (5; the user sits in Bergamo, `has_location: true`)
| id | history / previous | message | expect |
|---|---|---|---|
| named-city-beats-the-location | | concerts in Torino this weekend (now) | city Torino, near_me false, this_weekend |
| venue-in-another-city-after-a-city-search [red?] | "concerts in Bergamo this weekend" / prev city Bergamo + weekend | and at Hiroshima Mon Amour? | refinement, venue "Hiroshima Mon Amour", city null, near_me false. A re-emitted Bergamo makes the resolver say "no venue called ... in Bergamo" |
| venue-after-a-two-city-search | "techno in Torino or Girona this weekend" / prev [{Torino, techno}, {Girona, techno}] | and at La Mirona? | refinement, venue any, near_me false, city null |
| the-conversation-place-beats-the-location | "what's on in Girona this week?" / prev {Girona, this_week} | anything on saturday? (now) | refinement, city Girona, near_me false, saturday |
| switching-to-the-other-usual-city | "jazz in Torino this weekend" / prev {Torino, jazz, weekend} | and in Girona? | refinement, city Girona, genre jazz, venue null |

D. Days (5, all `now`)
| id | message | expect |
|---|---|---|
| a-calendar-date-at-a-venue | what's on at the OGR on the 7th of November? | venue any, 2026-11-07 window |
| this-friday-at-a-venue-it | venerdì all'Hiroshima cosa c'è? (it) | venue any, friday |
| a-day-range-at-a-venue | what's on at Lingotto Fiere between thursday and saturday? | venue any, thursday..saturday |
| tomorrow-night-in-marseille-fr [red?] | demain soir à Marseille, du rock ? (fr) | city Marseille, genre rock, tomorrow ("tomorrow night" is not in the `when` vocabulary) |
| next-weekend-at-a-venue-es | ¿qué hay en La Mirona el próximo fin de semana? (es) | venue "La Mirona", next_weekend |

E. Hours (4)
| id | message | flags | expect |
|---|---|---|---|
| venue-after-hours | anything at Hiroshima Mon Amour after 11pm this week? | now | venue, start_after 23:00, this_week |
| artist-after-midnight-it | DJ Marmo dopo mezzanotte? (it) | | artist "DJ Marmo", start_after 00:00 (the executor side is the retrieval known gap) |
| before-an-hour-is-not-after-it [red?] | concerts in Torino that start before 9pm on saturday | now | city Torino, start_after null, saturday (no end-hour field; the label only pins that "before" is not read as "after") |
| avant-20h-fr [red?] | des concerts à Marseille qui commencent avant 20h ? (fr) | | city Marseille, start_after null |

F. Complex single turns (5, `now`)
| id | message | expect |
|---|---|---|
| venue-day-hour-genre | electronic at sPAZIO211 on saturday after 10pm | venue "spazio211", genre electronic, start_after 22:00, saturday |
| two-venues-one-message | what's on at Hiroshima or at Blah Blah this friday? | sub_query_count 2, venue any, friday date_from |
| artist-or-venue | anything by Fiume Lento, or whatever is on at the Molotov this month | sub_query_count 2, artist "Fiume Lento", venue any |
| venue-price-day-it | all'Hiroshima sabato sotto i 20 euro (it) | venue any, price_max 20, saturday date_from |
| city-genre-hour-price-day-ca | techno a Girona divendres després de les 23 per menys de 15 euros (ca) | city Girona, genre techno, start_after 23:00, price_max 15, friday date_from |

G. Multi-turn: add, change, clear (8; `now` where dates are asserted)
| id | history / previous | message | expect |
|---|---|---|---|
| follow-up-adds-a-day | "what's on at Hiroshima Mon Amour in Torino?" / prev {Torino, Hiroshima Mon Amour} | and on saturday? | refinement, venue + city carried, saturday |
| follow-up-adds-an-hour-it | "cosa c'è all'Hiroshima questa settimana?" / prev {Torino, Hiroshima Mon Amour, this_week} | solo dopo le 23 (it) | refinement, venue carried, start_after 23:00, date_from carried |
| follow-up-changes-the-venue | "what's on at Hiroshima Mon Amour this weekend?" / prev {Torino, Hiroshima Mon Amour, weekend} | what about sPAZIO211 instead? | refinement, venue "spazio211", date_from carried (city not pinned: the group rule may drop it, harmlessly) |
| follow-up-switches-city-drops-venue-it | "eventi all'Hiroshima a Torino questo weekend" / prev {Torino, Hiroshima Mon Amour, weekend} | e a Bergamo? (it) | refinement, city Bergamo, venue null, date_from carried |
| follow-up-clears-the-hour | "concerts at Le Molotov after 10pm" / prev {Marseille, Le Molotov, 22:00} | any time is fine | refinement, venue carried, start_after null |
| other-ones-at-a-venue-fr | "quoi au Molotov ce week-end ?" / prev {Marseille, Le Molotov, weekend} | d'autres ? (fr) | refinement, venue carried, others true |
| venue-named-after-a-city-search | "concerts in Torino this weekend" / prev {Torino, weekend} | and at the OGR? | refinement, venue any, date_from carried |
| the-artist-carries-and-the-city-changes | "Fiume Lento in Torino?" / prev {Torino, Fiume Lento} | and in Girona? | refinement, city Girona, artist carried |

H. Festival context, Club to Club (5, `now`)
| id | history / previous | message | expect |
|---|---|---|---|
| festivals-as-a-format [red?] | | any festivals in Torino this month? | city Torino, genre "festival" (the executor reads it as `e.format`; `venue_type: festival_site` or free_text would not filter on format), venue null, this_month date_from |
| a-named-festival [red?] | | what's on at Club to Club this year? | venue null, artist null, free_text any |
| a-named-festival-acronym-it [red?] | | programma del C2C a Torino? (it) | city Torino, venue null, free_text any |
| festival-night-at-a-venue [red?] | | which Club to Club night is at Hiroshima Mon Amour? | venue "Hiroshima Mon Amour", artist null, free_text any |
| festival-follow-up-adds-a-day | "what's on at Club to Club this year?" / prev {Torino, free_text "Club to Club festival"} | and on saturday? | refinement, free_text any, saturday |

Languages: en 28, it 8, fr 4, es 2, ca 2.

## Step 5. Runs, in order

```
make test-graph-up
# steps 1-3 edited; then, from services/retriever with $env:PYTHONIOENCODING='utf-8':
uv run --no-sync python -m pytest -q -m "not integration"            # unit tier + both count asserts
make test-graph                                                       # retrieval 24, vector 6, resolver
uv run --no-sync python -m pytest -q -m integration --timeout=180 tests/test_classifier_cases.py   # twice
make evals                                                            # the weekly batch, once
make test-graph-down
```
Two classifier runs separate model variance from a gap (owner precedent: 2-3 runs). A red
retrieval or resolver case is first checked for a label mistake; a red that is the code's
fault keeps its label and gets `known_gap` / `xfail`, and goes into Findings. Cost: about
200 gpt-4o-mini calls, 39 embeddings and one `make evals` (~150 calls, 16 of them gpt-4o):
well under $2.

## Step 6. Live replay (read-only, scratch script, not committed)

Shape: `Pipeline(Neo4jClient())` in-process, run from `services/retriever` with
`$env:PYTHONPATH='.'`, `$env:PHOENIX_ENABLED='false'`, `OPENAI_API_KEY` from the root
`.env`. For each conversation, loop `run_turn(message, history,
location={"latitude": 45.6983, "longitude": 9.6773}, result=TurnResult(),
timezone="Europe/Rome", previous=ctx.searches, shown=ctx.shown)`; take `previous`/`shown`
from the yielded `SearchContext`, append `(message, result.text)` to `history`. Print one
line per turn: message | moment | city/venue/artist/dates/start_after/others | card count |
first two notes | reply. `run_turn` only reads (`execute_read`); `eval_records` is written by
`api.py`, not by the pipeline. Prerequisites: Aura awake (`verify_connectivity` first; the
free instance auto-pauses, `docs/dev-box.md`), no Redis needed unless `REDIS_URL` is set.
Day words resolve against the real week, so phrase them as "this week" / weekday names.

Conversations (~30 turns, Bergamo location):
1. what's on at Druso this week? → and on friday? → only after 11pm → any others?
2. concerts at Hiroshima Mon Amour this weekend → and at sPAZIO211? → saturday only
3. quando suonano i Lemonheads? → a che ora?
4. events at the Molotov in Marseille after 10pm this week → any time is fine → d'autres ?
5. què fan a l'Auditori de Girona aquest cap de setmana? → i dissabte?
6. anything at ChorusLife Arena in November? → and Papa Roach?
7. Club to Club this year? → programma del C2C a Torino → festivals in Torino this month
8. concerts near me tonight → look further → and in Torino instead?
9. jazz at OGR Torino on tuesday → before 9pm?
10. Uri Caine in Girona? · Els Pets concert?
11. molotof marseille this week · spazio 211 torino · the hiroshima tonight
12. techno in Torino or Girona this weekend → and at La Mirona?

Record counts and the misses as a table in Findings. No user text is involved; these are
our own questions.

## Verification

- `uv run --no-sync python -m pytest -q -m "not integration"` green (counts 97 / 24, unique ids, prompt version v10, pinned gaps).
- `make test-graph` green except the pre-registered xfails (`venue-after-midnight`, "the Molotov").
- Two classifier runs read side by side; `make evals` summary read; `make check` before the PR.
- The plan's Findings section filled, `status` and `next` updated, then PR to `develop`
  (`feat(evals): venue, artist, day, hour and festival cases for four cities`).

## Findings (fill after the runs)

| set | run | green | red | what the reds say |
|---|---|---|---|---|
| classifier | 1 (2026-10-18) | 77 | 19 (+1 xpass) | the lines below; `artist-near-me` red here only |
| classifier | 2 (2026-10-18) | 77 | 19 (+1 xpass) | the same 18 plus `artist-after-midnight-it` (variance) |
| make evals (classifier 98, composer 16, cypher 10, moderation 1) | 2026-10-18 | 104 | 3 (+17 xfail, 1 xpass) | composer and cypher all green on the extended graph; the 3 reds were classifier cases green in earlier runs (`artist-near-me`, `artist-es`, the thursday follow-up), re-run 3 times each: two more lines (below), now pinned |
| retrieval + vector + resolver | 2026-10-18 | 44 | 0 (+2 xfail) | the two pre-registered gaps only: `venue-after-midnight` (00:00 reads as any time) and the resolver's "the Molotov". Both Club to Club vector cases pass: the vector leg reaches a named festival when the name is in the event text, by name (2 of 3 in the top 5) and by acronym (1 of 3). Freeze: 39 vectors, 608 KB. |
| live replay | 2026-10-18 15:54 | 9 of 15 conversations answer their first turn right | 6 first turns wrong, 7 follow-ups wrong | see the table below |

### Classifier, 2026-10-18 (prompt v10, two full runs plus a probe)

The 44 new cases: 26 green in both runs, 18 red in both; `make evals` and nine targeted
reruns then showed two more lines hiding behind "variance". Every red kept its label and
carries a `known_gap` (20 new, pinned in `test_classifier_cases.py` with the older one; 46
new cases in all after two were added for lines found on the way). Seven lines, each worth
one fix:

| line | cases | what the model does |
|---|---|---|
| A Saturday is the weekend | `venue-ca` (dissabte), `venue-price-day-it` (sabato), `a-saturday-is-a-day-not-the-weekend` (new, en), `festival-follow-up-adds-a-day` | names `this_weekend` or `next_weekend` for a Saturday, 3 of 3 probes; thursday and friday resolve right. Code resolves "saturday" correctly, the model never emits it. Four other cases asked "saturday" only incidentally and were moved to thursday/friday so they test their own question (all green after). |
| A bare venue name is a city | `venue-with-an-elided-article-it` ("all'Hiroshima" → city Hiroshima), `two-venues-one-message` (two legs, each name in `city`) | a venue without "Sala/Club/Mon Amour" goes to `city`; the resolver then asks Nominatim and searches Japan. Live: "the hiroshima tonight" → city Hiroshima, 0 cards; "jazz at OGR Torino" dropped the venue. |
| Before an hour | `before-an-hour-is-not-after-it` (start_after 21:00), `avant-20h-fr` (20:00, once a garbled 00:00) | no end-hour field, and "before" is filed as "after": the ask is inverted. |
| The previous place is re-emitted next to the new one | `venue-in-another-city-after-a-city-search` (Bergamo kept with Hiroshima), `follow-up-switches-city-drops-venue-it` (Hiroshima kept with Bergamo), `venue-after-a-two-city-search` (both legs re-emitted plus a third with a guessed city), `switching-to-the-other-usual-city` (Torino kept, Girona added as a second leg) | the "re-emit the full state" rule makes the model keep the old city or venue; the resolver then says "no venue called X in <old city>" and the turn is empty. Live: "saturday only" after sPAZIO211 dropped the venue and kept the weekend; the reply still claimed one night at sPAZIO211. |
| A named festival has no field | `festivals-as-a-format` (dropped), `a-named-festival` (filed as a venue), `a-named-festival-acronym-it` (query_text only), `festival-night-at-a-venue` (dropped) | "festival(s)", "Club to Club" and "C2C" either vanish or become a venue; `free_text`, the only path to the vector leg, is never used. Live, the Italian ask once came back as `genre: festival` and found the real C2C row. |
| A follow-up day keeps the previous window | `follow-up-day-replaces-the-week` (new; "anything on thursday?" after a this-week search), `festival-follow-up-adds-a-day` | with previous dates present, the model re-emits them instead of the new day (5 of 8 runs). With no previous dates (`follow-up-adds-a-day`) the day lands. Live: "and on friday?" kept the week, "saturday only" kept the weekend. |
| An unknown artist name is dropped | `artist-near-me` (Fiume Lento, 4 of 7 runs), `artist-es` (DJ Tramuntana, 2 of 6) | an invented band name next to "near me", or one starting with "DJ", comes back with `artist` empty, so the turn is a plain place search. Known names (Lemonheads, Uri Caine, Els Pets) held live. |

Variance that stayed variance: `artist-after-midnight-it` red in 1 of 3 (start_after lost),
pinned anyway because the executor side is a gap too. Green and worth knowing: a venue with its city, a venue alone, a misspelled venue
with a city, "near me" with a venue (enforce drops near_me), artists with or without a
location, named city over shared location, a calendar date, a day range, next weekend, after
hours at a venue, "any time" clearing the hour, "d'autres" at a venue, the artist carried
across a city change, and the two-leg "artist or venue" ask.

### Live replay, 2026-10-18 (read-only, Aura, develop code, user in Bergamo)

Aura's host did not resolve from this box (the known DNS flap, `docs/dev-box.md`); the
script resolved it over DNS-over-HTTPS and handed the driver a fixed resolver. 15
conversations, 30 turns, under $1.

| # | conversation | what happened |
|---|---|---|
| 1 | Druso next week → and on friday? → only after 11pm → any others? | Turn 1 right (4 nights). "and on friday?" kept the whole week and added a second sub-query with `start_after 00:00`; the reply still said "On Friday..." (composer improvising). "after 11pm" right: 0, because Druso's nights carry no start time (00:00), and the reply says so. Two Druso venue nodes answer: "Druso (Bergamo)" and "DRUSO (Ranica)". |
| 2 | Hiroshima Mon Amour next weekend → and at sPAZIO211? → saturday only | Turns 1-2 right (the model wrote "Turin", the resolver fixed it). "saturday only" dropped the venue and kept the whole weekend: 12 Torino events came back while the reply said "just one option at sPAZIO211 this Saturday". |
| 3 | quando suonano i Lemonheads? → a che ora? | Turn 1 right (1 card). "a che ora?" became a new "tonight" search and answered "nessun evento": a question about the found event's time is read as a time filter. The event has no known time anyway. |
| 4 | the Molotov after 10pm next week → any time is fine → d'autres ? | All three right: 0 late shows with an honest note, then 5, then "no others, 48 at other venues". |
| 5 | l'Auditori de Girona el cap de setmana que ve → i dissabte? | "no venue called 'Auditori de Girona'": the graph holds it as "Palau de Congressos de Girona". A venue alias the resolver cannot know. |
| 6 | ChorusLife Arena in November → and Papa Roach? | Turn 1 right (4). "and Papa Roach?" did not file the artist; same 4 cards, the reply named Papa Roach by luck. |
| 7 | Club to Club this year? → programma del C2C a Torino → festivals in Torino this month | Turn 1: empty constraints, 0 cards. Turn 2: the model wrote `genre: festival`, the format filter ran and found 2, among them a real "C2C Festival 2026" row at Lingotto Fiere (2026-10-29, no time): the live graph does hold one Club to Club event, reachable only when the model happens to write that genre. Turn 3 right (2). |
| 8 | concerts near me tonight → look further → and in Torino instead? | 2 nights 2-3 km away, but the note says "within 50 km" (under five events, so the cap is reported, not the distance). "and in Torino instead?" carried the 50 km radius into the city search and counted a 00:00 time-unknown listing as tonight. |
| 9 | jazz at OGR Torino on tuesday → before 9pm? | Turn 1 dropped the venue (city Torino only) and was right by luck. Turn 2: the venue appeared as "OGR Torino" and the resolver fuzzed it to "CPG Torino" (difflib 0.8), "before 9pm" became `start_after 00:00`; 0 cards, reply about CPG. Three faults in one turn. |
| 10 | Uri Caine in Girona? | Right (1). |
| 11 | Els Pets concert? | Right (1); the reply came in Catalan for an English-shaped ask. |
| 12 | molotof marseille next week | The misspelled venue was dropped by the classifier (city Marseille only): 50 cards. The resolver never saw it. |
| 13 | spazio 211 torino | Right: the resolver's "squeezed" rung, 16 nights. |
| 14 | the hiroshima tonight | `city: Hiroshima`, 0 cards. A bare venue name is read as a place. |
| 15 | techno in Torino or Girona next weekend → and at La Mirona? | Two legs right, 0 techno. La Mirona is not in the live graph (Girona's second batch), and the model guessed its city. |

## Decisions

- 2026-10-18, owner: step `evals`. Favourite places are tested through the shared location
  and `previous` only; the feature itself is a product gap (below). A live replay is wanted.
- Cases live in the existing suites; no new dataset folder and no harness. The only grader
  code is `known_gap` → xfail in the retrieval test, mirroring the classifier test.
- The frozen graph keeps the fixture's rule: real venue names, invented acts; no real artist
  is named in a fixture. Club to Club is invented data at real Torino venues, since the live
  graph holds nothing of it.
- `embeddings.json` goes over 500 KB: excluded from `check-added-large-files` (precedent: the
  detect-secrets exclude on the same file, and the mp4 exception).
- 2026-10-18, after the runs: four cases that said "saturday" only incidentally
  (`the-conversation-place-beats-the-location`, `venue-day-hour-genre`, `follow-up-adds-a-day`,
  `festival-follow-up-adds-a-day`) were moved to thursday or friday, so each case tests the
  question in its name; the Saturday line got its own case,
  `a-saturday-is-a-day-not-the-weekend`, next to the Catalan and Italian ones that keep it.
  Labels were never changed to what the model answers.
- A case red in two runs with a right label gets `known_gap` and is xfailed; a case red in one
  run of three is variance and stays as it is (`artist-near-me`), unless the gap has a code
  side too (`artist-after-midnight-it`).
- The replay script resolves Aura's host over DNS-over-HTTPS and hands the driver a fixed
  resolver (the box's DNS flap, `docs/dev-box.md`); it lives in the session scratchpad only.

## Product gaps and fixes for the owner to order (not in this plan)

- **Usual places.** Nothing knows a user's home city or the places they usually search. A
  Bergamo user's "near me" stops at 50 km; only a named place reaches Torino or Girona.
  Candidate: a profile field (home city + usual places) in Supabase, sent like
  `UserLocation.city` (unused today, `agent/api.py:131`) and read by the classifier through
  `{location_note}`. Belongs with the open product questions in `launch-city.md`.
- **End hour.** No `start_before`; "before 9pm" cannot be expressed. A field + one executor
  clause + a prompt line, with its own classifier cases.
- **After midnight.** `start_after` under 18:00 has no night-end clause, so "00:00" is a
  no-op. A small executor rule.
- **Named festivals.** No festival field or node; the vector leg is the only path. Either a
  `festival` constraint matched on event name/description, or a Festival node from the
  sweeps; the vector cases say how far the embedding carries the name.
- **Resolver article.** "the Molotov" matches "Le Molotov" as exact but is not rewritten
  (one-line fix in `resolver._entity`: rewrite whenever the graph's spelling differs).
- **Saturday is a day.** The model names `this_weekend`/`next_weekend` for "saturday",
  "sabato", "dissabte" (4 cases, 3 of 3 probes). Code owns dates, so the steady fix is in
  code: a weekday word in the message beats a weekend name in `when`. A prompt example is
  the cheap first try.
- **A follow-up day keeps the previous window.** With dates in `previous`, "anything on
  thursday?" re-emits the week (5 of 8 runs); live, "and on friday?" and "saturday only" did
  the same. Same code fix as above: a day word in the message sets `when` whatever the
  model re-emitted.
- **An unknown artist name is dropped** (Fiume Lento near me 4 of 7, DJ Tramuntana 2 of 6).
  Prompt: a capitalised name next to "gigs", "toca", "suonano" or "near me" is an artist even
  when unknown; "DJ X" is a name, not a format.
- **A bare venue name is read as a city** ("all'Hiroshima", "the hiroshima", "OGR Torino",
  "Hiroshima or Blah Blah"). Fix in code, not prompt: when the resolver finds that `city` is
  not a graph city but matches a venue name, move it to `venue` (same `closest()` rungs).
- **"before an hour" is inverted** into `start_after`. Needs the end-hour field above; until
  then the prompt should at least leave `start_after` empty for "before/avant/prima/antes".
- **The previous place is re-emitted** next to a new venue or city (4 cases), so the resolver
  reports "no venue called X in <old city>". Fix in code: when a follow-up names a venue the
  graph holds in another city, drop the carried city (the resolver already knows both).
- **Venue + city fuzzed to another venue.** "OGR Torino" is not a graph name ("OGR"), and
  difflib at 0.8 matched "CPG Torino". `closest()` should strip the asked city's name before
  fuzzing, or require a higher ratio when the match differs in the first word.
- **A misspelled venue is dropped by the classifier** ("molotof marseille" → city only), so the
  resolver never sees it. Prompt: an unknown word next to a place is a venue, not noise.
- **A question about the found event** ("a che ora?", "and Papa Roach?") is read as a new
  filter or ignored. The pipeline has no "answer from the cards" path; the composer reads
  the cards, so a `question_about_results` moment that re-uses the last cards would do.
- **Ring note at the cap.** With fewer than five events the reply says "within 50 km" for
  nights 2 km away: report the farthest card's distance, not the cap.
- **Radius carries into a named city.** After "look further" (50 km), "and in Torino
  instead?" searched 50 km around Torino. A new city should reset the radius unless an
  "around" word is present.
- **Time-unknown midnight listings** count as "tonight" and as "after midnight" sets.
- **Data.** Two Druso venue nodes ("Druso", Bergamo and "DRUSO", Ranica) → `dedup.md`.
  "Auditori de Girona" is "Palau de Congressos de Girona" (alias). La Mirona is not in the
  graph (Girona's second batch). One real "C2C Festival 2026" row exists at Lingotto Fiere
  (2026-10-29, no time) and is reachable only when the model writes `genre: festival`.

## Owner's orders (2026-10-18, after reading Findings)

- A, B: a weekday is that day; a follow-up day is that day inside the previous window; a
  thin day suggests the weekend or further → `weekday-in-code.md`.
- Before an hour means before the start, never after → `start-before.md`.
- C, E, F: bare venue names, the re-emitted previous place and dropped unknown artists are
  fixed in code first; a clarifier agent gets all the data for doubts and rare cases →
  `name-clarifier.md`.
- D, G: a group-of-events entity with a kind and a name (festival, town celebration,
  convention, distributed festival...), and scenarios as a place finer than venues →
  `event-groups-and-scenarios.md`.
- User places: a main place, usual places and interests on the profile, used by the
  retriever → `user-places.md`.
- Confirmed the same day: steps retrieval (weekday-in-code, start-before, name-clarifier,
  user-places) and supply (event-groups-and-scenarios); order as listed; Scenario is the
  main place node with a kind, and an event group is a node that reads like an umbrella name.
