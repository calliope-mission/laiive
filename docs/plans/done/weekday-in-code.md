---
status: done
step: retrieval
next: none; start-before is next in the owner's order
---
# A weekday is that day, in code

Owner, 2026-10-18, from the venue/artist evals (`done/venue-artist-evals.md`):
- A) Saturday is Saturday, not the weekend. When a day is thin, suggest widening to the
  weekend or further.
- B) A follow-up day means that day inside the previous window: "and on friday?" after
  "Druso next week" is the Friday of that week.

## Today
- The model names `this_weekend` or `next_weekend` for "saturday", "sabato", "dissabte"
  (3 of 3 probes); "thursday" and "friday" resolve right. `resolve_when("saturday")` is
  correct; the model never emits it for a Saturday.
- With dates in `previous`, "anything on thursday?" re-emits the previous window (5 of 8
  runs). Live: "and on friday?" kept the week, "saturday only" kept the weekend. With no
  previous dates the day lands (`follow-up-adds-a-day`).
- Cases pinned as known gaps (xfail): `a-saturday-is-a-day-not-the-weekend`, `venue-ca`,
  `venue-price-day-it`, `follow-up-day-replaces-the-week`, `festival-follow-up-adds-a-day`.

## Design
- Code owns dates (`done/date-ranges-in-code.md`). A weekday word in the message wins over
  whatever `when` the model named: `WEEKDAY_WORDS` in en/es/it/ca/fr (monday..sunday,
  lunes..domingo, lunedì..domenica, dilluns..diumenge, lundi..dimanche, plus the usual
  short forms) sets `when` to that weekday; two weekday words joined by to/until/al/a/au
  make a range. Lives next to `OTHERS_WORDS` and `AROUND_WORDS` in `classifier.py`, runs in
  `resolve_dates` before `merge_previous`. Skipped when the message also says weekend.
- Follow-up anchor: when the message names a weekday and `previous` carries a window, the
  day is that weekday inside the window (first one from the window's start); none inside,
  the next one from today. `_resolve(weekday, now)` gets an `anchor` argument.
- Thin day: `Executor.alternatives()` gains two rungs for a one-day window, "the whole
  weekend" (Friday to Monday 06:00 around the day) and "the whole week", counted like the
  others, so the reply can say "nothing on Saturday at Druso; 3 over the weekend".
- Rejected: a prompt example alone. It holds for thursday and still fails for Saturday;
  the model reads weekend days as the weekend.

## Steps
- [x] 1. `weekday_words()` and the rule in `resolve_dates`; table test per language and per
      weekday asked on each day (`TestWeekdayWords`, `TestResolveWhen`).
- [x] 2. The follow-up anchor; unit tests with and without a previous window.
- [x] 3. `alternatives()` rungs for a one-day window (`widen_day`), a frozen-graph case
      (Hiroshima on the C2C closing night, counts read off the fixture rows). No composer
      change: the alternatives note already carries the rungs with their counts.
- [x] 4. Live classifier: the five cases XPASS three runs in a row (2026-10-18), their
      `known_gap` and pinned ids are gone. Prompt stays v10.

## Decisions
- 2026-10-18, owner: A and B as above. Step: retrieval (confirmed), as `date-ranges-in-code`.
  First of the five plans from the eval findings, then `start-before`, `name-clarifier`,
  `user-places`, `event-groups-and-scenarios`.
- 2026-10-18: the day word wins over the model's `when` except when the message also says
  weekend, when the model's `when` carries digits (a calendar date or a month the user
  typed; the weekday beside it is decoration) or when the word sits inside a name the
  model placed ("Blue Monday"). Two or more day words are a range in their order, and the
  end of any range counts from its start, so "sunday..tuesday" runs forward.
- 2026-10-18: short forms only where the token is no word in any UI language: "mon"
  (French my), "mar"/"mer" (sea), "ven", "sun", "dim", "sam", "jeu", "vie", "tue" are
  left out; "fri", "thu", "wed", "sab", "dom", "gio", "lun" and the like are in.
- 2026-10-18: the follow-up anchor is the previous window's start or today, whichever is
  later, so a window already running never lands on a past day; a day that falls outside
  the window counts from today. The Monday after a weekend window is "the Monday" because
  Sunday's night runs to 06:00 Monday, inside the window.
- 2026-10-18: a one-day ask widens to its weekend (Friday to Sunday, only for a day from
  Friday to Sunday) and then to its whole week, before the "after" rung. The frozen-graph
  count is computed from the fixture rows for the same windows rather than pinned, since
  the fixture is seeded relative to the run day and the weekday of a row changes with it.
- 2026-10-18, found by the full classifier run of `start-before`: the one day word in
  "from tomorrow until sunday" replaced the model's "tomorrow..this_weekend" with Sunday
  (`from-tomorrow-until-sunday` red 3 of 3). Rule since then: one day word never overrides
  a range the model named, nor a `when` that already holds it; two day words still make
  their own range. Lesson: the five target cases were run live, the full set was not;
  a change to `resolve_dates` needs the whole classifier set once.
