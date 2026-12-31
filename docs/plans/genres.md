---
status: blocked
step: retrieval
next: owner checks formats and genres in the next sweep traces
---
# Genres on cards, on artists, and close genres

Owner, 2026-10-10: cards must show the genre; artists carry genre labels; a
similarity between genres lets the chat offer genres close to what was asked.

## Today
- Cards show no genre, so a mixed "jazz and rock" list cannot be told apart.
- `laiive_shared.normalize` has `GENRE_ALIASES` (spellings) and `genre_family`
  (a coarse family). Nothing ranks how close two genres are.
- "DJ sets in Bergamo" found nothing: unclear if those events are missing or
  tagged under another genre ("electronic", "house").

## Design (owner approved the closeness and claim rules, 2026-10-10)
- Similarity: embed each genre slug once (the embeddings model is already in use),
  store `(:Genre)-[:NEAR {score}]->(:Genre)` for the top few neighbours. Same family
  gets a floor. A small hand list overrides obvious misses (dj → electronic).
- Search: an exact genre first; when it finds fewer than 5, add the NEAR genres and
  say so in the notes ("no rock; here is punk and alternative").
- Artists: `(:Artist)-[:PLAYS]->(:Genre)`, filled from their events' genres, so a
  new event by a known artist gets a genre even when the page gave none.
- Owner, 2026-10-10: a claimed artist's genres are set only by the artist's
  manager or whoever is responsible for it; the job never overwrites them.
  Unclaimed artists get genres from their events.
- Owner, 2026-10-10: use a genre tree from the internet if useful. Pick: Wikidata
  music genres (`subclass of`, P279). Public domain (CC0), labels in en/es/it/ca,
  and IDs that link to MusicBrainz and Discogs. Rejected: MusicBrainz genres, whose
  genre data is non-commercial; FMA (161 genres, too coarse). Ceiling: Wikidata
  has several parents per genre and some loops, so we keep only the genres in our
  graph plus their parents, and break loops.
- Closeness = distance in that tree, adjusted by the genre-name embeddings.

## Census (2026-10-13, read only)
- 341 events: 144 (42%) have no genre; 126 have none on their artists either.
- 233 artists: 84 have no genre; 8 are claimed (`owner_id`).
- 64 genres, with noise: compound slugs ("garage-blues-surf-rock-n-roll"),
  non-genres ("workshop", "party", "comedy", "various"). 8 have no event.
- "rock in Torino" finds 0 events; Bergamo shows a genre on 32 of 50 cards.

## Steps
- [x] 1. Protocol: `EventCard.genres` (TS mirror); the card shows up to two after
      the artists, as words ("indie rock") until step 3 brings translated labels.
      An event with no genre borrows its artists'. The reply gets them too.
- [x] 2. Artist genres from their events: the writer already linked each artist to
      its event's genre. Now it skips an artist someone else owns. Owners already
      edit `genres` (`update_artist`). No backfill job needed: past events already
      tagged their artists.
