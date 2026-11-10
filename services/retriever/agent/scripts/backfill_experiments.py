"""Backfill, once: an experiment row for every eval run posted before X2 (X3 of
docs/plans/evals-and-monitoring.md), so the Experiments timeline starts on
2026-10-30 and not at E3.

The suite rows in Supabase `eval_runs` with no experiment_id are grouped by
their `ran_at` (a run's rows share one). The run's id is the stamp of its file
in evals/runs when one is left, or a stamp made from `ran_at`. Its manifest is
rebuilt from the run's git sha with `git show`: the prompt constants, the
dataset files and the config defaults at that commit, and each suite row's own
model. Reasoning effort, temperature and the dirty flag cannot be rebuilt and
say null; the row is marked `backfilled`. An old run file whose rows never
reached `eval_runs` (2026-10-30's) is posted with its experiment.

A dry run unless `--post`: it prints each experiment, what changed from the
one before (C commit, M model, P prompt, D dataset, S setting) and how many
rows it takes. `--post` writes experiment_runs, then sets each run's eval_runs
rows' experiment_id; a second run finds nothing left to do. Run from
services/retriever:

    uv run --no-sync python -m agent.scripts.backfill_experiments --runs DIR [--post]
"""

import argparse
import ast
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from agent.scripts import eval_runs
from config import settings
from tests import manifest

REPO = manifest.RETRIEVER.parents[1]
DATASETS = "services/retriever/evals/datasets/"
# Role -> the suite whose row names its model.
SUITE_OF = {
    "classifier": "classifier",
    "clarifier": "clarifier",
    "query_builder": "query_generation",
    "composer": "answer_quality",
}


