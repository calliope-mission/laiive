---
status: todo
step: retrieval
next: first in the owner's order; the weekday rule in classifier.resolve_dates (step 1)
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
- [ ] 1. `weekday_words()` and the rule in `resolve_dates`; table test per language and per
      weekday asked on each day (extend `TestResolveWhen`).
- [ ] 2. The follow-up anchor; unit tests with and without a previous window.
- [ ] 3. `alternatives()` rungs for a one-day window, a composer note, a frozen-graph case
      (Hiroshima on the C2C closing day: 1; the weekend around it: 3).
- [ ] 4. Live classifier: the five cases XPASS three runs in a row, then their `known_gap`
      and pinned ids go. Prompt stays v10 unless a line is needed.

## Decisions
- 2026-10-18, owner: A and B as above. Step: retrieval (confirmed), as `date-ranges-in-code`.
  First of the five plans from the eval findings, then `start-before`, `name-clarifier`,
  `user-places`, `event-groups-and-scenarios`.