- [x] 3. Wikidata genres on the graph (2026-10-13, owner OK'd the write):
      `agent/scripts/ops/genre_tree.py build` matches every Genre slug to Wikidata and
      scores pairs into `genre_tree.json` (committed, reviewable); `write` puts
      `wikidata`, `label_en/es/it/ca` and `NEAR {score}` on the existing Genre nodes
      (64 genres, 160 edges). dj → techno 0.84, jazz → blues 0.68, punk → rock 0.67.
- [x] 4. Retrieval (2026-10-13): a template or "near me" search with a genre that
      finds fewer than 5 runs once more with the genre's NEAR slugs added
      (`Constraints.near_genres`, executor only), keeps it only if it finds more,
      and tells the composer which genres were added. Live: "techno in Bergamo"
      (0 techno) now answers with the 3 DJ nights. "rock in Torino" stays 0: no
      close genre there either. Ceiling: the NEAR lookup is by exact slug, so
      "punk" (the graph holds "punk-rock") does not widen.
- [x] 5. Census: see above.
- [ ] 6. Event formats (owner, 2026-10-13): workshop, party, festival, tribute,
      musical brunch describe the event, not its genre. Extraction reads them from
      the event name or the first lines of the description into their own field;
      the owner checks them in the traces. Then they stop being genre tags.
  - [x] Fixed list `normalize.EVENT_FORMATS` (owner picked a list over free words):
        concert, dj-set, festival, party, workshop, tribute, jam-session, open-mic,
        brunch, theatre, other. After a sweep extracts a page, one more small
        call (`page_reader.add_formats`) labels each event's `format` and
        `format_words` (the page's own words) from its name and description; the
        writer stores both. workshop, party, tribute, festival, brunch are no
        longer genres (`NON_GENRES`).
        Measured 2026-10-13 on Ink Club (evals/inkclub_dates/live_page.py):
        asked inside the extraction prompt, the model kept 10 of 12 music nights
        in four runs (11-12 without), so the format is its own call; with it,
        12 of 12, no wrong dates. On the page, formats read right except one
        genre filed as "other" ("acidtechno").
  - [x] Card line 3 (owner): "tribute - rock · place · date". concert and other
        are not printed. "tribute bands" asked as a genre filters on the format.
  - [x] Follow-up eval for new wording (owner): `census` lists the format words
        filed as "other"; a wording that keeps coming back joins the list.
  - [ ] Owner checks formats in the traces of the next sweeps.
  - [ ] Promoter chat (pusher) extraction does not ask for a format yet: add it
        the same way, with its own measurement.
  - [x] Old genre tags moved to `e.format` (owner ran it, 2026-10-13): 11 events
        (tribute 9, workshop 1, party 1), 15 HAS_GENRE edges removed from events
        and artists. The empty Genre nodes stay; nothing links to them.

- [ ] 7. Every event gets a genre (owner, 2026-11-06: "there must be a semantic link to
      fit it inside a genre, even if it does not fit perfectly"). Owner's answers, same
      day: guess, but only on a strong link; a fixed list in groups for the map colours,
      free words on the card; write the existing events.
  - Census 2026-11-06 (read only): 1,191 upcoming events, 724 (61%) with no genre, 699
    with none on their artists either. Most are named acts read from schema.org rows
    (Songkick, infoconcert: "Carl Craig", "Claudio Baglioni", "DJ Stingray") whose
    page states no style, so the extraction prompt ("only the fields you can identify")
    leaves genre out. Only 40 of the 724 carry a description worth reading.
  - 281 Genre nodes, 64 of them with Wikidata labels and NEAR; the 217 that sweeps
    added since ("folk-latin-balkan-electronic", "variete") are invisible to the
    close-genre widening of step 4.
  - [x] a. `laiive_shared.genres.guess_genres`: free words ("italian pop"), kept only
       when the model says "high" with a reason, "known act: ..." or "stated: ...";
       a venue alone or a vague word is never high. The search sweep calls it after
       the formats (`page_reader.add_genres`) for drafts the page left without one.
  - [x] b. The groups are the frontend's eight colour families (`lib/genreFamily.ts`,
       slug table then word match), already there: nothing to build. The card shows
       the free words.
  - [x] Measured (60 random genre-less events, read only): gpt-4o-mini sure of 21, two
       "christmas"; gpt-4o sure of 37, 36 right by hand (the miss: two soloists at
       the Opéra filed "opera", from the venue). gpt-4o is used.
  - [x] c. Backfill (owner OK): `agent.scripts.ops.backfill_genres`, dry run then
       `--write`, through `update_event`. 724 without a genre: 369 written in two runs
       (a DNS flap failed 180 reads of the first, nothing half-written). Now 355 of
       1,191 upcoming (30%) have none; electronic 34 -> 87, jazz 36 -> 61, techno
       10 -> 18. The rest are acts the model does not know (local bands, small
       Marseille listings); a few known ones were missed (Feu! Chatterton).
  - [x] Owner spot-checked 20 written genres (2026-11-06): 17 right, 3 imprecise.
       Fixed through `update_event`: El Último Tributo spanish-pop -> spanish-rock (a
       tribute to El Último de la Fila), Nitin Sawhney electronic -> world-fusion, Anna
       von Hausswolff experimental -> art-pop. The prompt now asks for the act's
       best-known, most specific style and a tribute's covered act's style. Same 60
       plus the three: sure of 34 (37 before), none newly wrong, the tribute right,
       NERO dubstep, The Field minimal techno, Feu! Chatterton now chanson.
  - [x] Search container rebuilt from develop (2026-11-06): sweeps now guess.
  - Not done: no `genre_inferred` mark (the edit path has no such field; add it with
    the writer if guessed and stated genres must be told apart). The backfill sets
    the event's genre, not its artists'.
  - [x] `genre_tree build` + `write` re-run (owner, 2026-11-06): 322 genres, 303
    matched to Wikidata, 3,697 NEAR (160 before). The jump is the sweeps' compound
    slugs ("house-tech-house-techno"): one sharing a Wikidata id with another is the
    same genre and links at 1.0, outside the per-genre cap. Known wrong pair:
    metalcore -> "hard-dance-hard-techno-hardcore-makina" 0.80 (Wikidata's
    "hardcore" is both punk and techno); it only widens a search under 5 results.
    No NEAR yet for fado, k-pop, singer-songwriter's neighbours beyond acoustic.
- [ ] 8. The backfill writes what was reviewed (audit of 2026-12-30).
  - Today `backfill_genres.py` asks the model again on `--write` (`:52-63`), so what it writes is
    not what the dry run showed. It also passes no embedder: `update_event` empties the night's
    vector (`neo4j_writer.py:859-880`), and the search by meaning misses it until the weekly
    backfill.
  - Do: the dry run saves its rows to a file the owner can edit; `--write <file>` applies those rows
    and asks no model, with an embedder.
  - Tests: a row changed in the file is what gets written; a row taken out is left alone; a written
    event has a vector.

## Decisions (step 7)
- Owner, 2026-11-06: musicals, musical theatre, operetta, music shows and jam sessions
  count as concerts. Measured that day on the Donizetti, ChorusLife, Daste and BoPo
  pages: the extraction prompt already keeps them (Ghost, La danza delle libellule,
  Belle e la Bestia); they were left out at hand review. A prompt line saying so
  changed none of the rows, so it was not kept. Talks about music at a concert hall
  ("MUSICA 109. LEZIONI", "PARLA GAVAZZENI") are kept by the prompt too; not fixed.

## Decisions (step 3)
- Closeness = half tree, half name embedding. Tree: 1.0 parent/child, 0.7 a shared
  parent with ≤25 children or a hand pair, 0.3 a shared bucket ("popular music").
  Names are embedded as "<name> (music genre)": bare names put techno nearer jazz
  than house. Keep scores ≥ 0.5, the top 5 per genre plus same-genre spellings.
- Wikidata's tree is flat at the top (rock, jazz, hip-hop all hang off "popular
  music") and files punk rock under "punk music" only, so 6 pairs are hand-added
  (`CLOSE_PAIRS`). Hand fixes for wrong matches live in `OVERRIDES`.
- NEAR links the graph's own Genre nodes, compound slugs included; no new nodes.
  A slug a sweep adds later has no labels or NEAR until `build` + `write` re-run.
- Not genres, so no Wikidata id and no NEAR: workshop, party, tribute, comedy,
  percusion, various, punjabi (no Wikidata match).
