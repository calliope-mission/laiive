---
status: blocked
step: supply
next: owner reviews services/pusher/evals/dedup_review.csv
---
# Dedup (pro settings phase 4)

## Steps
- [x] The town is part of the key (2026-12-27, from the repository audit). The writer, an
      edit and the sweep's probe matched name, day and hall name only, so a promoter
      publishing "Concerto di Capodanno" at the Teatro Sociale of one town took over the
      listing of another town's Teatro Sociale. `same_town` compares the two names, and
      the geocoder's name for each when they differ (Turin, Torino). The cost: a hall
      listed under the next town's name no longer matches by itself. In a sweep the
      "similar" mark can still catch it; a promoter's publish makes a second listing.
- [ ] Owner fills `verdict` + `should_instead` for the 52 cases in
      `services/pusher/evals/dedup_review.csv`.
- [ ] Convert to `datasets/dedup/test_cases.json`, the acceptance suite.
- [ ] Fix adoption through chat: nameless drafts get derived names, so the exact
      `name_norm` key misses.
- [ ] Venues too (owner, 2026-10-10): "Chorus Life Arena" and "ChorusLife Arena" are
      two venue nodes, so each spelling finds half the events. The `name_norm` key keeps
      spaces; compare without them, and merge the pair (Aura write, owner's OK).
- [ ] Madrid's halls before `madrid-weekly` writes on its own (2026-12-23,
      `done/madrid-sweep.md`): the graph holds 138 Madrid halls under one name each, written
      by hand. Songkick, which the weekly sweep reads, says "Cafe Berlin - Old Location" for
      Café Berlín, "Ochoymedio - Old Location" and "Sala But Madrid" for Sala But, "Mon Madrid"
      for Sala Mon Live, "Bassmnt Club" for The Bassement. Auto-written, each is a twin hall,
      and a night under another wording of its name is a twin night.
- [ ] Events seen twice in the 2026-10-10 replay (same show, two uids): a Francesco
      Motta concert, Niklas Jahn, a Fabrizio De André tribute. Add them to the review set.

From the audit of 2026-12-30 (`agentic-architecture.md`):

- [ ] One comparison of names for the five rules. Five places decide "the same night": the
      writer (`neo4j_writer.py:250-288`), the sweep's probe
      (`services/search/agent/graph.py:76-124`), the pipeline's key (`pipeline/extract.py:758-764`)
      and the deeper search's `merge.py:180-194` and `review.py:277-294`. They share only the code
      that compares two names; each stays as strict as it is (see Decisions). Test: one table of
      name pairs, read by all five.
- [ ] Weekly parties are held back. "Similar" looks at meaning alone, not at the day or the town
      (`services/search/agent/graph.py:127-154`), so each later night of a party that repeats is
      "similar" to the first: 20 of the 25 real nights among 68 such rows (`scheduler.md`). A row
      is similar only to a night of the same day in the same town. The report shows the night it
      matched and where: today it shows neither (`AdminReport.tsx:126-128`). Test: the second
      Friday of a party is new; the same night under another wording is similar.
- [ ] A hidden night swallows a publish. A night with the status `cancelled` still counts as the
      same night. A promoter who publishes it takes it over, reads that it is published, and the
      chat never shows it: a take-over keeps the status on purpose (`neo4j_writer.py:573-575`).
      The double nights hidden on 2026-12-30 are such nights (`deeper-searches.md`). Proposed: a
      night that shows is matched before a hidden one; when only a hidden one matches, the promoter
      reads that the night is marked as cancelled and chooses. Test: both cases.
- [ ] The promoter's own night, published again (OWN-03 in the review set). The writer does not
      look at whose night it is, so they read that "its promoter" has already published it
      (`neo4j_writer.py:434-451`), and a walk stops there (`promoter-limits.md`). Proposed, for the
      owner's verdict on OWN-03: the answer is "already yours", and the walk goes on.

## Decisions
- Owner, 2026-12-30: only the code that compares two names is shared. The rule of 2026-10-08 stays:
  the check across a whole town lives in the search service, so a promoter is never refused because
  another night in town has a like name. Cost accepted: five rules stay, different on purpose.
