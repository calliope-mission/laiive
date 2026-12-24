---
status: todo
step: supply
next: owner confirms the roadmap step and the open choices below; then step 1, the judge measured against the reviews already done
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
- [ ] 1. Measure before building. The past reviews are the test set: Madrid's 1,962 rows
      with their verdicts, the 930 of 2026-12-13, today's reports once reviewed. Run two
      or three models over them and count, per model: wrong rows it would have published,
      good rows it would have left in doubt, cost per 1,000 rows. Owner picks the model.
- [ ] 2. The judge in the search service, in shadow: it marks every row of a report and
      writes nothing. Two weeks beside the owner's own approvals.
- [ ] 3. The grouped doubts in the admin console.
- [ ] 4. Rejected rows remembered (a Supabase table: the migration is handed to the owner).
- [ ] 5. Publishing on, one city at a time, the cities with the fewest wrong marks first.
      A weekly sample of what was published, for the owner to spot-check.

## Open, for the owner
- The roadmap step: `supply` is assumed.
- The model. A rough count: about 1,000 rows a week, some 1,500 tokens read and 200
  written a row. At the list prices of 2026-12-10 that is about $1 a month on Claude
  Haiku 5.5, $22 on Claude Sonnet 5.6, $43 on Claude Opus 5.6, before the half price of
  batch runs. The budget is $30-50 a month for everything, so step 1 decides.
- How sure before publishing: every wrong row published is one a user may see; every good
  row left in doubt is one more click.

## Related
- `dedup.md`: the twin halls and the "similar" mark that holds back repeating nights.
- `admin-reviews.md`: the console's Reviews tab, where the grouped doubts would live.
- `model-routing.md`: its role table already names a `judge` role.
- `report-backlog.md`: old reports nobody dismissed.
