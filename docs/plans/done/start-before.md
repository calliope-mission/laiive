---
status: done
step: retrieval
next: none; name-clarifier is next in the owner's order
---
# "Before 9pm": the latest start time

Owner, 2026-10-18: "before 9" refers to the start of the event. Keep it as a before-start
time; never turn it into "after".

## Today
- Only `start_after` exists. The model files "before 9pm" as `start_after 21:00` and
  "avant 20h" as 20:00 (once a garbled 00:00): the ask is inverted. Cases (xfail):
  `before-an-hour-is-not-after-it`, `avant-20h-fr`.
- "after midnight" (`start_after 00:00`) is a no-op: the night-end clause only applies from
  18:00 (retrieval known gap `venue-after-midnight`, classifier `artist-after-midnight-it`).

## Design
- `Constraints.start_before: "HH:MM"`, the latest start the user wants, with the
  `start_after` validator. Prompt: "before 9pm" → start_before 21:00; "between 8 and 10" →
  both; never `start_after` for before, avant, prima, antes, abans.
- Carried with `start_after` as one group: a new hour replaces both, "any time" clears both.
- Executor: `localtime(e.start_at) < localtime($start_before)`. A before-hour under 06:00
  ("before 2am") means the small hours and also admits the evening starts (18:00 on) of the
  same night. `start_after` under 06:00 ("after midnight") gets the mirror: the small hours
  only. The "any start time" rung of `alternatives()` covers both fields.
- `search.context` carries dicts, so no protocol change. The composer note names the window
  ("only shows starting before 21:00").

## Steps
- [x] 1. Field, validator, prompt v11 line; `previous_searches` keeps it (the two hours are
      one carried group).
- [x] 2. Executor clauses for before and for after-midnight (`_hour_clauses`);
      `test_executor.py`; frozen-graph cases `venue-before-an-hour` (Hiroshima before 22:00
      → tor-jazz-1 only), `venue-between-two-hours`, `venue-before-the-small-hours`;
      `venue-after-midnight` is green and lost its `known_gap`.
- [x] 3. `before-an-hour-is-not-after-it` and `avant-20h-fr` relabelled to `start_before`,
      plus `prima-delle-21-it`, `abans-de-les-22-ca` and `between-two-hours`; all five green
      three live runs in a row (2026-10-18), the two gaps dropped.
- [x] 4. Composer case `an-hour-window-is-named-once`: the reply names the window once, no
      list; green live. Composer prompt stays v4.

## Decisions
- 2026-10-18, owner: before means before the start. Step: retrieval (confirmed), second
  of the five plans from the eval findings.
- 2026-10-18: the clauses. "Before 21:00" is from 06:00 to 21:00, so a 00:30 set is not
  before nine; "before 02:00" is the small hours up to two plus the evening starts (18:00
  on) of the same night. "After 00:00" is the small hours only. An evening end hour stops
  the after-hour wrapping into the small hours ("between 8 and 11pm" is 20:00 to 23:00),
  an end in the small hours keeps it ("after 10pm, before 2am").
- 2026-10-18: the full classifier set ran once on prompt v11 (102 cases): 84 green, 12
  known gaps red, 4 XPASS (the two relabelled cases plus the two flaky near-me gaps), 2
  red. `follow-up-clears-the-hour` passed 3 of 3 re-runs (variance, 1 red in 4).
  `from-tomorrow-until-sunday` was a regression from `weekday-in-code`: the one day word
  in "from tomorrow until sunday" replaced the model's "tomorrow..this_weekend" with
  Sunday. Fixed here: one day word never overrides a range the model named, nor a `when`
  that already holds it; two day words still make their own range.
- 2026-10-18: `artist-after-midnight-it` stays a known gap, re-filed: the hour half lands
  every run since v11, the artist "DJ Marmo" is dropped 3 of 3; that is the unknown-name
  line of `name-clarifier.md`.
