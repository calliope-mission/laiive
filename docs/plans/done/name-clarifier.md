---
status: done
step: retrieval
next: none; user-places is next in the owner's order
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
- [x] 1. Resolver rules 1 and 2 with tests in `test_resolver_cases.py` (the xfail turns green).
- [x] 2. Follow-up place rule 3 (`drop_repeated` in `classifier.py`); the four classifier
      cases green three runs in a row (2026-10-19), their `known_gap` gone.
- [x] 3. Unknown names, rule 4: prompt v12 (an unknown name is still an artist or a venue,
      never dropped) and the resolver's kind swap; `artist-near-me`, `artist-es` and
      `artist-after-midnight-it` green three runs in a row (2026-10-19), gaps gone; the new
      `misspelled-venue-next-to-a-city` green from the start.
- [x] 4. Clarifier: `agent/clarifier.py` (prompt v1), dataset `evals/datasets/clarifier/`
      (8 cases, green three live runs in a row on 2026-10-19), wired after the resolver
      only on doubt as the `clarify` stage; in `make evals`. CLAUDE.md Decisions revised.
- [x] 5. The 15 replay conversations again (2026-10-19, read-only, Aura, user in Bergamo);
      counts below.

## Replay, 2026-10-19 (same script and conversations as 2026-10-18)

First turns right: 13 of 15 (9 on 2026-10-18); the two wrong are data and the festival
line. Follow-ups right: 9 of 15 (6 before). One fix came out of the replay itself.

