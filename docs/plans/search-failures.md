---
status: todo
step: supply
next: step 1, auto-write off in the code; it can ship on its own
---
# The search service says when something failed

In the sweep, the weekly backfill and the discovery pipeline a failure looks like a result: a check
that broke reads "new", a question that got no answer reads "nothing on", a lost connection starts
the paid job again. From the audit of 2026-12-30 (`agentic-architecture.md`).

Failed place and address lookups have their own plan, `failed-place-lookup.md`.

## What happens today

Checked on 2026-12-30.

- Auto-write is on in the code (`services/search/config.py:86`) and off only in the root `.env`. A
  lost line turns it on, and every "new" row of the week goes to the live graph.
- A duplicate check that fails leaves the row "new" (`sweep.py:565-578`). On 2026-10-30 all 74 of a
  sweep failed and every night read "new" (`graph.py:93-95`).
- A Tavily question that fails gives an empty list (`tavily.py:59-69`), and the report says "This
  sweep found nothing." (`frontend/src/admin/strings.ts:293`).
- One failed model call on one page ends the whole sweep (`page_reader.py:463-485`, called at
  `sweep.py:502`).
- One failed status check, or a wait past its deadline, raises in the flow
  (`flows/polling.py:26-45`) and Prefect runs the task again (`retries=2`). `POST /sweep` and
  `/backfill` start a new job without looking for one that runs (`api.py:79-85, 314-321`).
- Tavily gives 1,000 credits a month (owner, 2026-12-30). The sweeps use about 600
  (`scheduler.md`), the pipeline may take 1,000 alone (`agent/pipeline/runs.py:35`), and the address
  lookups of the backfill and of the deeper search's write are counted nowhere.
- No time limit on any model client: `page_reader.py:22`, `address_lookup.py:24`, `graph.py:35`
  (OpenAI), `pipeline/extract.py:42` (Anthropic). No tracing in the service, so nobody knows what is
  slow or what it costs.

## Steps

- [ ] 1. Auto-write is off unless switched on (owner). The default in `config.py`, and the words
      that name it: `config.py:82-85`, `agent/api.py:4-7`, `flows/city_sweep.py:3-7`, `CLAUDE.md:30`
      and `README.md:12` in `services/search`, plus a line in `.env.example`, which has none. Tests:
      a sweep with the variable unset writes nothing; with it on, it writes.
- [ ] 2. A row whose check failed is marked `unchecked`, never `new`. It is not written by itself,
      it is not in "select all new", and the report shows "not checked". The deeper search's merge
      takes it like a new row, because its review compares every row with the graph anyway
      (`deep_search/merge.py:252`). Readers of the mark: `api.py:134`, `sweep.py:587, 638`,
      `flows/city_sweep.py:151`, `admin.ts:50`, `AdminReport.tsx:126-160`, `strings.ts:475`. Test:
      with the graph cut, every row of a sweep reads `unchecked`.
- [ ] 3. Failures are counted and shown: questions with no answer, pages not read. One page lost is
      one page lost, not the sweep. A sweep where every question failed is `failed`. Tests: two of
      eight questions fail and the report says so; one page's model call raises and the other pages
      are read.
- [ ] 4. No second paid job. The flow keeps asking until its deadline when a status check fails.
      `POST /sweep` for a city that is being swept, and `/backfill` while one runs, answer with the
      running report's id. A restart already ends what was running (`reports.fail_running`). Tests:
      a status check fails twice and the flow still returns the report; two posts give one job.
- [ ] 5. One monthly count for everything that spends Tavily: its own counter,
      [`GET /usage`](https://docs.tavily.com/documentation/api-reference/endpoint/usage), read
      before a sweep, a backfill, a pipeline stage and a deeper-search write. `Run` already takes a
      provider's counter and SerpApi gives one (`runs.py:99`, `discover.py:336`). A job that costs
      more than what is left does not start, and says so. When the counter cannot be read, the local
      sums decide, as now. The dashboard shows the same number, and the "2,200 credits" comment in
      `runs.py:33` goes. Tests: 990 used, a sweep of 12 is refused; an unreadable counter falls
      back.
- [ ] 6. Tracing, then time limits. `setup_tracing("search", ...)` as the pusher does
      (`services/pusher/agent/api.py:65-70`); the libraries are already in `laiive_shared`. Compose
      needs the Phoenix address the retriever has. After one week of sweeps, set the limits from the
      slowest 1%. Tests: each client carries its limit; a page that runs into it is a lost page
      (step 3).
- [ ] 7. The SerpApi key can end up in the log: a failed account call logs the error, and the error
      holds the address with the key in it (`providers.py:178-186`). Log the status alone. Test: the
      line holds no key.
- [ ] 8. Compare: replay December's reports, read only, and count what each change would have
      marked; one real sweep of a small town as a dry run; `make check`. Then rebuild the container,
      never during a sweep.

## Not here

- Twin nights, twin halls and weekly parties held back as "similar": `dedup.md`.
- Which rows of a report are worth writing: `sweep-judge.md`.
- What the discovery pipeline trusts, and what it pays for twice: `city-discovery-pipeline.md`.

## Decisions

- Owner, 2026-12-30: step `supply`.
- Owner, 2026-12-30: the code's default for auto-write becomes off. It replaces "auto-write stays
  on" of 2026-10-08 (`answers-and-direct-sweeps.md`) and "accept it" of 2026-10-14 (`scheduler.md`)
  in the code as well; since 2026-12-24 it was off in the `.env` alone. Cost accepted: a new
  machine writes nothing until someone switches it on.
- Owner, 2026-12-30: Tavily gives 1,000 credits a month, not 2,200.
