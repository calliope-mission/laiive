---
status: todo
step: supply
next: owner confirms the step and the order; then the graph model (step 1) for the owner's OK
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
- `(:Scenario {uid, name, name_norm, kind})`, kind one of `venue | stage | public_space |
  park | square | street | hall | other`; `(:Event)-[:ON]->(:Scenario)`;
  `(:Scenario)-[:AT]->(:Venue)` when it is inside one, else `(:Scenario)-[:LOCATED_IN]->
  (:City)` with its own pin. Venue stays the place people name; a scenario is where the
  stage is.
- Tradeoff to decide: two place levels in every query (and in cards, pins, ownership
  claims) against one honest node for a park concert that today needs a fake Venue. The
  lighter alternative: `Venue.kind` (venue, public_space, park, square...) and no Scenario
  node; a stage inside a venue stays a name on the event. Recommendation: start with
  `Venue.kind` plus the group entity; add Scenario when a real page needs a stage inside a
  venue (C2C at Lingotto has several).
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
- [ ] 1. Owner picks the place model (Scenario node or `Venue.kind`) and the kinds; DDL in
      `setup_schema`, the writer, the frozen graph (the C2C cluster as a group).
- [ ] 2. Reading path: classifier field, resolver, executor, composer, card line; the four
      xfail cases turn green; frozen-graph cases by group name and by alias.
- [ ] 3. Writing path: extraction and pusher; the first backfill on Aura (owner's OK).
- [ ] 4. Live: "Club to Club this year?", "programma del C2C", "festivals in Torino this
      month" answer from the group.

## Decisions
- 2026-10-18, owner: a group entity with kind and name; scenarios as a finer place than
  venues. Step proposed: supply (the entity has to be extracted and written), with the
  reading path in the same plan.
