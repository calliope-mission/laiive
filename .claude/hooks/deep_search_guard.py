"""PreToolUse hook of the `deep-search-reader` agent: what it may write, and where.

That agent reads pages written by strangers, and a page can carry an instruction
meant for it. It has no shell and cannot open a file. Write is the one tool it
has that touches the laptop, so this hook keeps it to the week's work folder:

    services/search/data/deep/<week>/<city>/parts/<part>-<hall or site>.json
    services/search/data/deep/<week>/<city>/addresses.json and check.json

Anywhere else a new file could be run later (a git hook, a module a service
imports) or pass for the owner's answers (`decisions.json`).

It also reads the rows. The agent cannot run a script over its own file, and
`merge` skips a file with broken JSON, so a whole hall would go missing.

Exit code 2 refuses the write and shows the agent the reason. Every doubt
refuses. The agent file sets `onFailure: block` for a hook that never starts.
"""

import json
import re
import sys
from datetime import date
from pathlib import Path

WORK = Path(__file__).resolve().parents[2] / "services" / "search" / "data" / "deep"
ALLOWED = re.compile(
    r"[\w-]+/[a-z][a-z0-9_-]*/(parts/[a-z0-9][a-z0-9-]*|addresses|check)\.json"
)
DAY = re.compile(r"\d{4}-\d\d-\d\d")


def problem_with_nights(entries: list) -> str | None:
    for number, entry in enumerate(entries, 1):
        nights = entry.get("nights", [entry]) if isinstance(entry, dict) else None
        if not isinstance(nights, list):
            return f"Entry {number} is not a hall with a list of `nights`."
        for night in nights:
            if not isinstance(night, dict) or not night.get("name"):
                return f"Entry {number} has a night without a `name`."
            try:
                day = night["date"]
                date.fromisoformat(day if DAY.fullmatch(day) else "")
            except (KeyError, TypeError, ValueError):
                return (
                    f"Entry {number}, {night['name']!r}: `date` must be a real day "
                    "as YYYY-MM-DD. Leave the night out if the page gives none."
                )
    return None


def problem_with(path: str, content: str) -> str | None:
    """Why this write is refused, or None."""
    try:
        inside = Path(path).resolve().relative_to(WORK).as_posix()
    except ValueError:
        inside = ""
    allowed = ALLOWED.fullmatch(inside)
    if not allowed:
        return (
            "Refused: you may only write <your folder>/<part>-<hall or site>.json, in "
            "small letters, digits and hyphens, or the addresses.json or check.json "
            "your message asks for."
        )
    try:
        entries = json.loads(content)
    except ValueError as error:
        return f"Not valid JSON: {error}. Correct it and write the file again."
    if not isinstance(entries, list):
        return "The file must be a JSON list. Correct it and write the file again."
    return problem_with_nights(entries) if "/parts/" in inside else None


def main() -> int:
    # UTF-8 both ways: Windows would read and write the names in its own code page.
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        wanted = json.loads(sys.stdin.buffer.read())["tool_input"]
        problem = problem_with(wanted["file_path"], wanted["content"])
    except Exception as error:
        problem = f"Refused: the guard could not read this write ({error!r})."
    if problem:
        print(problem, file=sys.stderr)
    return 2 if problem else 0


if __name__ == "__main__":
    sys.exit(main())
