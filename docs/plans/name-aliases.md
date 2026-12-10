---
status: blocked
step: retrieval
next: owner adds venue aliases through PATCH /api/venues/{uid}; dedup on write by alias (step 5) when a twin venue shows up
---
# Many names for one place or festival

Owner (2026-10-26): "girona fires, fires de girona, fires de sant narcis, festes de sant
narcis, festes de girona, barraques de girona are the same group, they are synonyms. The
retriever has to count on how people call the group of events, also how they call the
venues (BAU BAU ARENA aka BAU)."

## What the code said
- Festival groups already carry `aliases` (plans/done/event-groups-and-scenarios.md); the
  resolver reads name and aliases. The Fires group had none, so every other name missed
  (girona-sweep.md step 11). Adding a name with the name unchanged was "Nothing changed"
  (fixed, PR #228). The Fires names are on the group since 2026-10-26: Barraques, Barraques
  de Girona, Festes de Girona, Festes de Sant Narcís, Fires de Sant Narcís, Girona Fires.
- Venues have one `name`. The resolver matches it exact, contains, squeezed or by spelling
  (`closest`), and the executor filters `v.name_norm CONTAINS`. A nickname that is not a
  substring ("Palabau" for a Bau Bau Arena) is "no venue called ... is known".
- Word order is not handled: "girona fires" does not reach "Fires de Girona", so every order
  would have to be stored as an alias.

## Steps
- [x] 1. Venue aliases, stored and editable. `aliases` (as typed) and `aliases_norm` (the
      match key, `norm`) on the Venue node; `update_venue` takes `aliases` (a list of
      strings replaces the list, null clears) through the same `PATCH /api/venues/{uid}`
      the address uses. No new route, no UI: the owner's curl is the editor for now.
- [x] 2. The resolver reads venue aliases as names: `_venue_rows` returns an extra row per
      alias, so a nickname is found by every rung `closest` has; the typed nickname stays in
      the search field.
- [x] 3. The executor matches a nickname: `v.name_norm CONTAINS $venue_norm OR $venue_norm
      IN coalesce(v.aliases_norm, [])`, and the admin venue search finds a venue by its
      nickname too.
- [x] 4. A word-set rung in `closest`, after "squeezed" and before the spelling match: every
      real word of the ask (three letters or more, no article or "de/i/of") is a word of the
      name or alias. "girona fires" reaches "Fires de Girona", "festes sant narcis" reaches
      "Festes de Sant Narcís". Only for asks of two words or more; one word is already
      "contains".
- [ ] 5. Later, when a sweep writes a twin: `write_event` adopts a venue by alias in the same
      city (the group clause's lookup, for venues) and the dedup probes read the alias too.
      Not now: no twin has been seen; the owner's venue edit (move the night) covers one.

## Decisions
- The resolver keeps the typed nickname in `venue` rather than rewriting it to the venue's
  name: the executor reads aliases, and the reply then names the place as the user did.
  The card shows the venue's name.
- `aliases_norm` is stored beside `aliases` because Cypher has no `norm`: `toLower` keeps
  accents, and the project's identity key strips them. The group clause compares `toLower`
  (`_GROUP_CLAUSE`), so a sweep's "Fires de Sant Narcis" without the accent would not
  find the alias "Fires de Sant Narcís"; left as is, noted here.
- Aliases stay per city: "Barraques" in Girona is not "Barraques" in Banyoles. Groups have
  a home, venues their LOCATED_IN city, and the resolver reads a city's venues when the
  ask names one.
