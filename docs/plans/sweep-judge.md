---
status: active
step: supply
next: step 1b, the same measure with the judge shown the graph's nights and the page's text; the owner then picks the model
---
# A judge between the sweep and the graph

Owner, 2026-12-24: "can we use another llm provider to do an llm as a judge review, so it
can be automated, and it publish automatically the ones that seem correct, and leave to me
the ones that are doubt (if the doubt can group many events, group them by the same doubt
so i can approve many at a time)".

## Why
- Auto-write is off since 2026-12-24 (`scheduler.md`): eleven reports a week wait for a
  hand approve. On, it wrote everything: the review of 2026-12-13 held back 311 of 930
  "new" rows, Madrid's 187 of 1,962.
- The reviews so far were done by hand against the same few rules (`done/madrid-sweep.md`,
  `done/sweeps-2026-12-13.md`): music only, the city only, a real venue, no twins, dates
  confirmed, no row named after a hall or a brand.

## Shape
- The page reader is OpenAI's (`gpt-4o-mini`). The judge is another provider's model, so
  one model's habit is not checked by the same habit. Anthropic's key is already in the
  search service (`ANTHROPIC_API_KEY`, the flyer reader).
- The judge reads, for each "new" row: the row, the text of the page it came from, the
  city's review rules, and what the graph holds near it (the halls of the city, the
  events of that day).
- It answers one of three, with one code from a fixed list and one line of reason:
  `publish`, `doubt`, `reject`. Codes: other town, not music, date unclear, twin of an
  event, twin of a hall, named after a hall or a brand, one weak source, other.
- Code decides, never the model alone: a `publish` is written only if the row also passes
  the checks code can make (the city, a future date, a venue inside the city, no "similar"
  mark). When the judge names a hall the graph already holds, the row is written under
  that hall's name: this is what stops twin halls.
- `doubt` rows wait in the admin console, grouped by code and then by hall or source, with
  one approve and one reject for a whole group.
- A rejected row is remembered, so next week's sweep does not bring it back as "new".

## Steps
- [x] 1. Measure before building (owner, 2026-12-24: "yes start step 1"; branch
      `feat/sweep-judge-eval`). The study is `services/search/evals/judge/`: 1,398 "new"
      rows of the reports of 2026-12-13 and of Madrid's, 766 kept by the reviews and 632
      left out; the judge sees the row and the rules, nothing else.
      - Claude Haiku 5.5: publishes 72% of the kept rows, leaves 27% in doubt, and would
        publish 68 of the left-out ones (11%). $0.12 for 1,000 rows.
      - Claude Sonnet 5.6: 89%, 10%, and 79 of the left-out ones (12%). $1.54 for 1,000.
      - Only where both agree: 69% of the kept, 45 of the left-out (7%).
      - Claude Opus 5.6 was not run: about $9, and the finding below is not about the
        model's strength.
      - The left-out rows that get through are mostly ones a row cannot show: a night the
        graph already holds under another name, a page misread into a clean row, a name
        nothing confirms as music. The study's README lists the kinds.
- [ ] 1b. The same measure with what the judge lacked: the graph's nights of the same day
      and hall, and the text of the page the row came from. The December reports keep no
      page text, so this is measured on the reports of 2026-12-24 onward, once the owner
      has reviewed them, with the page text saved beside each report. Owner picks the
      model on these numbers.
      - [x] The page text is kept (2026-12-27): `agent/pages.py` writes the text of every
            page a sweep read to `services/search/data/sweep_pages/<report id>.json`, on
            the laptop. Not in Supabase: only a study reads it, and a column needs a
            migration. A report's `pages_saved` says how many were kept. Sweeps keep it
            only once `make search-up` has rebuilt the container; the reports before
            that have none, so the measure starts at the first sweep after it.
- [ ] 2. The judge in the search service, in shadow: it marks every row of a report and
      writes nothing. Two weeks beside the owner's own approvals.
- [ ] 3. The grouped doubts in the admin console.
- [ ] 4. Rejected rows remembered (a Supabase table: the migration is handed to the owner).
- [ ] 5. Publishing on, one city at a time, the cities with the fewest wrong marks first.
      A weekly sample of what was published, for the owner to spot-check.

## Open, for the owner
- The model. Measured on 2026-12-24, at about 1,000 rows a week: some $0.50 a month on
  Claude Haiku 5.5 and $7 on Claude Sonnet 5.6 (the first guess, $1 and $22, counted
  more tokens a row than a batch of 25 needs). Claude Sonnet 5.6 saves the owner clicks,
  not mistakes: step 1b decides.
- How sure before publishing: every wrong row published is one a user may see; every good
  row left in doubt is one more click.

## Related
- `dedup.md`: the twin halls and the "similar" mark that holds back repeating nights.
- `admin-reviews.md`: the console's Reviews tab, where the grouped doubts would live.
- `model-routing.md`: its role table already names a `judge` role.
- `report-backlog.md`: old reports nobody dismissed.
