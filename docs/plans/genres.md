---
status: active
step: retrieval
next: owner answers step 7 (inferred genres, fixed list, backfill OK); formats in traces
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
      `agent/scripts/genre_tree.py build` matches every Genre slug to Wikidata and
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
        call (`extraction.add_formats`) labels each event's `format` and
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
      fit it inside a genre, even if it does not fit perfectly"). PROPOSED, waiting on
      the owner's three answers below.
  - Census 2026-11-06 (read only): 1,191 upcoming events, 724 (61%) with no genre, 699
    with none on their artists either. Most are named acts read from schema.org rows
    (Songkick, infoconcert: "Carl Craig", "Claudio Baglioni", "DJ Stingray") whose
    page states no style, so the extraction prompt ("only the fields you can identify")
    leaves genre out. Only 40 of the 724 carry a description worth reading.
  - 281 Genre nodes, 64 of them with Wikidata labels and NEAR; the 217 that sweeps
    added since ("folk-latin-balkan-electronic", "variete") are invisible to the
    close-genre widening of step 4.
  - a. After extraction, one small call (`add_genres`, like `add_formats`, so it
       cannot lose an event) for drafts with no genre: name, artists, venue,
       description, page URL. The model picks one or two from a fixed list, the
       closest fit even when loose, and may use what it knows of a named act.
       Left out only when nothing points anywhere. Stored with `genre_inferred: true`
       so a stated genre and a guessed one can be told apart.
  - b. The fixed list: the tree's clean slugs plus the ones it misses (house,
       tech-house, disco, drum-and-bass, metal, soul, hip-hop, chanson), about 45,
       each with labels and NEAR. A page's own compound slug is mapped onto it too.
  - c. Backfill the 724 with the same call, 30 a batch (about 25 calls, a few
       cents), through a script beside `genre_tree.py` (Aura write: owner OK first).
       Artists get their events' genres as in step 2; claimed artists are skipped.
  - d. Measure before the backfill: 60 random genre-less events, truth by hand where
       clear; the owner spot-checks 20. Then "jazz in Marseille", "techno in London"
       before and after.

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
