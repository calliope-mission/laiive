"""Post the newest eval run into Supabase `eval_runs` (make evals).

`pytest --eval-runs` (tests/eval_runs.py) leaves evals/runs/<stamp>.json, one
row per suite. This posts that file and prints the summary the admin console's
AI tab will show (docs/plans/admin-metrics.md). A file Supabase refused stays
on disk for a second try. Run from services/retriever:

    uv run --no-sync python -m agent.scripts.eval_runs [--file path] [--dry-run]
"""

import argparse
import json
from pathlib import Path

import httpx

from config import settings

RUNS_DIR = Path(__file__).resolve().parents[2] / "evals" / "runs"

_http = httpx.Client(timeout=30.0)


def newest(directory: Path = RUNS_DIR) -> Path | None:
    files = sorted(directory.glob("*.json")) if directory.is_dir() else []
    return files[-1] if files else None


def summary(rows: list[dict]) -> str:
    lines = []
    for row in rows:
        version = row.get("prompt_version") or "-"
        model = row.get("model") or "-"
        lines.append(
            f"{row['suite']}: {row['passed']} passed, {row['failed']} failed, "
            f"{row['xfailed']} known gaps, {row['skipped']} skipped "
            f"({version}, {model})"
        )
    return "\n".join(lines)


def post(
    rows: list[dict], table: str = "eval_runs", on_conflict: str | None = None
) -> None:
    """The plain PostgREST insert. With `on_conflict` (the columns of a unique
    key) a row already there is skipped, so a second post of the same file is
    harmless (the model bench's runs)."""
    if not settings.supabase_url:
        raise SystemExit("SUPABASE_URL is empty: nothing posted")
    key = settings.supabase_service_role_key
    url = settings.supabase_url.rstrip("/") + f"/rest/v1/{table}"
    prefer = "return=minimal"
    if on_conflict:
        url += f"?on_conflict={on_conflict}"
        prefer += ",resolution=ignore-duplicates"
    response = _http.post(
        url,
        headers={"apikey": key, "Authorization": f"Bearer {key}", "Prefer": prefer},
        json=rows,
    )
    if response.status_code not in (200, 201):
        raise SystemExit(
            f"{table} insert failed: {response.status_code} {response.text[:300]}"
        )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, help="a run file; default: the newest")
    parser.add_argument("--dry-run", action="store_true", help="print, post nothing")
    args = parser.parse_args(argv)
    path = args.file or newest()
    if path is None:
        raise SystemExit("no run file in evals/runs: run pytest --eval-runs first")
    rows = json.loads(path.read_text(encoding="utf-8"))
    print(f"{path.name}\n{summary(rows)}")
    if args.dry_run:
        return
    post(rows)
    print(f"posted {len(rows)} rows to eval_runs")


if __name__ == "__main__":
    main()
