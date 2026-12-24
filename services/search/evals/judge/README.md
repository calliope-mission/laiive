# The judge study

The question: shown the rows a sweep calls "new" and the owner's review rules,
which model would publish what the hand reviews kept, and hold what they left
out? It is step 1 of `docs/plans/sweep-judge.md`: measure before building.

## Inputs and truth

- `rows.json`: 1,398 rows, every "new" row of the 25 sweep reports of
  2026-12-13 and of Madrid's of 2026-12-23, as the report holds them (the
  draft, its source page's address, the city swept). Descriptions are cut at
  220 characters.
- `truth.json`: for each row, whether the hand review kept it. For December a
  row is kept when the report's approve wrote it; the rows of the five
  dismissed reports are all left out. For Madrid a row is kept when it was
  written on 2026-12-23, with what the first read said and why. 766 kept, 632
  left out.
- The rules the judge is given are in `judge_eval.py` (`RULES`, `judge-v1`).
  They were written from these same reviews, so nothing here is held out: the
  study compares models, it does not prove the rules.

## Run

From `services/search`, in Git Bash:

    PYTHONPATH=. uv run --no-sync python evals/judge/judge_eval.py [model ...]

71 calls a model, 25 rows a call, four at a time: about five minutes. With no
model named it runs Claude Haiku 5.5, Claude Sonnet 5.6 and Claude Opus 5.6.
It calls Anthropic only, with `ANTHROPIC_API_KEY` of the root `.env`, and
touches neither the graph, Supabase nor Tavily. `results/summary.md` is
rebuilt from every verdict file in `results/`.

## What the first run found (2026-12-24)

| | Claude Haiku 5.5 | Claude Sonnet 5.6 |
| --- | --- | --- |
| Kept rows it would publish | 548 of 766 (72%) | 684 (89%) |
| Kept rows left in doubt | 205 (27%) | 77 (10%) |
| Kept rows it would reject | 13 (2%) | 5 (1%) |
| Left-out rows it would publish | 68 of 632 (11%) | 79 (12%) |
| The run | $0.17 | $2.16 |
| Per 1,000 rows | $0.12 | $1.54 |

Claude Opus 5.6 was not run: about $9 by the tokens the other two used.

- The stronger model saves clicks, not mistakes. It publishes 136 more of the
  good rows; it lets through as many of the bad ones.
- Publishing only where both agree lets 45 left-out rows through (7%) and
  publishes 527 of the kept ones (69%).
- What gets through is mostly what a row cannot show. Claude Sonnet 5.6's 79,
  read by hand beside the review's notes and not counted one by one, are of
  these kinds:
  - A night the graph already holds under another name: "Cristoph, Almas b2b
    Pathfynder" beside "Cristoph", De Gregori beside his tour's name. Or a
    Torino or Bergamo hall's night in the report of a province town. The
    judge was not shown the graph.
  - A page misread into a clean row: Le Dôme's dates under other acts' names,
    two Sala Clamores rows on days the hall's own page gives to another act.
    The judge was not shown the page.
  - Nothing confirms it as music: six names on Hiroshima Mon Amour's agenda.
  - A rule the prompt states more widely than the review applied it: the Bay
    Area's far towns (Sebastopol, Sunnyvale, Monte Rio), and "Piano Jazz", a
    nightly listing with no act, six times.
  - A plain miss: "Philosophical performance".
- So the next measure is the same judge shown the graph's nights of the same
  day and hall, and the page's text, before a model is chosen on these
  numbers.

## Limits

- No page text: the reports do not keep it. A date read wrong off the page
  cannot be caught here.
- A "kept" row is a row a review wrote. A good row left out as a twin counts
  against a judge that publishes it, rightly; a good row left out because its
  town's whole report was dismissed counts the same, less rightly.
- One run. The models answer a little differently each time.
