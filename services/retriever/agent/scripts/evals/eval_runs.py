"""Post the newest eval run into Supabase `eval_runs` (make evals).

`pytest --eval-runs` (tests/support/eval_collector.py) leaves evals/runs/<stamp>.json, one
row per suite, and <stamp>.experiment.json, their parent row in
`experiment_runs` (tests/support/manifest.py). This posts the parent first, then the
suites, and prints the summary the admin console's AI tab will show
(docs/plans/done/admin-metrics.md). Both files stay on disk, so a refused post can be
tried again; the parent's second post is skipped. A run whose suites are stored
already is refused: `make evals` posts even when pytest crashed, and the newest
file is then an older run. Run from services/retriever:

    uv run --no-sync python -m agent.scripts.evals.eval_runs [--file path] [--dry-run]
"""

import argparse
import json
from pathlib import Path

import httpx

from config import settings

RUNS_DIR = Path(__file__).resolve().parents[3] / "evals" / "runs"
EXPERIMENT = ".experiment.json"

_http = httpx.Client(timeout=30.0)


def newest(directory: Path = RUNS_DIR) -> Path | None:
    files = sorted(directory.glob("*.json")) if directory.is_dir() else []
    files = [path for path in files if not path.name.endswith(EXPERIMENT)]
    return files[-1] if files else None


def describe(experiment: dict) -> str:
    label = f" ({experiment['label']})" if experiment.get("label") else ""
    return (
        f"experiment {experiment['id']}{label}: setup {experiment['setup_hash'][:12]}"
        + (", dirty tree" if experiment.get("dirty") else "")
        + (", partial" if experiment.get("partial") else "")
    )


def spend(cases: list[dict]) -> str:
    """E4's sums over some cases: model calls, tokens, dollars, the language
    detector's dollars apart, the test bodies' time. Not stored: `eval_runs`
    has no column for them, and `cases` holds what they add up from."""

    def total(read) -> float:
        return sum(read(case) or 0 for case in cases)

    calls = int(total(lambda c: c.get("calls")))
    harness = total(lambda c: c.get("harness", {}).get("usd"))
    uncosted = int(total(lambda c: c.get("uncosted_calls")))
    ms = total(lambda c: c.get("ms"))
    parts = []
    if calls:
        prompt = int(total(lambda c: c.get("tokens", {}).get("prompt")))
        out = int(total(lambda c: c.get("tokens", {}).get("completion")))
        usd = total(lambda c: c.get("usd"))
        parts.append(f"{calls} calls, {prompt:,} in / {out:,} out, ${usd:.4f}")
    if uncosted:
        parts.append(f"uncosted calls: {uncosted}")
    if harness:
        parts.append(f"+${harness:.4f} harness")
    if ms:
        parts.append(f"{ms / 1000:.1f} s")
    return ", ".join(parts)


def summary(rows: list[dict]) -> str:
    lines = []
    for row in rows:
        version = row.get("prompt_version") or "-"
        model = row.get("model") or "-"
        spent = spend(row["cases"]) if row.get("cases") else ""
        lines.append(
            f"{row['suite']}: {row['passed']} passed, {row['failed']} failed, "
            f"{row['xfailed']} known gaps, {row['skipped']} skipped "
            f"({version}, {model})" + (f" | {spent}" if spent else "")
        )
    cases = [case for row in rows for case in row.get("cases", [])]
    if any("ms" in case for case in cases):  # a run file from E4 on
        if not any(case.get("calls") for case in cases):
            lines.append("run: no model calls counted (untraced: was Phoenix up?)")
        else:
            lines.append(f"run: {spend(cases)}")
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


def stored(experiment_id: str) -> bool:
    """Whether `eval_runs` already holds this run's suites."""
    if not settings.supabase_url:
        raise SystemExit("SUPABASE_URL is empty: nothing posted")
    key = settings.supabase_service_role_key
    response = _http.get(
        settings.supabase_url.rstrip("/") + "/rest/v1/eval_runs",
        params={"experiment_id": f"eq.{experiment_id}", "select": "id", "limit": "1"},
        headers={"apikey": key, "Authorization": f"Bearer {key}"},
    )
    if response.status_code != 200:
        raise SystemExit(
            f"eval_runs read failed: {response.status_code} {response.text[:300]}"
        )
    return bool(response.json())


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, help="a run file; default: the newest")
    parser.add_argument("--dry-run", action="store_true", help="print, post nothing")
    args = parser.parse_args(argv)
    path = args.file or newest()
    if path is None:
        raise SystemExit("no run file in evals/runs: run pytest --eval-runs first")
    rows = json.loads(path.read_text(encoding="utf-8"))
    # A run file from before X2 has no parent and its rows no experiment_id.
    parent = path.with_name(path.stem + EXPERIMENT)
    experiment = (
        json.loads(parent.read_text(encoding="utf-8")) if parent.exists() else None
    )
    if experiment and not args.dry_run and stored(experiment["id"]):
        raise SystemExit(
            f"{path.name} is already in eval_runs: nothing posted. "
            "If you just ran the evals, they crashed before writing a run file"
        )
    print(f"{path.name}\n{summary(rows)}")
    if experiment:
        print(describe(experiment))
    if args.dry_run:
        return
    if experiment:
        post([experiment], table="experiment_runs", on_conflict="id")
        print(f"posted experiment {experiment['id']}")
    post(rows)
    print(f"posted {len(rows)} rows to eval_runs")


if __name__ == "__main__":
    main()
