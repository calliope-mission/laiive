---
status: todo
step: launch
next: owner confirms the step; then the profile fields and the Supabase migration (owner runs it)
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
- [ ] 1. Migration (owner runs `supabase db push`), gateway read and body field, account
      page in the frontend (strings in en/es/it/ca/fr through `translations.ts`).
- [ ] 2. Retriever rules 1 and 3; classifier cases with a `profile` field; a frozen-graph
      case for the counted usual places.
- [ ] 3. Rules 2, 4 and 5; live check from Bergamo with Torino and Girona as usual places.

## Decisions
- 2026-10-18, owner: a product feature, not a retriever workaround. Step proposed: launch
  (the open product questions of `launch-city.md`); ownership (profiles) is the other fit.
