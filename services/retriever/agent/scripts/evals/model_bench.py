"""The model bench (docs/plans/done/model-bench.md): each role's eval suites over
many models through OpenRouter, a few repeats each. Run from services/retriever:

    uv run --no-sync python -m agent.scripts.evals.model_bench [run] [--roles composer]
        [--models vendor/a,vendor/b] [--repeats 3] [--max-usd 2] [--with-turns]
        [--dry-run] [--list] [--resume]
    uv run --no-sync python -m agent.scripts.evals.model_bench post [--dir path] [--dry-run]

`make bench` wraps both around the frozen graph. The models are in
evals/models.toml. One pytest per (role, model, repeat): that role's
*_MODEL is the slug and the other two are removed from the run's environment,
so they come from .env or config.py as in any eval run. Not `make evals`: the
Makefile's `-include .env` beats an environment variable of the same name.
tests/support/bench_plugin.py does the routing, timing, cost and the result file;
this script plans, checks, keeps the budget and posts.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tomllib
from datetime import date, datetime, timezone
from pathlib import Path

import httpx

from agent.scripts.evals import eval_runs

RETRIEVER = Path(__file__).resolve().parents[3]
BENCH_DIR = RETRIEVER / "evals" / "bench"
MODELS_FILE = RETRIEVER / "evals" / "models.toml"
CATALOG_URL = "https://openrouter.ai/api/v1/models"
TIMEOUT_S = 180

# role -> (setting, pytest args). The query-generation pick keeps the two
# generated-Cypher tests and leaves the safety cases out.
ROLES = {
    "classifier": (
        "CLASSIFIER_MODEL",
        ["tests/cases/test_classifier_cases.py", "tests/cases/test_clarifier_cases.py"],
    ),
    "query_builder": (
        "QUERY_BUILDER_MODEL",
        ["tests/cases/test_eval_cases.py", "-k", "generated_cypher"],
    ),
    "composer": ("COMPOSER_MODEL", ["tests/cases/test_composer_cases.py"]),
}
TURNS = "tests/cases/test_turn_cases.py"

# The columns of Supabase `model_bench_runs`: a result file's other keys
# (the raw calls, why it stopped) stay on disk.
COLUMNS = (
    "ran_at bench role model label reasoning repeat baseline git_sha prompt_version "
    "suites passed failed xfailed skipped calls errors timeouts empty invalid_json "
    "uncosted_calls prompt_tokens completion_tokens reasoning_tokens cached_tokens "
    "cost_usd price_in price_out latency_p50_ms latency_p95_ms ttft_p50_ms ttft_p95_ms "
    "providers harness_calls duration_ms partial cases"
).split()


# ── the config ───────────────────────────────────────────────────────────────


def load_models(path: Path = MODELS_FILE) -> tuple[dict, list[dict]]:
    """models.toml -> (defaults, models), with `reasoning` always a per-role
    table. A role typo or a slug without a vendor stops here, before a call."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    defaults = {"repeats": 3, "data_collection": "deny", **data.get("defaults", {})}
    models = []
    for entry in data.get("model", []):
        slug = entry.get("id", "")
        if "/" not in slug:
            raise SystemExit(
                f"{path.name}: {slug!r} is not an OpenRouter slug (vendor/model)"
            )
        roles = entry.get("roles", [])
        unknown = [r for r in roles if r not in ROLES]
        if unknown:
            raise SystemExit(f"{path.name}: {slug} has unknown roles {unknown}")
        reasoning = entry.get("reasoning", "default")
        if isinstance(reasoning, str):
            reasoning = {role: reasoning for role in roles}
        # true: every role it is tried on; or the roles it is production for.
        baseline = entry.get("baseline", False)
        baseline = list(roles) if baseline is True else list(baseline or [])
        models.append(
            {
                "id": slug,
                "label": entry.get("label") or slug,
                "roles": roles,
                "reasoning": {role: reasoning.get(role, "default") for role in roles},
                "baseline": baseline,
                "note": entry.get("note", ""),
            }
        )
    return defaults, models


