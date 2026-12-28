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
