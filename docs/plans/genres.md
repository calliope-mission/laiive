---
status: active
step: retrieval
next: step 3, the Wikidata genre subset and NEAR edges (Aura write, owner's OK)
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
- [ ] 3. Import the Wikidata genre subset; build `NEAR` edges from tree distance
      plus embeddings, a check that dj/electronic and
      rock/punk come out close.
- [ ] 4. Retrieval: widen to close genres when few results, with a note.
- [x] 5. Census: see above.
