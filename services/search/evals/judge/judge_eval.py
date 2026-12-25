"""The judge study: which model, shown a sweep's "new" rows and the review
rules, would publish what the hand reviews kept and hold what they left out?

Run from services/search. It calls Anthropic with the key in the root `.env`:
    PYTHONPATH=. uv run --no-sync python evals/judge/judge_eval.py [model ...]

With no model named it runs the three of MODELS. One call reads a batch of
rows of one report, in date order, so that a night listed twice sits beside
its twin. Every row is then scored against truth.json. Writes
results/<model>.json (a verdict for every row) and results/summary.md, which
is rebuilt from every verdict file in results/, so a model can be run alone.

The judge sees the row only, never the page it came from: the reports keep
no page text. docs/plans/sweep-judge.md says what that leaves unmeasured.
"""

import json
import pathlib
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from typing import Literal

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel

HERE = pathlib.Path(__file__).parent
RESULTS = HERE / "results"
ROWS = json.loads((HERE / "rows.json").read_text(encoding="utf-8"))
TRUTH = json.loads((HERE / "truth.json").read_text(encoding="utf-8"))

# Dollars for a million tokens read and written, Anthropic's list of
# 2026-12-10. Thinking is billed as written.
MODELS = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-6": (2.00, 10.00),
    "claude-opus-5-6": (4.00, 20.00),
}
BATCH = 25
WORKERS = 4
RULES_VERSION = "judge-v1"

# The owner's review rules, as the hand reviews applied them
# (docs/plans/done/sweeps-2026-12-13.md, done/madrid-sweep.md).
RULES = """\
You check the rows a web sweep found for one city before they are published in \
a guide to live music. Someone will read the guide tonight and go to the door, \
so a wrong row costs a wasted evening, and a good row held back costs a person \
one click.

Each row is one night as the sweep read it off a web page. You see the row, \
not the page. Answer for every row, with its id:
- publish: it follows every rule below and you would send a friend to it.
- doubt: a person should look. Say which rule is in question.
- reject: it clearly breaks a rule.

The rules:
1. Music only. Concerts, DJ sets and club nights, jams, open mics, tributes, \
classical concerts, staged opera and zarzuela, Candlelight concerts, a nightly \
dinner show with live music. Not comedy, theatre plays, musicals, ballet and \
dance shows, children's shows, talks, films, record listening sessions.
2. The place. The hall must be in the swept city or in a town of its own \
metropolitan area or province, and the row must be filed under the town the \
hall is really in: Oakland under Oakland, not under San Francisco. A hall in \
another region or country is a reject. A hall filed under the wrong town is a \
doubt.
3. A real hall. Not "TBA", not a town's name or its centre, not a website or \
a ticket seller.
4. A night someone can name. An act, or a party with its own name. Not a row \
named after its hall or after a brand alone, not a whole festival or a whole \
season as one row, not a "secret show". A hall's regular house show with no \
performer named is fine.
5. No twins. The same night twice in the batch is one publish and one reject: \
the same day and hall under two titles, a tour's name beside the act's name, \
an opening act listed as its own night.
6. A date to trust. A row read off an old page, a date that fits no real \
night, one name stamped on many dates of one hall, or an hour no concert \
starts at (08:46) is a doubt. An hour of 00:00 only means the hour is unknown.
7. A source to trust. A hall's own page, a city's agenda or a listing site of \
the scene is enough. A reseller or a tourism page with nothing else behind it \
is a doubt.

One code for every row: ok, not_music, other_town, wrong_town, no_real_hall, \
no_named_night, twin, date, weak_source, other. The reason is one short line \
a person can act on.
"""


class Verdict(BaseModel):
    id: str
    verdict: Literal["publish", "doubt", "reject"]
    code: Literal[
        "ok",
        "not_music",
        "other_town",
        "wrong_town",
        "no_real_hall",
        "no_named_night",
        "twin",
        "date",
        "weak_source",
        "other",
    ]
    reason: str


class Verdicts(BaseModel):
    verdicts: list[Verdict]


def batches() -> list[list[dict]]:
    """Rows of one report together, in date order, BATCH at a time."""
    by_report: dict[str, list[dict]] = {}
    for row in ROWS:
        by_report.setdefault(row["id"].rsplit("-", 1)[0], []).append(row)
    out = []
    for rows in by_report.values():
        rows.sort(key=lambda r: (r.get("start_at") or "", r.get("venue") or ""))
        out += [rows[i : i + BATCH] for i in range(0, len(rows), BATCH)]
    return out