def plan(
    models: list[dict],
    roles: list[str] | None = None,
    slugs: list[str] | None = None,
    repeats: int = 3,
) -> list[tuple[str, dict, int]]:
    """(role, model, repeat) in run order: role by role, each model's repeats
    together. `slugs` overrides the file: one not in it is tried on every
    asked role with default reasoning."""
    roles = roles or list(ROLES)
    if slugs:
        known = {m["id"]: m for m in models}
        models = [
            known.get(slug)
            or {
                "id": slug,
                "label": slug,
                "roles": list(roles),
                "reasoning": {r: "default" for r in roles},
                "baseline": [],
                "note": "from --models",
            }
            for slug in slugs
        ]
    return [
        (role, model, repeat)
        for role in roles
        for model in models
        if role in model["roles"]
        for repeat in range(1, repeats + 1)
    ]


# ── the preflight (free: a public list, no key) ──────────────────────────────


def fetch_catalog() -> dict[str, dict]:
    response = httpx.get(CATALOG_URL, timeout=30.0)
    response.raise_for_status()
    return {m["id"]: m for m in response.json()["data"]}


def price(entry: dict) -> tuple[float | None, float | None]:
    """Dollars per million tokens in and out, as OpenRouter lists them."""
    pricing = entry.get("pricing") or {}

    def per_million(key: str) -> float | None:
        try:
            return round(float(pricing[key]) * 1_000_000, 4)
        except (KeyError, TypeError, ValueError):
            return None

    return per_million("prompt"), per_million("completion")


def _expired(value, today: date) -> bool:
    if value in (None, ""):
        return False
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, timezone.utc).date() < today
    return str(value)[:10] < today.isoformat()


def preflight(
    planned: list[tuple[str, dict, int]],
    catalog: dict[str, dict],
    today: date | None = None,
) -> tuple[list[str], list[str]]:
    """(errors, warnings) for each role-model pair. An error is a run that
    would fail or lie; a warning is a run that would differ from what the
    file asks (a setting the model ignores)."""
    today = today or date.today()
    errors, warnings = [], []
    for (role, slug), model in {(r, m["id"]): m for r, m, _ in planned}.items():
        entry = catalog.get(slug)
        if entry is None:
            errors.append(f"{slug}: not on OpenRouter")
            continue
        if _expired(entry.get("expiration_date"), today):
            errors.append(f"{slug}: expired on {entry['expiration_date']}")
        elif entry.get("expiration_date"):
            warnings.append(f"{slug}: expires on {entry['expiration_date']}")
        params = entry.get("supported_parameters") or []
        effort = model["reasoning"][role]
        info = entry.get("reasoning") or {}
        if effort == "none" and info.get("mandatory"):
            errors.append(f"{slug} ({role}): reasoning is mandatory, it refuses 'none'")
        elif effort != "default" and "reasoning" not in params:
            warnings.append(
                f"{slug} ({role}): takes no reasoning setting, '{effort}' ignored"
            )
        elif effort != "default" and effort not in info.get(
            "supported_efforts", [effort]
        ):
            warnings.append(
                f"{slug} ({role}): '{effort}' is not among {info['supported_efforts']}"
            )
        elif effort != "default" and "supported_efforts" not in info:
            warnings.append(
                f"{slug} ({role}): lists no efforts, '{effort}' may be ignored"
            )
        if role == "classifier" and "response_format" not in params:
            warnings.append(f"{slug}: no response_format, the classifier asks for JSON")
        if "temperature" not in params:
            warnings.append(
                f"{slug} ({role}): ignores temperature, runs at its default"
            )
    return errors, warnings


# ── a run ────────────────────────────────────────────────────────────────────


def pytest_args(role: str, with_turns: bool) -> list[str]:
    args = list(ROLES[role][1])
    if role == "composer" and with_turns:
        args.insert(1, TURNS)
    return args


def child_env(role: str, slug: str, job_file: Path, calls_file: Path) -> dict[str, str]:
    """The run's environment: the role under test set to the slug, the other
    roles removed so .env or config.py supply them, never a leftover export.
    The role's own *_REASONING is emptied: the slug's effort travels in the
    plugin's extra_body, and config's would be production's, not the slug's."""
    env = {
        k: v for k, v in os.environ.items() if k not in {s for s, _ in ROLES.values()}
    }
    env[ROLES[role][0]] = slug
    env[ROLES[role][0].replace("_MODEL", "_REASONING")] = ""
    env["BENCH_JOB"] = str(job_file)
    env["BENCH_CALLS_FILE"] = str(calls_file)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def base_name(role: str, slug: str, repeat: int) -> str:
    return f"{role}__{slug.replace('/', '_')}__r{repeat}"


