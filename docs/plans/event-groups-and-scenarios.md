---
status: active
step: supply
next: step 3, the writing path (extraction, pusher, the first backfill on Aura with the owner's OK)
---
# Event groups (festivals, celebrations, conventions) and scenarios

Owner, 2026-10-18 (points D and G of `done/venue-artist-evals.md`): Club to Club is a
supra-entity above venues: a festival, a town celebration, a convention, a distributed
festival... It has a name, and many venues and scenarios take part. The graph must hold a
group of events with a kind and a name. Scenarios are an entity more accurate than venues:
a scenario can be tagged venue, public space, park...

## Today
- No group entity: "festival" is only `Event.format` and the venue type `festival_site`.
  "Club to Club" becomes a venue (unknown to the resolver) or vanishes; "C2C" stays in
  `query_text`. One real "C2C Festival 2026" row sits at Lingotto Fiere (2026-10-29, no
  time), reachable only when the model happens to write genre festival.
- Places are Venue nodes only; a park, a square or a stage inside a venue has no node.
- Cases (xfail): `festivals-as-a-format`, `a-named-festival`, `a-named-festival-acronym-it`,
  `festival-night-at-a-venue`. The frozen graph holds a three-night C2C cluster found by
  format and by vector.

## Design (for the owner's OK; Aura writes need it)
Graph:
- `(:EventGroup {uid, name, name_norm, kind, aliases, date_from, date_to, description,
  owner_id})`, kind one of `festival | town_celebration | convention |
  distributed_festival | season | other`; `(:Event)-[:PART_OF]->(:EventGroup)`;
  `(:EventGroup)-[:IN]->(:City)`, several for a distributed one. `PART_OF` is the dead
  relationship a test asserts today (`test_query_builder.py:117`); it comes back for this.
  Owner, 2026-10-18: the group reads like a tag or an umbrella name on the events, but it
  is a group of events, so it is a node, not a string on each event; the card shows its
  name as a tag.
- Owner, 2026-10-18: **Scenario is the main place node**, with a `kind` (venue, park,
  square, street, hall, stage, other). It puts order in the places: a public space is not a
  venue. Every event happens at a Scenario; the ones we hold today are all of kind venue.
  `(:Scenario {uid, name, name_norm, kind, address, location, ...})`,
  `(:Event)-[:HOSTED_AT]->(:Scenario)-[:LOCATED_IN]->(:City)`, the same shape Venue has now.
- Migration path (for the owner's OK at step 1): add the `Scenario` label and `kind: venue`
  to every Venue node and keep `Venue` as a second label while the code moves over
  (writer, retriever templates, cards, pins, `/venues`, ownership claims, the frozen
  graph), then drop the `Venue` label. Two labels for a while cost nothing and nothing
  breaks on the way; a one-shot rename would need every reader changed in one release.
  A stage inside a venue (C2C at Lingotto has several) is a Scenario of kind stage with
  `(:Scenario)-[:INSIDE]->(:Scenario)` to its building, when a page names it.
Reading:
- Classifier: a `group` field (a named festival, celebration, convention); resolver matches
  it against EventGroup names and aliases (C2C → Club to Club); executor filters `PART_OF`;
  "festivals in Torino" means groups of kind festival in Torino with their dates; the
  composer names the group and its span; `EventCard.group` with the TS mirror so the card
  shows it.
Writing:
- `write_event` takes `group {name, kind, aliases}` and the place kind. Extraction (search)
  reads a festival or programme page as one group with its nights; the pusher asks the
  promoter "part of a festival or a programme?". Backfill: the C2C row, Temporada Alta in
  Girona, Oltre le Barre Fest at sPAZIO211.
- Ownership: a group can be claimed like a venue (`owner_id`), later.

## Steps
- [x] 1. Migration design for the owner's OK (two labels, then drop Venue); the kinds; DDL
      in `setup_schema`, the writer, the frozen graph (the C2C cluster as a group, Lingotto
      with its stages). Done 2026-10-20, code only. Kinds: `normalize.GROUP_KINDS`,
      `PLACE_KINDS`. DDL: `scenario_uid`, `group_uid`, `group_key` (name_norm, home), three
      indexes. The writer still MERGEs on `Venue` and then sets `:Scenario` and `kind`, so it
      makes no duplicates before or after the migration. `EventDraft` takes `place_kind`,
      `stage` and `group {name, kind, aliases}` (TS mirror too). Frozen graph: the three C2C
      nights are one group; the Lingotto night is on "Sala Gialla" (one stage: a second one
      needs a fourth night, which would shift every Torino case list).
      **Aura migration, owner's OK** (from `services/retriever`):
      `uv run --no-sync python -m agent.scripts.setup_schema`, then in the Aura console
      `MATCH (v:Venue) WHERE NOT v:Scenario SET v:Scenario, v.kind = coalesce(v.kind, 'venue')`.
      Until it runs, old venues carry no `Scenario` label; nothing reads it yet.
      Owner ran it on 2026-10-20.
- [x] 2. Reading path: classifier field, resolver, executor, composer, card line; the four
      xfail cases turn green; frozen-graph cases by group name and by alias. Done
      2026-10-20. Classifier v14: a `group` field, carried on a refinement like the
      artist. Resolver: a group's name or alias becomes the graph's name ("C2C" ->
      "Club to Club"); a festival the model filed as a venue or an artist moves to
      `group`, a venue filed as a group moves back, and a name no group holds goes to
      `free_text` so the vector leg can still read it in descriptions. Executor: a
      `PART_OF` filter, "festival" as a format also takes the nights of a festival
      group, "any festival" in the thin-answer counts, `EventCard.group` (TS mirror),
      shown first on the card's tag line. Composer v5: it may name the festival and the
      span of its nights. Query builder v4: two short lines after the direction rule
      (places are matched as Venue, leave Scenario/INSIDE/AT_STAGE out; a festival is
      `PART_OF` an EventGroup). A longer list of arrows placed before the direction
      rule made qg_003 write `HOSTED_AT` backwards 3 runs of 3. Live: the four cases green
      3 of 3, the festival and venue cases 3 of 3, the whole classifier set 106 of 106.
- [ ] 3. Writing path: extraction and pusher; the first backfill on Aura (owner's OK).
- [ ] 4. Live: "Club to Club this year?", "programma del C2C", "festivals in Torino this
      month" answer from the group.

## Decisions
- 2026-10-18, owner: a group entity with kind and name; Scenario is the main place node,
  with a kind (venue, park, square...), because public spaces are not venues. Step: supply
  (confirmed), with the reading path in the same plan. Fifth of the five plans from the
  eval findings.
- 2026-10-20, owner: one EventGroup per name across the years, not one per edition. No
  `date_from`/`date_to` on the node: its dates are its nights' dates, read when asked, so
  nothing goes stale; "this year" is a date filter on the nights. Key: `name_norm` + `home`
  (`"<CC>:<city name_norm>"`), so two towns' Festa Major stay two groups; a
  `distributed_festival` has `home: ""`, so every city's night joins one node and adds an
  `IN` edge.
- 2026-10-20, owner: stages now, in step 1. A stage is `(:Scenario {kind: 'stage'})
  -[:INSIDE]->(building)`, keyed by its name inside the building. The night stays
  `HOSTED_AT` the building and gains `(:Event)-[:AT_STAGE]->(stage)`: every reader that
  walks `HOSTED_AT` to a Venue keeps finding it, and a stage never shows up as a venue.
- 2026-10-20: the embedding backfill sorts an event's artists. `collect()` order follows
  the query plan, and the new edges flipped "Vetro Nero, Lumen" in the frozen graph, so
  its frozen vector missed. Sorted, every frozen text matches again; no re-freeze needed.
- `venue_type` (club, bar, festival_site...) stays as the finer type of a kind-venue place.
- 2026-10-20: the classifier files a name as a group only when the message calls it one
  (festival, fest, festa, fira, programma...) or the model knows it as one. The first
  wording ("even after at, even unknown") sent "Hiroshima Mon Amour" and "molotof" to
  `group` in four venue cases. The resolver moves a venue back anyway, but the classifier
  set measures the model, so the prompt is the fix.
- 2026-10-20, found here, not fixed: the query-generation set is flaky on develop
  too. qg_002 (invents `datetime().plusDays(14)`) and qg_003 (`HOSTED_AT` backwards)
  failed 4 of 7 develop runs and 3 of 5 on this branch; every other case is green.
  Worth a line in `retrieval-accuracy.md` or `evals-and-monitoring.md` (owner's call).
- The clarifier is unchanged: a festival the graph holds is settled in code before it,
  and one it does not hold still comes back as `free_text`, which reaches the vector leg.
