---
status: blocked
step: self-improvement
next: part 1 is done for both suites; the owner weighs the v17 language line GEPA found and the daste noise; part 2 waits for volume, the pusher set for the owner's labels
---
# Self-improvement (program phase 7)

One plan for roadmap step 11 (owner, 2026-11-11). Part 1 is the prompt optimisation with
DSPy, which was `prompt-optimization.md`. Part 2 is the loop that runs it on real traffic.

## Part 1: prompt optimisation with DSPy

Owner, 2026-10-10: the prompts (classifier, composer, query builder) should be
tuned with DSPy, against the eval datasets, instead of by hand.

### Findings (2026-11-08, read-only survey; nothing decided)
- Prerequisites missing: no train/validation/held-out split, and the pass/fail rules sit
  inside the test functions (`test_classifier_case` + `_matches`, `test_turn_case` +
  `_expected` + `_reply_problems`). Proposed: `evals/datasets/classifier/split.json` by
  case id (about 54/27/27, balanced on the tags; cases already echoed in the prompt go to
  train), and `evals/checks.py` that pytest and the optimizer both score with.
- Classifier first: largest labelled set, JSON output, rule checks. `Classifier` would
  take its prompt as an argument, so a candidate runs the real path, `enforce()` too.
- DSPy 3.4.1 (PyPI, 2026-10-12) calls every model through LiteLLM, required on Python
  3.13; it does not use our `anthropic` package (its extra pins `<1.0`, we run 2.6.0).
  LiteLLM 1.108.3 brings boto3, huggingface-hub, tokenizers, tiktoken, aiohttp and wants
  `openai>=2.20` (we run 2.14.0); uv locks dev groups with production, so a dev-only DSPy
  may move production's `openai`. LiteLLM would also be a second LLM call layer, which
  roadmap step 8 (model-routing) plans to own.
- Alternative: `gepa` 0.1.4 (PyPI, 2026-07-15), the optimizer DSPy itself pins. No
  required dependencies; takes our own scorer and the reflection model as a plain
  callable, so every call goes through `get_openai_client()`, traced and priced; budget
  stops `max_metric_calls`, `max_reflection_cost`.
- Room to gain: on the 2026-11-07 bench Haiku 5.5 passed 114 of 116 classifier and
  clarifier cases in all three runs; Luna (the `models-rollback` fallback) 110-111.
- Rough cost of a first run: about $1.00 (400 scored classifications, about 30 reflection
  calls on Terra, held-out and one `make evals`), ceiling $2.50.
- 2026-11-11: the baseline it waited for is in `done/evals-and-monitoring.md` (E3, then
  v16 and the JSON tool of E5 and E6). On that setup the classifier and clarifier sets
  (119 cases) had nothing red twice: 116 passed, plus 2 known gaps, and 1 known gap still
  failed. So the room left on them is small. The turns suite has more.

### Steps (2026-11-17, ordered by the owner with the quality report: "finish the plans first")
- [x] P1. `evals/checks.py`: the classifier suite's pass rules (`matches`,
      `classifier_problems`, `classifier_checks`) in one module; `test_classifier_cases.py`
      imports them, so a tuned prompt is read against exactly what the weekly run checks.
      Tests in `tests/cases/test_checks.py`.
- [x] P2. `evals/datasets/classifier/split.json`: 59 train / 26 val / 26 holdout by case id,
      the split drawn by the sha256 of the id inside four buckets (first turn or follow-up,
      location shared or not), a quarter each to val and holdout. The eight asks the live
      prompt quotes as examples sit in train on purpose. A case in no list counts as train,
      so a new case never leaks into the held-out read. Known gaps: two in train
      (`my-usual-places-are-those-places-it`, `new-topic-drops-the-old-city`), one in val
      (`what-can-you-do`), none in holdout.
- [x] P3. `Classifier(system_prompt=...)`: the live prompt unless a candidate is under
      test; production never passes one. The manifest still hashes the module constant.
