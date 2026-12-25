# Search evals

Three studies. Each is a folder with its inputs, its truth, its runner and a
`results/` folder for what the runner writes.

| Study | The question | Inputs | Truth |
| --- | --- | --- | --- |
| `groups/` | Does the page reader name the festival a page's nights belong to, and invent none on a plain venue agenda? | `pages/`: 5 saved pages | `truth.json`, by hand, read off the saved pages |
| `inkclub_dates/` | Can the page reader date Ink Club's calendar, and does resolving the dates in code first help? | `pages/`: 4 saved pages, one of them synthetic | `truth.csv`, two labellers working blind |

| `judge/` | Which model, shown a sweep's "new" rows and the review rules, publishes what the hand reviews kept and holds what they left out? | `rows.json`: 1,398 rows of the December reports | `truth.json`: whether the review kept each row |

`inkclub_dates/README.md` explains that study's columns and what it found, and
`judge/README.md` does the same for its own.

## Run

From `services/search`, in Git Bash. In PowerShell, set `$env:PYTHONPATH = "."`
first and drop the prefix. Every runner calls OpenAI (`gpt-4o-mini`) with the
key in the root `.env`, except the judge's, which calls Anthropic.

| Command | What a run costs |
| --- | --- |
| `PYTHONPATH=. uv run --no-sync python evals/groups/groups_eval.py [runs]` | about ten small calls per run, three runs unless told otherwise |
| `PYTHONPATH=. uv run --no-sync python evals/inkclub_dates/live_page.py` | about 20 small calls |
| `PYTHONPATH=. uv run --no-sync python evals/inkclub_dates/run_eval.py` | about a hundred small calls: ten minutes and a few cents |
| `PYTHONPATH=. uv run --no-sync python evals/judge/judge_eval.py [model ...]` | 71 calls a model: $0.17 on Claude Haiku 5.5, $2.16 on Claude Sonnet 5.6, about $9 on Claude Opus 5.6 |

No runner touches the graph, Supabase or Tavily.

`evals/groups/fetch_pages.py` is not a runner. It saves the inputs of `groups/`
again, for one Tavily credit. After it, `truth.json` must be read off the new
pages again.

## Results

- A runner writes into the `results/` folder of its study, and nowhere else.
- `results/` is tracked in git, like the inputs and the truth (owner,
  2026-12-11). What is there is the last run that was committed.
- A run rewrites every file in `results/`. Read `git diff` after a run, then
  commit the new numbers or restore the old ones. `inkclub_dates/README.md` says
  what a rewrite means for a verdict typed into one of the files.

## When to run

After a change to a prompt or a model of the page reader
(`agent/page_reader.py`), or to the date rules in `agent/preparse.py`.
