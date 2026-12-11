"""PostToolUse hook: run `ruff format` on edited Python files under services/.

Reads the hook payload on stdin, extracts the edited file path, and formats it
if it is a .py file of one of the Python services.

The ruff it runs is the service's own: the one in `services/<svc>/.venv`, which
`uv sync` installs at the version the service's pyproject pins, the version the
commit hook and the gate run too. It used to take whatever `ruff` was on PATH.
On 2026-12-11 that was 0.11.2 against a pin of 0.4.9, and the hook re-wrapped
an assert twenty lines away from a one-line edit. A service that has no synced
venv is left alone: no formatting beats formatting in another version's style.

Formatting only -- deliberately NOT `ruff check --fix`. Autofix deletes an
import the instant it is momentarily unused, which mid-edit means before its
first use has been written. That has cost real time here; lint fixes belong at
commit time, where the whole change is visible at once.

Written as a script rather than a shell one-liner because `jq` is not installed
on this machine and the hook shell differs between platforms. Always exits 0 --
formatting is best-effort and must never block a tool call.
"""

import json
import os
import re
import subprocess
import sys

# The service folder is the first group: services/<svc>, wherever the repo is.
TARGET = re.compile(r"^(.*?services[\\/][^\\/]+)[\\/].*\.py$")


def _get(obj: object, key: str) -> object:
    return obj.get(key) if isinstance(obj, dict) else None


def _pinned_ruff(service: str) -> str | None:
    """The ruff inside the service's venv (Windows layout first, then POSIX)."""
    for parts in (("Scripts", "ruff.exe"), ("bin", "ruff")):
        candidate = os.path.join(service, ".venv", *parts)
        if os.path.isfile(candidate):
            return candidate
    return None


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0

    path = _get(_get(payload, "tool_response"), "filePath") or _get(
        _get(payload, "tool_input"), "file_path"
    )
    match = TARGET.search(path) if isinstance(path, str) else None
    if not match:
        return 0

    ruff = _pinned_ruff(match.group(1))
    if not ruff:
        return 0

    try:
        subprocess.run([ruff, "format", path], capture_output=True, timeout=30)
    except Exception:
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