| # | conversation | 2026-10-18 | 2026-10-19 |
|---|---|---|---|
| 1 | Druso next week → and on friday? → only after 11pm → any others? | friday kept the week + a second leg with `start_after 00:00` | 1 of 3 runs right (the Friday inside the week, 1 card); 2 of 3 the model adds `start_after 00:00` and the same leg twice (now deduped), so the time-unknown night is left out. Model variance on a hour the user never typed: a line for later (an hour not typed in a refinement could be dropped, as `numbered_radius` drops a radius). |
| 2 | Hiroshima Mon Amour next weekend → and at sPAZIO211? → saturday only | "saturday only" dropped the venue, kept the weekend | all three right: 0, then 2 at sPAZIO211 (the model's "Turin" read as Torino), then the one Saturday night. |
| 3 | quando suonano i Lemonheads? → a che ora? | the question became a tonight search | unchanged (a question about the found event; not this plan). |
| 4 | the Molotov after 10pm next week → any time is fine → d'autres ? | right | right. |
| 5 | l'Auditori de Girona → i dissabte? | "no venue called" (alias of Palau de Congressos) | unchanged; the clarifier saw the doubt and said unknown rather than taking a different name. Data: a venue alias. |
| 6 | ChorusLife Arena in November → and Papa Roach? | the artist not filed | unchanged (not this plan). |
| 7 | Club to Club this year? → programma del C2C a Torino → festivals in Torino this month | empty, then `genre: festival` by luck (2), then right (2) | the clarifier moves "Club to Club" to `free_text`; the vector leg answers 3 Marseille club nights (no city, semantic noise); "C2C" in Torino 0; turn 3 carries the `free_text` and finds 0. The festival line is `event-groups-and-scenarios.md`; until then a named festival has only the vector leg. |
| 8 | near me tonight → look further → and in Torino instead? | right, right, the 50 km carried into Torino | a quiet Monday night (0 within 50 km, honest); the carried radius line unchanged (not this plan). |
| 9 | jazz at OGR Torino on tuesday → before 9pm? | venue dropped; then "CPG Torino" and `start_after 00:00` | right: venue "OGR" (the city stripped, note given), 1 card; "before 9pm" → `start_before 21:00`, 0 with the time-unknown note. |
| 10-11 | Uri Caine in Girona? · Els Pets concert? | right | right. |
| 12 | molotof marseille next week | the venue dropped, 50 cards | venue "Le Molotov" (prompt v12 keeps the word, the resolver spells it), 4 cards. |
| 13 | spazio 211 torino | right | right. |
| 14 | the hiroshima tonight | `city: Hiroshima`, 0 cards | the venue is read, but the model filed it as an artist near me and the ring ran 50 km around Bergamo: fixed the same day (a venue the resolver finds is never near me), re-run right. |
| 15 | techno in Torino or Girona next weekend → and at La Mirona? | the follow-up re-emitted both legs plus a guessed city | one leg, venue La Mirona, no city. |

## Decisions
- 2026-10-18, owner: revises the 2026-10-14 decision ("names are checked in code, never
  by an extra model call"). Code stays first; a model call is allowed for doubts and rare
  cases, with all the data in front of it. CLAUDE.md Decisions get the line when it ships.
- Step: retrieval (confirmed by the owner, 2026-10-18), third of the five plans from the
  eval findings.
- 2026-10-19, rule 1: a city that is not a graph city and sits inside a venue name (the
  exact, contains and squeezed rungs) is that venue before Nominatim is asked; a fuzzy
  (difflib) hit counts only when Nominatim knows no place of that name, the same guard the
  cities have (Lecco is not Lecce). The venue's city is NOT written into `city`: the graph
  holds some venues twice under two towns (Druso in Bergamo and in Ranica, `dedup.md`),
  and a scoped search would miss half; the note names the city for the reply instead.
- 2026-10-19, rule 2: a field is rewritten whenever the executor's `name_norm CONTAINS`
  would miss the typed form (the article included); the asked city's name is stripped
  from a venue only after the typed form misses; a difflib hit whose first words are not
  themselves close (ratio under 0.8) needs 0.9 as a whole, which refuses "cpg torino" for
  "ogr torino" and keeps "molotof" for "molotov".
- 2026-10-19, rule 3 (`drop_repeated`, before `merge_previous`): a place is "repeated"
  when the previous search had it and the user did not type its first word this turn;
  comparing whole legs failed live because the model re-emits "this_weekend" and the
  dates resolve from today. A leg with only repeated places goes when another leg has a
  new one, unless the message says also/anche/también/aussi/també; inside a leg the
  repeated places go next to a new one (near_me and country_code included).
- 2026-10-19, rule 4: the `unplaced` field was built and dropped the same day. Live on
  v12 with it, the model moved names it used to file as the artist into the bucket:
  `artist-anywhere-it` ("quando suonano i Fiume Lento?") red 2 of 3, a probe of "any
  Fiume Lento gigs near me?" unplaced 3 of 3. Without the field and with the rule "an
  unknown name is still an artist or a venue, never dropped; in doubt the artist", the
  eight name cases are green 3 of 3. The resolver swaps the kind when the graph holds the
  name under the other one; a name under neither kind keeps its note ("no artist called X
  is known") and is the clarifier's doubt.
- 2026-10-19, prompt v12 also closed `two-venues-one-message` ("Hiroshima or Blah Blah",
  green 4 runs: the full set plus three): "a name after at/al/au/chez is a venue even when
  you have never heard of it". `venue-with-an-elided-article-it` stays red in the
  classifier set (the model files "all'Hiroshima" as the city); the pipeline is right
  through the resolver's rule 1, which that set never runs. Full set on v12: 96 green, 5
  known gaps, 2 XPASS, no red.
- 2026-10-19, the clarifier: the resolver records a doubt on the sub-query
  (`Constraints.doubts`, set by code only, never carried) at three points: a name the
  graph holds as both an act and a venue, a name it holds under neither (the "no venue
  called X" note travels with the doubt), a city the graph and Nominatim both miss.
  Candidates are the nearest names of each kind at difflib 0.6 (three per kind, with the
  town). One mini call per doubt; a decision is applied only when its name is one of the
  candidates and `resolver.same_name()` holds (a shorter or longer form of the same first
  word, or a near-exact spelling): live on prompt v1 the model took "Vetro Nero" for
  "Velluto Nero" 3 of 3 with one candidate in front of it, so the line is code. The second
  red (the filed kind kept for "when does Forge play next?", 3 of 3) closed with the prompt
  line "the field it was filed under is a guess; read the sentence". A settled doubt swaps
  the resolver's note for the line saying how the name was read; a failed call keeps the
  resolver's reading. Several candidates at one rung were left out: the executor's
  CONTAINS already answers the contains rung with every match, and difflib ranks the rest.