- [x] P4. `agent/scripts/evals/optimize_classifier.py`: a GEPA adapter over the real classifier
      path (four parallel classifications, the score a case's share of matched checks, the
      feedback its problems plus a note that code fills dates and carries the previous
      search); the reflection model through `get_openai_client()` (Terra at reasoning low,
      a flag); a reflection template that keeps the six `{placeholders}` and the doubled
      braces; a candidate that is not a valid template scores 0 with that as feedback;
      a budget stop in estimated dollars; at the end the seed and the best candidate read
      on val and holdout `--repeats` times. Output under `evals/optimizer/<stamp>/`
      (gitignored): the seed, the best prompt, their diff, `result.json`. `--dry-run`,
      `--seed-only`. `gepa==0.1.4` is a dev dependency of the retriever (no required
      dependencies of its own; the lock moved nothing else).
- [x] P5. Baseline of the production setup first, `make evals LABEL=report-baseline`
      without the post (Tuesday 2026-11-17, 09:58 UTC, experiment `20261117T095859Z`,
      setup `eca776b21943`, tree clean, Phoenix up): 237 passed, 1 failed, 7 known gaps of
      245 (96.7%), classifier v16 on Haiku 109 passed + 2 known gaps passing +
      1 red, turns 26 passed + 6 known gaps + 1 gap passing, answer quality 17 of 17 on
      Luna. 216 calls, $0.083 a run (+$0.002 harness), 368 s. Against E3's baseline arm
      ($0.119, Terra composer) 30% cheaper; the classifier itself costs $0.056 (v15 was
      $0.049: the JSON tool's 500 tokens and v16's example). The owner posts it:
      `cd services/retriever && uv run --no-sync python -m agent.scripts.evals.eval_runs --file evals/runs/20261117T095859Z.json`.
      - **A regression caught:** `near-me-answered-with-a-place` ("in Bergamo?" after the
        chat asked "Which city are you in?") red, then red 3 of 3 alone and 2 of 2 in a
        probe: Haiku names `first_query` where every run since 2026-10-30 named
        `refinement`. The constraints come back right (city Bergamo, genre rock, this
        weekend), so the user gets the right events and only the reply's follow-up tone
        is lost; `merge_previous` does not run, but the model re-emitted everything. Not
        v16's doing (the case passed E5's and E6's live runs on v16 + the JSON tool on
        2026-11-11): model drift. Fix candidate, code not prompt: a reply to the chat's
        own clarification question is a refinement. Ordered by the owner on 2026-11-17 and
        done: `asked_back(history)` in `classifier.py` reads whether the chat's last line
        was a question, and `enforce()` turns a `first_query` that answers it into a
        `refinement` (event searches only; a `new_topic` is left as the model read it).
        Unit test in `test_classifier.py`; the case green 3 of 3 live on the rule.
- [x] P6. Smoke (`--max-metric-calls 60 --repeats 1`, 114 classifications, $0.06, 41 s):
      two harness faults fixed, the `propose_new_texts` slot gepa's proposer reads, and
      the minibatch (6, not GEPA's 3: at a 98% pass rate a batch of 3 with no miss is
      skipped, and most were).
- [x] P7. The run (Tuesday 2026-11-17, 11:45 UTC, `evals/optimizer/20261117T114556Z/`,
      `771c62d`): 400 classifications of budget, $2.50 stop, 4 workers, 3 reads.
      - GEPA: 63 iterations, 404 classifications, 13 reflections on Terra ($0.21). Every
        minibatch holding a miss got a proposal; 12 proposals were tried on their batch
        and none scored better than the live prompt, so no candidate entered the pool and
        the best is the seed. The 13th was lost to gepa's file logger, which writes
        `run_log.*` in the Windows code page and died on an arrow in the proposal
        (`UnicodeEncodeError`, iteration 61); the script now passes gepa its stdout
        logger, so the next run keeps every iteration.
      - The reads: the seed (v16) 26, 26, 26 of 26 on val and 26, 26, 26 of 26 on
        holdout. Nothing to beat: the hand-tuned prompt is at the ceiling of this set.
      - 560 classifications in all, about $0.49, 11 minutes. Spent on part 1 with the
        smoke and the baseline: about $0.65 of the $2.50 ceiling.
      - What GEPA saw and could not fix: the two training cases that fail (the
        regression above and the known gap `new-topic-drops-the-old-city`); its
        rewordings fixed neither without losing another case in the same batch.

