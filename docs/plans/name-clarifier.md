---
status: todo
step: retrieval
next: third in the owner's order, after start-before; the resolver rules in code (step 1), the clarifier after
---
# Names in doubt: code first, a clarifier for the rare cases

Owner, 2026-10-18 (points C, E, F of `done/venue-artist-evals.md`): fix the bare venue
read as a city in code; for doubts and rare cases create a clarifier agent that gets all
the data and decides. In plain words, the two lines the owner asked about:
- E: after "concerts in Bergamo", the follow-up "and at Hiroshima Mon Amour?" keeps Bergamo
  and looks for that venue in Bergamo, so it finds nothing; after a Hiroshima search,
  "e a Bergamo?" keeps the venue. Fix: the venue named in the follow-up wins and its city
  comes from the graph, not from the previous turn.
- F: when a band's name is one the model has never seen (Fiume Lento, DJ Tramuntana), the
  model sometimes leaves `artist` empty, so the chat searches the place without the band
  and returns everything. Fix: the classifier keeps every name it cannot place, code checks
  it against the graph, the clarifier decides the rest.

## Today
- A bare venue name is a city: "all'Hiroshima", "the hiroshima", "Hiroshima or Blah Blah"
  go to `city`; the resolver asks Nominatim (Hiroshima, Japan) and the search is empty.
  "OGR Torino" lost the venue in one turn and was fuzzed to "CPG Torino" (difflib 0.8) in
  the next.
- The previous place is re-emitted next to the new one; a two-city search is re-emitted
  whole plus a third leg with a guessed city. The resolver then says "no venue called X in
  <old city>".
- Unknown artist names dropped in some runs (Fiume Lento near me 4 of 7, DJ Tramuntana
  2 of 6).
- "the Molotov" matches "Le Molotov" as exact through the article and is left as typed, so
  CONTAINS misses it. "molotof marseille" is dropped by the classifier before the resolver
  can fix it.
- Cases (xfail): `venue-with-an-elided-article-it`, `two-venues-one-message`,
  `venue-in-another-city-after-a-city-search`, `venue-after-a-two-city-search`,
  `follow-up-switches-city-drops-venue-it`, `switching-to-the-other-usual-city`,
  `artist-near-me`, `artist-es`; resolver xfail for "the Molotov".

## Design
Code first (the 2026-10-14 rule); the model only when code is still in doubt.
1. Venue vs city in the resolver: a `city` that is not a graph city and matches a venue
   name (the `closest()` rungs) moves to `venue`, and the venue's own city fills `city`.
   Checked before Nominatim, which today turns "Hiroshima" into Japan.
2. Articles and the city suffix: rewrite whenever the graph's spelling differs from the
   typed one, article included; strip the asked city's name from a venue ("OGR Torino" →
   "OGR") before matching; a difflib match that changes the first word needs 0.9, not 0.8.
3. Follow-up place: a venue named in a follow-up wins, its city comes from the graph and the
   carried city goes (`merge_previous` plus the resolver). A city named in a follow-up drops
   a carried venue the graph does not hold in that city.
4. Unknown names: the prompt keeps every capitalised name it cannot place in `unplaced`;
   code checks each against artists and venues and fills the field on a hit. "DJ X" is a
   name, not a format.
5. Clarifier (owner, 2026-10-18): one small model call, only when code still has doubts:
   several candidates at the same rung, a name that is both an artist and a venue, a
   capitalised word matching nothing, a `city` unknown to the graph and to Nominatim as a
   city. It gets the message, the history, the classification and the candidate names with
   their kinds and cities, and returns the corrected fields plus a one-line note for the
   composer ("I read X as the venue in Torino"). Code applies it like the resolver's notes.
   Model: the classifier's (mini). Measured by its own dataset (the doubtful cases above)
   before it ships; traced as a stage like the others.
- Rejected: asking the user on every doubt (one more turn for what the graph can answer);
  a clarifier on every turn (cost and latency for the 90% code already resolves).

## Steps
- [ ] 1. Resolver rules 1 and 2 with tests in `test_resolver_cases.py` (the xfail turns green).
- [ ] 2. Follow-up place rule 3; the four classifier cases green three runs in a row.
- [ ] 3. Unknown names, rule 4: prompt v11 field and the code check; `artist-near-me`,
      `artist-es`.
- [ ] 4. Clarifier: `agent/clarifier.py`, dataset `evals/datasets/clarifier/`, wired after
      the resolver only on doubt, a pipeline stage span.
- [ ] 5. The 15 replay conversations again; counts into this plan.

## Decisions
- 2026-10-18, owner: revises the 2026-10-14 decision ("names are checked in code, never
  by an extra model call"). Code stays first; a model call is allowed for doubts and rare
  cases, with all the data in front of it. CLAUDE.md Decisions get the line when it ships.
- Step: retrieval (confirmed by the owner, 2026-10-18), third of the five plans from the
  eval findings.
