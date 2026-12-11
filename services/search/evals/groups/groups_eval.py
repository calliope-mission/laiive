"""The group truth set: does add_groups name the festival a page's nights
belong to, and invent none on a plain venue agenda?

Run from services/search (about ten small gpt-4o-mini calls per run):
    PYTHONPATH=. uv run --no-sync python evals/groups/groups_eval.py [runs]

Each page goes through the production path, extract_events_from_page, so the
nights are the ones a sweep would find. Every night is scored against
truth.json: ok, invented (a group where the truth allows none, or another
one), missed (no group where the truth needs one). Stages and aliases are
printed for reading, since no page here writes a stage. Writes
results/summary.md (git-ignored).
"""

import json
import pathlib
import sys
from collections import Counter

from agent.page_reader import GROUP_PROMPT_VERSION, extract_events_from_page

HERE = pathlib.Path(__file__).parent
RESULTS = HERE / "results"
TRUTH = json.loads((HERE / "truth.json").read_text(encoding="utf-8"))["pages"]


def allowed(page: dict, night: str) -> list:
    for rule in page["rules"]:
        if rule["match"] in night.lower():
            return rule["groups"]
    return page["default"]


def main(runs: int) -> None:
    lines = [f"# Group truth set, {GROUP_PROMPT_VERSION}, {runs} run(s)", ""]
    totals: Counter = Counter()
    for name, page in TRUTH.items():
        text = (HERE / "pages" / f"{name}.txt").read_text(encoding="utf-8")
        for run in range(1, runs + 1):
            drafts = extract_events_from_page(
                text, url=page["url"], city=page["city"], vouched=page["vouched"]
            )
            score: Counter = Counter()
            notes = []
            for d in drafts:
                night = d.name or ", ".join(d.artists)
                got = d.group.name.lower() if d.group else None
                ok = allowed(page, night)
                if got in ok:
                    score["ok"] += 1
                elif got is None:
                    score["missed"] += 1
                    notes.append(f"missed: {night!r}")
                else:
                    score["invented"] += 1
                    notes.append(f"invented {d.group.name!r} on {night!r}")
                if d.group and d.group.aliases:
                    notes.append(f"aliases {d.group.aliases} on {night!r}")
                if d.stage:
                    notes.append(f"stage {d.stage!r} on {night!r}")
            totals.update(score)
            lines.append(
                f"- {name} run {run}: {len(drafts)} nights, ok {score['ok']}, "
                f"invented {score['invented']}, missed {score['missed']}"
            )
            lines += [f"  - {n}" for n in dict.fromkeys(notes)]
            print(lines[-1 - len(dict.fromkeys(notes))])
    lines += [
        "",
        f"Total: ok {totals['ok']}, invented {totals['invented']}, missed {totals['missed']}",
    ]
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(lines[-1])


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