### Steps, part 1 continued (2026-11-17, the owner's decisions on the quality report)
- [x] P8. The turns suite's pass rules move to `evals/checks.py` (`window`,
      `expected_cards`, `turn_checks`, `turn_problems`, `reply_problems`), the fixture's
      `event_start` to `tests/support/graph_fixture.py`; `test_turn_cases.py` keeps `build_pipeline`,
      `play` and `judge` for the optimizer to import (in `tests/support/turns.py` since
      2026-12-10). One line per missed or extra event,
      so a score (the share of a case's checks that hold) moves one event at a time.
      Tests in `tests/cases/test_checks.py`.
- [x] P9. `evals/datasets/turns/split.json`: 16 train / 8 val / 8 holdout, drawn by the
      sha256 of the id inside four buckets (one turn or several, cards expected or not), a
      quarter each to val and holdout. The seven known gaps fall two / two / three.
- [x] P10. `agent/scripts/evals/optimize_turns.py`: GEPA over the classifier prompt, scored end
      to end. Each case is played through the real Pipeline over the frozen graph (`make
      test-graph-up` first) with the candidate in the classifier's seat; the query builder,
      the composer, the resolver and the graph hold still, so only what the classifier
      names can move the outcome. The feedback names the expected and the shown events by
      name, venue, city and genre. Reuses the classifier optimizer's reflection model,
      budget stop and final reads (an `Adapter` protocol there). $0.0008 a case, the
      baseline's turns suite. Output `evals/optimizer/turns-<stamp>/`.
      - Smoke (2026-11-17, 16:04 UTC, `--max-metric-calls 40 --repeats 1`, 66 cases,
        $0.09, 221 s): no harness fault. GEPA ran 5 iterations, proposed twice, neither
        beat the live prompt on its batch; three batches of six held no miss and were
        skipped. The seed read 6 of 8 on val (the two known gaps red) and 4 of 8 on
        holdout (its three known gaps, plus `venue-misspelt-daste` once: noise to read
        three times in the run).
      - The run (Tuesday 2026-11-17, 16:44 UTC, `evals/optimizer/turns-20261117T164356Z/`,
        `cf184b9`): 400 cases of budget, $2.00 stop, 4 workers, 3 reads. GEPA: 41
        iterations, 402 cases played, 18 reflections on Terra ($0.32); 5 proposals entered
        the pool, the best (#2) with a val share of checks of 0.975 against the seed's 0.944.
        The reads, pass or fail: seed 6, 6, 7 of 8 on val and 4, 5, 4 on holdout; best 6, 6,
        6 and 4, 4, 4. No case red on the live prompt turned green: the misses are the
        suite's known gaps (`djs-mean-electronic`, `named-event`; `clubbing-means-a-club-
        night`, `follow-up-leaves-a-genre-out`, `venue-branch-in-town`) and
        `venue-misspelt-daste`, which the seed passed 1 of 3 here and 0 of 1 in the smoke
        while the baseline run passed it: noise in the misspelt-venue path, worth three
        reads of its own before it is called a gap. 498 cases, about $0.72, 25 minutes.
      - What the best candidate added, for a human to weigh (`best_prompt.diff`): a
        `language` line ("the latest user message's language, not a named place's:
        'concerts in Milano' → en"), a real reading of replies that came back in Italian
        for English asks naming Italian places; and an exclusion rule ("near Brescia, but
        not in Brescia" → `needs_custom_cypher` with the exclusion in `query_text`), which
        is the `towns-around-not-the-city` feature in prompt form, not a classifier matter.
        Neither moved a case. The first is a candidate for a reviewed v17 line, once the
        classifier suite is read against it.
- [x] P11. The pusher's extraction set, `services/pusher/evals/datasets/extraction/
      test_cases.json`: 8 promoter texts in en/es/it/ca with the truth beside them, in the
      shape of the 11 hand-checked on 2026-11-08 (a wrong weekday, after midnight, tomorrow,
      a season of three, a price range, a festival, nothing to invent), each pinning
      `today`. `tests/test_extraction_cases.py` (integration; `make evals-pusher`; the unit
      run deselects it and conftest's mock steps aside), `extract_drafts_from_text(today=)`,
      `EXTRACTION_PROMPT_VERSION = "v1"` read against the corpus. No run file or `eval_runs`
      row yet: when the set grows (owner: a few first, then enlarge), the retriever's
      collector is the template. First reads (2026-11-17, GPT-6 Luna, about $0.01 each,
      30-40 s): 7 of 8 twice, the same seven. The one red, `it-after-midnight`, is a known
      gap: "venerdì 20 novembre ... si parte a mezzanotte e mezza" comes back as the 20th at
      00:30 where the night named is Friday's and its first half hour is Saturday's (the
      retriever reads a night to 06:00 the same way). Label kept; the fix is a code rule on
      the draft, not a prompt line.

### Decisions
- 2026-11-07 (owner): DSPy may be added, once the end-to-end suite exists.
- 2026-11-08 (owner): the proof of concept is roadmap step 11 (`self-improvement`), this
  plan, not the evals plan.
- 2026-11-17: `gepa` alone, not the DSPy package. Same optimizer (DSPy pins `gepa>=0.1.4`),
  no LiteLLM or second call layer, no move of production's `openai`, and the classifier
  stays a plain prompt string the real path formats; DSPy would have meant re-plumbing it
  as a `dspy.Module`. A dev dependency of the retriever only.
- 2026-11-17: the score GEPA optimises is the share of a case's checks that match (a
  smoother signal than pass/fail); the number reported is always the suite's own pass or
  fail per case, read three times.
- 2026-11-17: the classifier set is at its ceiling (26 of 26 on val and holdout, three
  reads each), so the optimizer buys nothing there today. The gains of the last five weeks
  came from the hand fixes (code rules for dates, radii, hours, repeated places; prompts
  v3 to v16), the model switch and the JSON tool. The harness stays for when the set
  carries real-user misses; its next target is the owner's call (the turns suite has
  more room, but its known gaps are features, not wording).
- A tuned prompt ships only as a reviewed prompt bump that passes the offline suites, the
  same as a hand edit.
- 2026-11-17 (owner, reading the quality report): PR #314 merged. The regression above is
  fixed by the code rule, not a prompt line. The optimizer's next target is the turns
  suite. The pusher gets its suite now, started with a few text cases and enlarged later.
  The search service's own evaluation (`make pipeline-eval`) the owner runs.
- 2026-11-17: the turns suite is at its ceiling for prompt work too. Its red cases are the
  pinned known gaps (features) and one noisy venue spelling, and the five candidates GEPA
  kept turned none of them green. Spent on part 1 in all: about $1.45 of the $2.50 ceiling
  (classifier run $0.49, baseline $0.08, smokes $0.15, turns run $0.72). The harness stays
  wired for both suites; part 2 (real traffic) is what feeds it next.

## Part 2: the loop

Traces + response capture + user feedback -> filtered candidate cases -> a nightly eval run ->
a report that opens an issue when a metric regresses and proposes prompt or model
candidates. Those ship only through the offline gate plus a human approve.

Needs the eval infrastructure and real volume first. Possible repo skills: `analyze-turn`,
`eval-report`, `sweep-quality`.

## Moved here when the evals plans closed (2026-11-11)
- From `done/admin-console.md`: a script the owner runs that turns new Homework labels
  into dataset cases (`source: user`), and a label count that starts the loop.
- From `done/admin-metrics.md` step 8: per-field classifier outcomes, so extraction
  precision and recall are per field. Part 1's shared scorer (`evals/checks.py`) carries
  the per-field problems already; the run row does not store them yet.
- From `done/admin-metrics.md` step 11: a labeled extraction set for the pusher (about 20
  flyers, voice notes and documents with the true fields), then a pusher suite and its
  `eval_runs` row.