def load_result(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def logged_cost(calls_file: Path) -> float:
    """What a run that left no result spent, read off its call log."""
    try:
        lines = calls_file.read_text(encoding="utf-8").splitlines()
    except OSError:
        return 0.0
    return sum(json.loads(line).get("usd") or 0.0 for line in lines if line.strip())


def newest_dir(directory: Path = BENCH_DIR) -> Path | None:
    dirs = (
        sorted(p for p in directory.iterdir() if p.is_dir())
        if directory.is_dir()
        else []
    )
    return dirs[-1] if dirs else None


def run_one(job: dict, out: Path, with_turns: bool) -> tuple[dict | None, float]:
    """One pytest run; (its result or None if it died, what it spent)."""
    base = base_name(job["role"], job["model"], job["repeat"])
    job_file, calls_file = out / f"{base}.job", out / f"{base}.calls.jsonl"
    result_file = out / f"{base}.json"
    job["result_file"] = str(result_file)
    job_file.write_text(json.dumps(job, indent=1), encoding="utf-8")
    calls_file.unlink(missing_ok=True)
    result_file.unlink(missing_ok=True)
    command = [
        sys.executable,  # the venv's Python: what `uv run --no-sync python` runs
        "-m",
        "pytest",
        "-q",
        "-p",
        "no:cacheprovider",
        f"--timeout={TIMEOUT_S}",
        "--bench",
        *pytest_args(job["role"], with_turns),
    ]
    with (out / f"{base}.log").open("w", encoding="utf-8") as log:
        subprocess.run(
            command,
            cwd=RETRIEVER,
            env=child_env(job["role"], job["model"], job_file, calls_file),
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
        )
    result = load_result(result_file)
    return result, (result["cost_usd"] if result else logged_cost(calls_file))


def line(result: dict) -> str:
    scored = result["passed"] + result["failed"] + result["xfailed"]
    p50 = result["latency_p50_ms"]
    ttft = (
        f", first token p50 {result['ttft_p50_ms']} ms" if result["ttft_p50_ms"] else ""
    )
    return (
        f"{result['passed']}/{scored} pass, {result['calls']} calls, "
        f"{result['errors']} errors, p50 {p50 if p50 is not None else '-'} ms{ttft}"
    )


def run(args, out_dir: Path = BENCH_DIR) -> int:
    defaults, models = load_models(Path(args.config))
    roles = args.roles.split(",") if args.roles else None
    unknown = [r for r in roles or [] if r not in ROLES]
    if unknown:
        raise SystemExit(f"unknown roles {unknown}: pick from {list(ROLES)}")
    slugs = args.models.split(",") if args.models else None
    repeats = args.repeats or defaults["repeats"]
    planned = plan(models, roles, slugs, repeats)

    if args.list:
        for model in models:
            efforts = ", ".join(f"{r} {e}" for r, e in model["reasoning"].items())
            flag = (
                f"  baseline {','.join(model['baseline'])}" if model["baseline"] else ""
            )
            print(
                f"{model['id']}  {model['label']}  [{efforts}]{flag}  {model['note']}"
            )
        return 0
    if not planned:
        raise SystemExit("nothing planned: no model in the file has those roles")

    catalog = fetch_catalog()
    errors, warnings = preflight(planned, catalog)
    from config import settings

    if not settings.openrouter_api_key:
        (warnings if args.dry_run else errors).append(
            "OPENROUTER_API_KEY is not set in the root .env"
        )
    needs_graph = any(r == "query_builder" for r, _, _ in planned) or (
        args.with_turns and any(r == "composer" for r, _, _ in planned)
    )
    if needs_graph:
        from tests.support import graph_fixture

        if not graph_fixture.reachable():
            (warnings if args.dry_run else errors).append(
                "the frozen graph is down (make test-graph-up): query generation and "
                "turns need it"
            )

    pairs = len({(r, m["id"]) for r, m, _ in planned})
    print(
        f"plan: {len(planned)} pytest runs ({pairs} role-model pairs, up to {repeats} "
        f"repeats), budget ${args.max_usd:.2f}"
    )
    for role in ROLES:
        rows = {m["id"]: m for r, m, _ in planned if r == role}
        if not rows:
            continue
        print(
            f"\n{role} ({ROLES[role][0]}): {' '.join(pytest_args(role, args.with_turns))}"
        )
        for slug, model in rows.items():
            p_in, p_out = price(catalog.get(slug, {}))
            prices = f"${p_in}/${p_out} per M" if p_in is not None else "no price"
            flag = "  baseline" if role in model["baseline"] else ""
            print(f"  {slug}  {prices}  reasoning {model['reasoning'][role]}{flag}")
    for warning in warnings:
        print(f"warning: {warning}")
    for error in errors:
        print(f"error: {error}")
    if errors:
        return 1
    if args.dry_run:
        return 0

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = (newest_dir(out_dir) if args.resume else None) or out_dir / stamp
    out.mkdir(parents=True, exist_ok=True)
    print(f"\nresults in {out}")
    spent = 0.0
    for i, (role, model, repeat) in enumerate(planned, 1):
        tag = f"[{i}/{len(planned)}] {role} {model['id']} r{repeat}"
        done = load_result(out / f"{base_name(role, model['id'], repeat)}.json")
        if args.resume and done and not done["partial"]:
            print(f"{tag}: done before, skipped")
            continue
        left = args.max_usd - spent
        if left <= 0:
            print(f"budget spent (${spent:.4f}): stopping before {tag}")
            break
        p_in, p_out = price(catalog[model["id"]])
        job = {
            "bench": out.name,
            "role": role,
            "model": model["id"],
            "label": model["label"],
            "reasoning": model["reasoning"][role],
            "repeat": repeat,
            "baseline": role in model["baseline"],
            "data_collection": defaults["data_collection"],
            "budget_usd": left,
            "price_in": p_in,
            "price_out": p_out,
        }
        result, cost = run_one(job, out, args.with_turns)
        spent += cost
        if result is None:
            print(f"{tag}: no result (see its .log), ${cost:.4f}, total ${spent:.4f}")
            continue
        print(f"{tag}: {line(result)}, ${cost:.4f}, total ${spent:.4f}")
        if result["partial"]:
            print(f"stopped: {result.get('stopped') or 'the run was interrupted'}")
            break
    print(
        f"spent ${spent:.4f}; post with: python -m agent.scripts.evals.model_bench post"
    )
    return 0


# ── the post ─────────────────────────────────────────────────────────────────


def rows_of(directory: Path) -> list[dict]:
    rows = []
    for path in sorted(directory.glob("*.json")):
        result = load_result(path)
        if result is not None:
            rows.append({column: result.get(column) for column in COLUMNS})
    return rows


def post(args, out_dir: Path = BENCH_DIR) -> int:
    directory = Path(args.dir) if args.dir else newest_dir(out_dir)
    if directory is None:
        raise SystemExit("no bench folder in evals/bench: run the bench first")
    rows = rows_of(directory)
    print(f"{directory.name}: {len(rows)} runs")
    for row in rows:
        flag = " (partial)" if row["partial"] else ""
        print(
            f"  {row['role']} {row['model']} r{row['repeat']}: ${row['cost_usd']:.4f}{flag}"
        )
    if args.dry_run or not rows:
        return 0
    # A refusal exits with the files untouched, for a second try; a re-post
    # skips the rows already stored (unique on bench, role, model, repeat).
    eval_runs.post(
        rows, table="model_bench_runs", on_conflict="bench,role,model,repeat"
    )
    print(f"posted {len(rows)} rows to model_bench_runs")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("command", nargs="?", default="run", choices=["run", "post"])
    parser.add_argument("--config", default=str(MODELS_FILE), help="the models file")
    parser.add_argument("--roles", help="comma list: classifier,query_builder,composer")
    parser.add_argument(
        "--models", help="comma list of OpenRouter slugs; overrides the file"
    )
    parser.add_argument(
        "--repeats", type=int, help="runs per model (default: the file's)"
    )
    parser.add_argument(
        "--max-usd", type=float, default=2.00, help="stop past this spend"
    )
    parser.add_argument(
        "--with-turns", action="store_true", help="composer also runs turns"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="plan / print, no paid call"
    )
    parser.add_argument("--list", action="store_true", help="the models in the file")
    parser.add_argument("--resume", action="store_true", help="finish the newest bench")
    parser.add_argument("--dir", help="post: a bench folder; default the newest")
    args = parser.parse_args(argv)
    return post(args) if args.command == "post" else run(args)


if __name__ == "__main__":
    sys.exit(main())
