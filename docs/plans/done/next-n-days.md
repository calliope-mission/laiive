---
status: done
step: urgent-product-fix
next: none; ships with the next retriever deploy
---
# Next N days

Why: "the next two weeks" has no `when` name of its own, so the classifier names the
calendar weeks, `this_week..next_week`, and code ends that on the Monday after next.
Asked on a Sunday it covers 8 days; on a Monday, 14. Found by the turns case
`jazz-after-an-hour` (known gap, owner 2026-11-08): on Sunday 2026-11-08 the live
classifier gave `this_week..next_week`, `date_to` 2026-11-16 06:00, 3 of 3 calls, and the
quintet 10 days out was missed. Red Friday to Sunday only, so a weekday run hides it.

## Design
- Two new `when` names, resolved in `classifier._resolve`:
  - `next_N_days`: today 00:00 to 06:00 after today + N - 1 (today is day 1), so
    "the next 10 days" asked on a Sunday ends after the second Tuesday.
  - `next_N_weeks`: the same with 7 x N days. The model copies the number the user
    typed and code multiplies; code owns every date (CLAUDE.md).
  - N from 1 to 62 days, 1 to 8 weeks; anything else is an unknown name (the warning
    and the model's own dates, as today).
- They join ranges like any name: "tomorrow..next_3_days" works through `resolve_when`.
- Prompt: the `when` rule lists both, with one example per UI language: "the next two
  weeks" -> `next_2_weeks`, "los próximos 10 días" -> `next_10_days`, "nei prossimi 15
  giorni" -> `next_15_days`, "les deux prochaines semaines" -> `next_2_weeks`, "els
  propers 10 dies" -> `next_10_days`. "This week and next" stays `this_week..next_week`:
  the user named calendar weeks.
- Ceiling: "the next few days" (no number) is not covered; the model keeps naming what
  it names today. Add a fixed N for it only if a real ask needs one.

## Steps
- [x] 1. `_resolve` learns `next_N_days` and `next_N_weeks`; unit tests beside the
      existing `resolve_when` ones: N=14 asked on a Sunday and on a Monday, N=1 is
      today, weeks = 7 x N days, N=0 and N=63 unknown, one range.
      Done 2026-11-08: one `ROLLING_WHEN` branch in `_resolve`, one bound
      (`MAX_ROLLING_DAYS` 62, so 8 weeks pass and 9 do not), singular or plural
      accepted. 4 tests in `TestResolveWhen`; retriever unit suite 464 pass. No model
      emits the names yet: that is step 2.
- [x] 2. Prompt: the two names and the five examples; bump the classifier prompt
      version and restamp the classifier corpus. Three new classifier cases ("over the
      next two weeks", "nei prossimi 10 giorni", "this week and next" keeps the calendar
      weeks).
      Done 2026-11-08: prompt v15, corpus restamped, 111 cases, all pinned on Sunday
      2026-11-08 21:00 so the bug's day is the one tested.
- [x] 3. Live: the whole classifier set once (a prompt change can break a case far
      from its target), then `jazz-after-an-hour` 3 runs on a Friday to Sunday. Green 3
      of 3: its `known_gap` goes and its id leaves `KNOWN_GAPS` in `test_turn_cases.py`.
      Done Sunday 2026-11-08, about 23:00 Madrid (22:00 UTC): the full set 107 passed, 1 xfailed,
      3 xpassed of 111, the three new cases green; `jazz-after-an-hour` green 3 of 3
      (XPASS), and the live classifier named `next_2_weeks` 3 of 3 for its ask
      (`date_to` 2026-11-22 06:00, was 2026-11-16). Gap mark and pin removed.

## Decisions
- 2026-11-08 (owner): `jazz-after-an-hour` is a known gap until this plan lands; this
  plan is written for it. Roadmap step `urgent-product-fix`, not `retrieval`.
