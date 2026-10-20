---
status: done
step: supply
next: none; the C2C page's next sweep should add its other nights to the group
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
      Owner, 2026-10-20: the search service marks a page as a festival with its nights;
      the promoter chat asks whether the event is single or part of a festival or a
      group of events. Then the PR for steps 1-3. Sub-steps:
  - [x] 3a. Writer. `update_event` takes `group` ({name, kind, aliases} to set or
        replace, null to clear), so an owner can fix it and the backfill has a door.
        A sweep that finds a night the graph already holds (the dedup probe's
        "duplicate") links the group when the event has none and no owner: it
        completes the record, never overwrites (decision below).
  - [x] 3b. Search extraction. A separate call after `add_formats`, like formats and
        for the same reason: two more fields in EXTRACTION_PROMPT cost Ink Club nights
        (2026-10-13). `add_groups(drafts, page_head, url)` sends the page's URL, its
        first ~1,500 characters (title and intro, where a festival names itself) and
        the numbered nights (name, venue, short description); it returns
        `{"groups": [{"name", "kind", "aliases", "members": [i...]}], "stages":
        [{"i", "stage"}]}`. Rules: a group only when the page names one (a festival
        page, "part of", the night's own name "Club to Club 2026 - ..."); the name
        without year or edition ("C2C Festival 2026" -> "Club to Club" only when the
        page says both, else "C2C Festival"); aliases only as the page writes them; a
        stage only as a stage word the page writes ("Sala Gialla", "Main Stage"). A
        venue agenda with no festival returns no group. Best effort: a failed call
        leaves the drafts as they were. Its own prompt version, `groups-v1`.
  - [x] 3c. Truth set for 3b (memory: extraction changes need truth measurement).
        Five saved pages under `services/search/evals/groups/`: the C2C programme,
        Temporada Alta (Girona), Oltre le Barre Fest (sPAZIO211), and two venue
        agendas with no festival (Ink Club, Druso). Truth read off each page by hand:
        the group, its kind, its members, its stages. Measured: invented groups on the
        agendas (must be 0), members right, year stripped, no invented alias or stage.
        Three runs each. Done 2026-10-20 (`evals/groups/`; the pages swapped for what
        could be fetched: Blah Blah for Ink Club, whose live calendar is stale). Result,
        3 runs over 5 pages: 111 nights ok, 1 invented ("Loud'n'Old" on a one-off Blah
        Blah night, 1 run of 3), 0 missed, no stage, no invented alias. C2C came back as
        "C2C Festival", alias C2C, every night; Oltre le Barre Fest named; the "C2C Warm
        Up" at Blah Blah left out of C2C; T!LT read as a series (allowed). The writer now
        matches a group by name or alias in its home and adds the page's name to the
        aliases, so "C2C Festival" joins a "Club to Club" the graph holds.
  - [x] 3d. Pusher. EXTRACTION_PROMPT and REFINE_PROMPT get `group: {name, kind}` "only
        when the text says the night is part of a festival, celebration, convention or
        series", and the existing rule "a detail stated once for the whole set belongs
        on every event" covers a line-up. The chat asks once, in its first reply of a
        conversation (round 0, no state needed): in the clarify message beside what is
        missing, or in the handoff sentence when nothing is ("is it a single night or
        part of a festival or a series? tell me its name"); a walk asks once at entry,
        for the whole set. The answer is re-extracted like any other detail. Prompt
        version v8. Done 2026-10-20. Live, 3 runs each: a Club to Club night came back
        with its group and no question; a plain jazz night with no group and the
        question in the first reply; a three-night "Oltre le Barre Fest" line-up kept
        its 3 nights, each in the group. A group the model writes as a bare string is
        read as its name, any other bad shape is dropped (`drafts.entry_to_draft`), so
        a bad group never costs the night. Seen in passing: an English text full of
        Italian street names gets an Italian reply (language detection, not this step).
  - [x] 3e. Form. A "Part of" line: the group's name (text) and its kind (a select of
        GROUP_KINDS), empty for a single night; through `translations.ts` in the five
        languages. The admin report shows the group on each draft. Done 2026-10-20:
        the kind select stays disabled until a name is typed, and an emptied name is no
        group. An owner's edit on the org page sends `group` only when touched; the card
        carries the name but not the kind, so the select shows "festival" until the
        owner picks.
  - [x] 3f. Backfill on Aura, owner's OK: read the three rows' uids (C2C at Lingotto,
        Temporada Alta, Oltre le Barre Fest), then one admin PATCH per row through the
        gateway with `{"group": {...}}`. Commands handed to the owner.
        Rows read 2026-10-20 (read only). It runs AFTER the release: production's
        pusher refuses `group` until this branch is deployed. Temporada Alta is filed
        `distributed_festival` (Girona and Salt), so its nights share one node.
        ```bash
        TOKEN=...   # an admin's Supabase access token, from the browser session
        patch() { curl -sS -X PATCH "https://laiive-gateway.fly.dev/api/events/$1"           -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json"           -d "{\"fields\": {\"group\": $2}}"; echo; }
        C2C='{"name": "Club to Club", "kind": "festival", "aliases": ["C2C", "C2C Festival"]}'
        OLB='{"name": "Oltre le Barre Fest", "kind": "festival"}'
        TA='{"name": "Temporada Alta", "kind": "distributed_festival", "aliases": ["Festival Temporada Alta"]}'
        patch 747b8abf-61c4-4911-b148-6a9dbd24e5af "$C2C"   # C2C row, Lingotto, 29 Oct
        patch c457f23f-75a6-4281-b0ac-35a75d448379 "$OLB"   # sPAZIO211, 22 Oct
        patch 7b268386-f022-4f36-b23c-c9dbb27097c0 "$OLB"   # sPAZIO211, 23 Oct
        patch 7297da5a-4f45-492b-971a-7f67835db0ea "$TA"    # Lídia Pujol, Girona, 25 Oct
        patch fd4a46bb-dee5-486e-834b-7658dbb1d360 "$TA"    # Momi Maiga, Salt, 8 Nov
        patch 41381772-552f-4ae4-bc62-cb222b6752d5 "$TA"    # Iván Ferreiro, Salt, 4 Dec
        ```
        Two more temporada-alta.com rows are past (Delíric 16 Oct, Anna Andreu 18 Oct)
        and left out. The temporada-alta.com rows all start at midnight with no time:
        given the invented dates found in 3c, their dates are worth a look first.
        Done 2026-10-20 with the owner's OK, before the release, through
        `agent/scripts/backfill_group.py` (the writer's `update_event`, run against
        Aura; no Supabase edit audit, so this line is the record). The three upcoming
        Temporada Alta dates checked against the festival's own listings first: 25 Oct,
        8 Nov and 4 Dec are right, only the hour is missing. Read back: Club to Club
        (IT:torino, aliases C2C and C2C Festival, 1 night), Oltre le Barre Fest
        (IT:torino, 2 nights), Temporada Alta (distributed, Girona and Salt, 3 nights).
        Production reads none of it until the release.
  - [x] 3g. Tests: writer update and duplicate-completion (fake session + graph tier),
        `add_groups` with a patched client, the pusher asking once and not twice, the
        form round trip; `make check`; then the PR. `make check` green 2026-10-20.
      Not in step 3: claiming a group (`owner_id` on EventGroup is written, nothing
      reads it), editing a stage from the form, a group's own page.
- [x] 4. Live: "Club to Club this year?", "programma del C2C", "festivals in Torino this
      month" answer from the group. Done 2026-10-20 on production (pusher, retriever and
      gateway deployed from `develop` for v0.13.0), read only:

      | ask | search | cards | reply |
      |---|---|---|---|
      | Club to Club this year? | group Club to Club | the one C2C row | names the festival in Torino |
      | programma del C2C a Torino? | city Torino, group Club to Club (alias) | the same row | Italian, "dal 29 ottobre" |
      | festivals in Torino this month | genre festival, the month | 2 Oltre le Barre + C2C + a format-festival night | names both festivals |
      | any Temporada Alta concerts? | group Temporada Alta | 3, Girona and Salt | "three concerts", both towns |
      | what's on at Oltre le Barre Fest? | group Oltre le Barre Fest | 2 | two nights, Thursday and Friday |

      Seen: the graph holds one C2C row, so "runs one night" is true of the graph and not
      of the festival (four nights); one run called Thursday-Friday "this weekend"; one
      reply named the venue, which the composer rules forbid. None blocks; the first is
      the next sweep's, the other two the composer's.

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
- 2026-10-20, owner (step 3 plan): a sweep's duplicate links the group when the night
  has none and no owner; the promoter chat asks single-or-festival once, in its first
  reply; the form shows the group's name and a kind select.
- 2026-10-20, found by 3c, NOT fixed (owner's call): extraction invents dates on a page
  whose text has none. Temporada Alta's programme carries no date at all, and four
  nights came back on consecutive days from tomorrow (21, 22, 24, 25 Oct), with
  "Temporada Alta" as the venue. `_dated` refuses such a page only when it is vouched;
  a page a search finds is read anyway, and sweeps write on their own since 2026-10-08.
  The one-line fix is to apply `_dated` to every page.
  Fixed 2026-10-20 (owner): every page is gated on its dates, vouched or not; the date
  pattern also reads "24 de octubre", "24 d'octubre", enero, abril and desembre, and the
  density is measured without inline base64 images. Measured on 24 live search hits
  (Barcelona, Girona, Torino): 10 read, 14 refused, of which 8 were ~150-character
  snippets and 6 news, index or home pages with 0-2 dates; no listing refused. The
  Temporada Alta programme page is refused from the saved extract.
- 2026-10-20, owner: Aura writes are in `.claude/settings.json` `permissions.ask`
  (agent.scripts, backfill, the Aura host, the production gateway), so each one asks.
- The clarifier is unchanged: a festival the graph holds is settled in code before it,
  and one it does not hold still comes back as `free_text`, which reaches the vector leg.