def git(*args: str) -> str | None:
    out = subprocess.run(
        ["git", "-C", str(REPO), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return out.stdout if out.returncode == 0 else None


def show(sha: str, path: str) -> str | None:
    """A file (repo-relative) as it was at a commit; None when it was not there."""
    return git("show", f"{sha}:{path}")


def constants(source: str | None) -> dict:
    """The literal assignments at module and class level of a Python file:
    `NAME = "..."`, `field: int = 50`, and a pydantic `Field("default", ...)`'s
    default. An f-string or an expression is not a constant and is left out."""
    if source is None:
        return {}
    tree = ast.parse(source)
    nodes = list(tree.body) + [
        node for top in tree.body if isinstance(top, ast.ClassDef) for node in top.body
    ]
    found: dict = {}
    for node in nodes:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target, value = node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            target, value = node.target, node.value
        else:
            continue
        if not isinstance(target, ast.Name):
            continue
        if isinstance(value, ast.Call) and value.args:
            value = value.args[0]
        try:
            found[target.id] = ast.literal_eval(value)
        except (ValueError, TypeError, SyntaxError):
            pass
    return found


def rebuild(sha: str, models: dict[str, str]) -> dict:
    """The manifest of a run at `sha` whose suite rows named `models` (suite ->
    model); a role with no row of its own takes the config default."""
    config = constants(show(sha, "services/retriever/config.py"))
    language = constants(show(sha, "services/shared/laiive_shared/language.py"))
    rule = language.get("DETECTION_RULE", "")
    roles = {}
    for name, (module, version, prompt, model) in manifest.PROMPTS.items():
        found = constants(
            show(sha, "services/retriever/" + module.replace(".", "/") + ".py")
        )
        template = found.get(prompt)
        roles[name] = {
            "prompt_version": found.get(version),
            "prompt": manifest.prompt_text(template, rule)
            if isinstance(template, str)
            else None,
            "model": models.get(SUITE_OF[name]) or config.get(model),
            "reasoning": None,
            "temperature": None,
        }
    datasets = {}
    for path in (
        git("ls-tree", "-r", "--name-only", sha, "--", DATASETS) or ""
    ).split():
        name = path.removeprefix(DATASETS)
        text = show(sha, path)
        if name.count("/") == 1 and name.endswith(".json") and text is not None:
            datasets[name] = json.loads(text)
    return manifest.build(
        git_sha=sha,
        dirty=None,
        roles=roles,
        embeddings_model=models.get("retrieval_vector")
        or config.get("embeddings_model"),
        datasets=datasets,
        retrieval={name: config.get(name) for name in manifest.RETRIEVAL},
    )


def suites_at(sha: str) -> set[str]:
    """The suites `make evals` had at a commit, to tell a whole run from a part."""
    found = constants(show(sha, "services/retriever/tests/eval_runs.py"))
    return {entry[2] for entry in found.get("SUITES", ())}


def headers() -> dict:
    key = settings.supabase_service_role_key
    return {"apikey": key, "Authorization": f"Bearer {key}"}


def fetch() -> list[dict]:
    """Every suite row, linked or not: what is posted already, and what is not
    linked yet."""
    if not settings.supabase_url:
        raise SystemExit("SUPABASE_URL is empty: nothing to read")
    response = eval_runs._http.get(
        settings.supabase_url.rstrip("/") + "/rest/v1/eval_runs",
        params={
            "select": "id,ran_at,suite,model,git_sha,experiment_id",
            "order": "ran_at,id",
        },
        headers=headers(),
    )
    if response.status_code != 200:
        raise SystemExit(
            f"eval_runs read failed: {response.status_code} {response.text[:300]}"
        )
    return response.json()


def link(ids: list[int], stamp: str) -> None:
    response = eval_runs._http.patch(
        settings.supabase_url.rstrip("/") + "/rest/v1/eval_runs",
        params={"id": f"in.({','.join(map(str, ids))})"},
        headers={**headers(), "Prefer": "return=minimal"},
        json={"experiment_id": stamp},
    )
    if response.status_code not in (200, 204):
        raise SystemExit(
            f"eval_runs update failed: {response.status_code} {response.text[:300]}"
        )


def runs(rows: list[dict], directory: Path) -> list[dict]:
    """One run per `ran_at`, oldest first: its id (its file's stamp, or one
    made from `ran_at`) and the suite rows to link. A file from before X2 whose
    rows were never posted is a run too, `unposted`: its rows go with it."""
    posted = {datetime.fromisoformat(row["ran_at"]) for row in rows}
    grouped: dict[datetime, list[dict]] = {}
    for row in rows:
        if row.get("experiment_id") is None:
            grouped.setdefault(datetime.fromisoformat(row["ran_at"]), []).append(row)
    stamps: dict[datetime, str] = {}
    unposted: dict[datetime, dict] = {}
    files = sorted(directory.glob("*.json")) if directory.is_dir() else []
    for path in files:
        parent = path.with_name(path.stem + eval_runs.EXPERIMENT)
        if path.name.endswith(eval_runs.EXPERIMENT) or parent.exists():
            continue  # from X2 on: the poster's, with its own parent
        content = json.loads(path.read_text(encoding="utf-8"))
        for row in content:
            at = datetime.fromisoformat(row["ran_at"])
            stamps[at] = path.stem
            if at not in posted:
                unposted[at] = {"id": path.stem, "file": True, "rows": content}
    found = {
        at: {
            "id": stamps.get(at)
            or at.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
            "file": at in stamps,
            "rows": group,
        }
        for at, group in grouped.items()
    }
    found.update({at: {**run, "unposted": True} for at, run in unposted.items()})
    return [run for _, run in sorted(found.items())]


def experiment(run: dict) -> dict:
    sha = run["rows"][0]["git_sha"]
    models = {row["suite"]: row["model"] for row in run["rows"] if row.get("model")}
    partial = {row["suite"] for row in run["rows"]} < suites_at(sha)
    built = manifest.experiment(run["id"], rebuild(sha, models), None, partial)
    return {**built, "backfilled": True}


def changes(before: dict | None, after: dict) -> str:
    """What the timeline would mark between two manifests."""
    if before is None:
        return "first"
    marks = ["C"] if before["git_sha"] != after["git_sha"] else []
    old = before["roles"]
    models = [
        r for r, role in after["roles"].items() if old[r]["model"] != role["model"]
    ]
    if models:
        marks.append("M " + ", ".join(models))
    prompts = [
        f"{r} {old[r]['prompt_version']}>{role['prompt_version']}"
        if old[r]["prompt_version"] != role["prompt_version"]
        else f"{r} (no bump)"
        for r, role in after["roles"].items()
        if old[r]["prompt_sha256"] != role["prompt_sha256"]
    ]
    if prompts:
        marks.append("P " + ", ".join(prompts))
    datasets = [
        name
        for name, entry in after["datasets"].items()
        if before["datasets"].get(name) != entry
    ]
    if datasets:
        marks.append("D " + ", ".join(datasets))
    if (before["retrieval"], before["embeddings_model"]) != (
        after["retrieval"],
        after["embeddings_model"],
    ):
        marks.append("S")
    return "; ".join(marks) or "same setup"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--runs", type=Path, default=eval_runs.RUNS_DIR, help="the old run files"
    )
    parser.add_argument("--post", action="store_true", help="write (default: dry run)")
    args = parser.parse_args(argv)
    rows = fetch()
    found = runs(rows, args.runs)
    loose = sum(row.get("experiment_id") is None for row in rows)
    print(f"{loose} of {len(rows)} suite rows with no experiment; {len(found)} runs")
    planned: list[tuple[dict, dict]] = []
    before = None
    for run in found:
        shas = {row["git_sha"] for row in run["rows"]}
        sha = next(iter(shas))
        if (
            len(shas) != 1
            or not sha
            or show(sha, "services/retriever/config.py") is None
        ):
            print(
                f"{run['id']}: skipped, git sha {sorted(map(str, shas))} not one known commit"
            )
            continue
        row = experiment(run)
        source = "from ran_at"
        if run["file"]:
            source = (
                "file, never posted: rows posted too" if run.get("unposted") else "file"
            )
        print(
            f"{row['id']}  {sha}  {len(run['rows'])} rows  setup {row['setup_hash'][:12]}"
            f"  {source}"
            + ("  partial" if row["partial"] else "")
            + f"  | {changes(before, row['manifest'])}"
        )
        planned.append((row, run))
        before = row["manifest"]
    if not args.post:
        print("dry run: nothing written (--post writes)")
        return
    if not planned:
        return
    eval_runs.post(
        [row for row, _ in planned], table="experiment_runs", on_conflict="id"
    )
    for row, run in planned:
        if run.get("unposted"):
            eval_runs.post([{**r, "experiment_id": row["id"]} for r in run["rows"]])
        else:
            link([r["id"] for r in run["rows"]], row["id"])
    print(
        f"posted {len(planned)} experiments, "
        f"{sum(len(run['rows']) for _, run in planned)} suite rows linked or posted"
    )


if __name__ == "__main__":
    main()
