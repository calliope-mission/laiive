---
status: todo
step: retrieval
next: second in the owner's order, after weekday-in-code; Constraints.start_before and the executor clause (step 1)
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
- [ ] 1. Field, validator, prompt v11 line; `previous_searches` keeps it.
- [ ] 2. Executor clauses for before and for after-midnight; `test_executor.py`; frozen-graph
      cases: Hiroshima before 22:00 → tor-jazz-1 only; `venue-after-midnight` turns green and
      loses its `known_gap`.
- [ ] 3. Relabel `before-an-hour-is-not-after-it` and `avant-20h-fr` to `start_before`, add
      an Italian and a Catalan case; drop the gaps after three green runs.
- [ ] 4. One composer case: the reply names the hour window once, no list.

## Decisions
- 2026-10-18, owner: before means before the start. Step: retrieval (confirmed), second
  of the five plans from the eval findings.