def judge(client: anthropic.Anthropic, model: str, rows: list[dict]) -> dict:
    """One batch's verdicts and what the call used. A row the model did not
    answer, or a call that ended any way but well, is an `error` verdict: it
    would wait for a person, as a doubt does."""
    shown = [{k: v for k, v in r.items() if k != "swept_on"} for r in rows]
    question = (
        f"The sweep was of {rows[0]['swept']}, on {rows[0]['swept_on']}. "
        f"{len(rows)} rows:\n" + json.dumps(shown, ensure_ascii=False, indent=1)
    )
    answers: dict[str, dict] = {}
    used: Counter = Counter()
    last = ""
    # Two tries: Claude Opus 5.6 and Claude Sonnet 5.6 can end a structured
    # answer with `schema_enforcement_failed`, and sending again can work.
    # No fallback model: another model's answer would be scored as this one's.
    for _ in range(2):
        try:
            response = client.messages.parse(
                model=model,
                max_tokens=16000,
                system=RULES,
                messages=[{"role": "user", "content": question}],
                output_config={"effort": "medium"},
                output_format=Verdicts,
            )
        except (anthropic.APIError, ValueError) as e:
            used["failed_calls"] += 1
            last = f"{type(e).__name__}: {str(e)[:120]}"
            continue
        used["input_tokens"] += response.usage.input_tokens
        used["output_tokens"] += response.usage.output_tokens
        if response.stop_reason == "end_turn" and response.parsed_output:
            known = {r["id"] for r in rows}
            for v in response.parsed_output.verdicts:
                if v.id in known:
                    answers[v.id] = v.model_dump()
            break
        used["failed_calls"] += 1
        last = f"stop_reason {response.stop_reason}"
    for row in rows:
        if row["id"] not in answers:
            answers[row["id"]] = {
                "id": row["id"],
                "verdict": "error",
                "code": "other",
                "reason": last or "no answer for this row",
            }
    return {"answers": answers, "used": used}


def run(model: str) -> None:
    client = anthropic.Anthropic()
    work = batches()
    answers: dict[str, dict] = {}
    used: Counter = Counter()
    with ThreadPoolExecutor(WORKERS) as pool:
        for n, result in enumerate(pool.map(lambda b: judge(client, model, b), work)):
            answers.update(result["answers"])
            used.update(result["used"])
            if n % 10 == 9:
                print(f"  {model}: {n + 1} of {len(work)} calls", flush=True)
    read, written = MODELS.get(model, (0.0, 0.0))
    cost = (used["input_tokens"] * read + used["output_tokens"] * written) / 1e6
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"{model}.json").write_text(
        json.dumps(
            {
                "model": model,
                "rules": RULES_VERSION,
                "calls": len(work),
                "failed_calls": used["failed_calls"],
                "input_tokens": used["input_tokens"],
                "output_tokens": used["output_tokens"],
                "usd": round(cost, 3),
                "verdicts": [answers[row["id"]] for row in ROWS],
            },
            ensure_ascii=False,
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"{model}: {len(answers)} rows, ${cost:.2f}")


def percent(part: int, whole: int) -> str:
    return f"{part} ({100 * part / whole:.0f}%)" if whole else "0"


def summary() -> None:
    """results/summary.md, from every verdict file there is."""
    lines = [
        f"# The judge against the hand reviews, {RULES_VERSION}",
        "",
        f"{len(ROWS)} rows the sweeps called new: "
        f"{sum(t['kept'] for t in TRUTH.values())} the reviews kept, "
        f"{sum(not t['kept'] for t in TRUTH.values())} they left out.",
        "",
        "| model | left-out rows it would publish | kept rows it would publish "
        "| kept rows left in doubt | kept rows it would reject | no answer "
        "| cost of the run | per 1,000 rows |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    detail: list[str] = []
    for path in sorted(RESULTS.glob("claude-*.json")):
        result = json.loads(path.read_text(encoding="utf-8"))
        cells: Counter = Counter()
        codes: Counter = Counter()
        wrong: list[str] = []
        by_id = {row["id"]: row for row in ROWS}
        for v in result["verdicts"]:
            truth = TRUTH[v["id"]]
            cells[(truth["kept"], v["verdict"])] += 1
            if v["verdict"] == "doubt":
                codes[v["code"]] += 1
            if not truth["kept"] and v["verdict"] == "publish":
                row = by_id[v["id"]]
                wrong.append(
                    f"- {row['swept']}: {row.get('name')} | {row.get('venue')} "
                    f"({row.get('city')}) | {(row.get('start_at') or '')[:10]}"
                    + (f" | review: {truth['why']}" if truth.get("why") else "")
                )
        kept = sum(n for (k, _), n in cells.items() if k)
        out = sum(n for (k, _), n in cells.items() if not k)
        errors = cells[(True, "error")] + cells[(False, "error")]
        lines.append(
            f"| {result['model']} | {percent(cells[(False, 'publish')], out)} "
            f"| {percent(cells[(True, 'publish')], kept)} "
            f"| {percent(cells[(True, 'doubt')], kept)} "
            f"| {percent(cells[(True, 'reject')], kept)} | {errors} "
            f"| ${result['usd']:.2f} | ${1000 * result['usd'] / len(ROWS):.2f} |"
        )
        detail += [
            "",
            f"## {result['model']}",
            "",
            f"{result['calls']} calls, {result['failed_calls']} failed, "
            f"{result['input_tokens']:,} tokens read, "
            f"{result['output_tokens']:,} written.",
            "",
            "Its doubts, by code: "
            + (", ".join(f"{c} {n}" for c, n in codes.most_common()) or "none")
            + ".",
            "",
            f"Left-out rows it would publish ({len(wrong)}):",
            "",
            *wrong,
        ]
    (RESULTS / "summary.md").write_text(
        "\n".join(lines + detail) + "\n", encoding="utf-8"
    )
    print("\n".join(lines))


if __name__ == "__main__":
    # An empty ANTHROPIC_API_KEY in the shell outranks the file (config.py).
    load_dotenv("../../.env", override=True)
    for name in sys.argv[1:] or list(MODELS):
        run(name)
    summary()
