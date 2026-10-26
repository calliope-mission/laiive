---
status: done
step: retrieval
next: none
---
# User places: a main place, usual places, interests

Owner, 2026-10-18: user places must be useful for the chat: a main one, then some often
searched places or interests. A user profile thing the retriever keeps in mind to improve
the responses.

## Today
- Nothing knows a user's home or usual places: `profiles` holds `display_name` and
  `ui_language`; the browser keeps one last GPS fix; `previous` is one turn deep. A Bergamo
  user's "near me" stops at 50 km, so Torino and Girona are out of reach unless named.
  `UserLocation.city` exists in the request and is never set or read.
- Cases: `near-me-from-bergamo-stops-at-the-cap` (retrieval); `named-city-beats-the-location`,
  `venue-after-a-two-city-search`, `switching-to-the-other-usual-city` (classifier).

## Design
- Profile (Supabase `profiles`): `home_place {name, lat, lng}`, `usual_places` (up to five,
  same shape), `interests` (genre slugs). Typed by the user on the account page first;
  later the chat may offer "save Torino as a usual place?" after a few searches there.
- Transport: the gateway, which already verifies the JWT, reads the profile once per request
  (cached a few minutes) and puts `profile` in the retriever body next to `location`. The
  retriever never calls Supabase on the chat path.
- Use in the retriever, code first and the model second:
  1. No place named and no live location: the home place runs instead of asking.
  2. A venue or artist with several candidates: home and usual places rank first (the
     candidate ranking of `name-clarifier.md`).
  3. Thin or empty answer: `alternatives()` counts the usual places ("nothing in Bergamo
     this weekend; 4 in Torino, 2 in Girona").
  4. Interests: the genre widening prefers them; the composer may suggest one.
  5. The classifier prompt's `{location_note}` gains "home: Bergamo; usual: Torino, Girona;
     likes: techno", so a bare "what's on tonight?" is read with them.
- Privacy: the places are the user's own typed data, never logged beyond what the request
  already carries, deleted with the account.

## Steps
- [x] 1. Migration `20261019000031_user_places.sql` (checked on a throwaway Postgres 16:
      an old row reads with empty defaults, six usual places and an 81-character home are
      refused, the update grant covers the three columns), the chat body field instead of a
      gateway read (decision below), the account page with its strings in en/es/it/ca/fr.
- [x] 2. Rules 1 and 3: the home place stands in for an unshared location
      (`Executor.home_location`, the pipeline), the usual places counted by name in
      `alternatives()`; five classifier cases with a `profile` field; two frozen-graph
      cases (the usual places counted off the fixture rows, the home place at the graph's
      own centre).
- [x] 3. Rules 2, 4 and 5: the user's towns read first for a bare venue name and first
      among the clarifier's candidates; liked genres counted; prompt v13 carries the
      profile in `{location_note}`. Live check from Bergamo (2026-10-20, read-only, Aura),
      table below.
- [x] 4. Owner: `npx supabase db push` before the merge. Live on 2026-10-20: the three
      columns resolve through PostgREST (checked read only before the v0.13.0 deploys). The SPA selects the new columns,
      so a deployed frontend without them fails the profile read for signed-in users
      (the language preference and the account page included).

## Live check, 2026-10-20 (Aura, read-only, profile: home Bergamo, usual Torino and Girona, likes techno and jazz)

| # | ask | what happened |
|---|---|---|
| 1 | no location: what's on tonight? → and this weekend? | no "where are you?": the home place stood in; a quiet Monday after midnight said so with 79 later; the weekend found 5 within 1 km of home |
| 2 | location shared: what's on tonight? | the shared position ran, not home; home and usual places counted (0 each, past midnight) |
| 3 | no location: techno this weekend → and next week? | 2 DJ nights near home; next week 0, and the reply called the "8 any genre" jazz because the user likes jazz. Fixed: the other liked genres are counted by name ("1 jazz (a genre they like)") |
| 4 | cosa c'è nelle mie città questo weekend? | three legs, Bergamo, Torino, Girona: 26 events |
| 5 | anything in my usual places next week? | two legs, Torino and Girona: 16 events |
| 6 | jazz in Bergamo this week | 4, with Dalmine and Sarnico named; 1 more counted in Torino |
| 7 | concerts in Torino this weekend | 12; the profile changed nothing, as it should |

## Decisions
- 2026-10-18, owner: a product feature, not a retriever workaround. Step: retrieval
  (confirmed by the owner the same day), fourth of the five plans from the eval findings.
- 2026-10-19, two changes to the design above, both for less machinery; the owner can
  reverse either, the retriever reads `profile` from the request body in both cases.
  1. Places are names, not coordinates: `home_place text`, `usual_places text[]` (five at
     most), `interests text[]` (ten). The retriever turns a name into a point the way
     "near Bergamo" already does (the graph's City centre first, Nominatim second, cached),
     so the account page needs no geocoder and a typed "Turin" still works.
  2. The chat sends the profile itself, in the body next to `location`: the SPA already
     holds the row (`useProfile`), so the gateway needs no Supabase read per turn and no
     cache that would serve a stale place for minutes right after the user saves one.
     It is client input like `previous`: the retriever validates and caps it. The
     conversation log carries it as it carries the location.
- 2026-10-19, the profile is context, never a filter: the model is told it (prompt v13),
  and code drops a profile place or liked genre the message did not ask for
  (`drop_unasked`). Live, "what's on tonight?" with home Bergamo came back as city Bergamo
  3 of 3 runs, once with genre techno; with a location shared from Torino that searches the
  wrong town. A place counts as asked when its first word is typed or the message says "my
  places" (`MY_PLACES_WORDS`, five languages).
- 2026-10-19, rule 4 is a count, not a widening: liked genres are counted beside the other
  ways out ("1 jazz (a genre they like)") instead of being mixed into the cards, so
  the reply can suggest them with a real number and the results stay what was asked.
- 2026-10-19, "le mie città" was first labelled two legs (the usual places) and corrected
  to three after the first live run: "my cities" are all the user's towns, home included.
  "My usual places" got its own case with two. The model reads both right 3 of 3.
- 2026-10-20, found by the full classifier run on v13: `follow-up-clears-the-hour` ("any
  time is fine" after "after 10pm") red 3 of 5, the model writing `start_after 00:00`; the
  replay of `name-clarifier` saw the same 00:00 on "and on friday?". Fixed in code, like the
  radius: with no clock time typed (`HOUR_WORDS`), hours that differ from the previous
  search are dropped and marked cleared (`typed_hours`); the sixteen hour cases green three
  runs in a row.
- 2026-10-20, from the live check, two fixes on the follow-up "and next week?" after
  "techno this weekend" (new case `a-liked-genre-asked-last-turn-is-kept`, green 3 of 3):
  `drop_unasked` keeps a place or liked genre the previous search asked for (it had
  dropped the carried techno, so the next rule compared legs without it); and
  `drop_repeated` drops a leg that repeats the previous search whole next to one that
  changed something. "Near me" does not make two searches different when the previous
  one had no place: it already ran around the user. Probe after both: one leg 4 of 4.
- 2026-10-20, the liked-genre count reads like the others ("1 jazz (a genre they like)"):
  with "in the genres they like (jazz)" the reply still pinned the any-genre count on
  jazz in 2 of 2 runs; after, it named the jazz count right in 4 of 4.
