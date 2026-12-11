"""The discovery pipeline's flows: thin HTTP clients of the gateway, like
city_sweep.py, and the hand-run entry the make targets call.

A stage is started with one POST under /api/admin/search/discovery/, which
answers 202 with a job row; the flow polls GET /discovery/runs/{id} until
the job leaves "running" and keeps the summary as a markdown artifact. The
evaluation is one GET. `python -m flows.city_discovery <stage> --city bergamo`
runs the same calls without the Prefect runtime and prints the summary and
the budget line per provider (docs/plans/city-discovery-pipeline.md).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any

import httpx
from prefect import flow, task
from prefect.artifacts import create_markdown_artifact

try:
    from flows.auth import gateway_url, get_admin_jwt
except ImportError:  # loaded with flows/ itself on sys.path
    from auth import gateway_url, get_admin_jwt  # type: ignore[no-redef]

REQUEST_TIMEOUT = 60.0
POLL_INTERVAL = 10.0
# Consecutive polls that may fail on the wire or with a 5xx before giving up.
POLL_RETRIES = 6
# A first discovery of sixty searches, or a collect of a hundred posts with
# their flyers, stays well inside this.
DEADLINE = 2400.0
TERMINAL = ("done", "failed", "budget_stop")
BASE = "/api/admin/search/discovery"


def wait_for_run(
    gateway: str,
    run_id: str,
    jwt: str,
    interval: float = POLL_INTERVAL,
    deadline: float = DEADLINE,
) -> dict:
    """Poll the job row until it ends; a failed job raises with its error.

    A poll that fails on the wire or with a 5xx is retried: the job runs on
    in the service whatever one read of its row did, and the first Stage 2
    run was lost to a single SSL cut between the container and Supabase.
    """
    elapsed = 0.0
    flaky = 0
    while True:
        try:
            response = httpx.get(
                f"{gateway}{BASE}/runs/{run_id}",
                headers={"Authorization": f"Bearer {jwt}"},
                timeout=REQUEST_TIMEOUT,
            )
            response.raise_for_status()
        except (httpx.TransportError, httpx.HTTPStatusError) as e:
            status = getattr(getattr(e, "response", None), "status_code", None)
            if status is not None and status < 500:
                raise
            flaky += 1
            if flaky > POLL_RETRIES:
                raise
            time.sleep(interval)
            elapsed += interval
            continue
        flaky = 0
        run: dict = response.json()
        status = run.get("status")
        if status == "failed":
            raise RuntimeError(
                f"run {run_id} failed: {run.get('error') or 'no error recorded'}"
            )
        if status in TERMINAL:
            return run
        if elapsed >= deadline:
            raise TimeoutError(f"run {run_id} still '{status}' after {int(deadline)}s")
        time.sleep(interval)
        elapsed += interval


@task(retries=1, retry_delay_seconds=120, timeout_seconds=3000)
def run_stage(path: str, body: dict) -> dict:
    """Start one stage and wait for its job row; the row back."""
    gateway = gateway_url()
    jwt = get_admin_jwt()
    response = httpx.post(
        f"{gateway}{BASE}/{path}",
        json=body,
        headers={"Authorization": f"Bearer {jwt}"},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    return wait_for_run(gateway, response.json()["run_id"], jwt)


@task(retries=1, retry_delay_seconds=60, timeout_seconds=300)
def run_eval(city: str, days: int, week: bool) -> dict:
    gateway = gateway_url()
    jwt = get_admin_jwt()
    response = httpx.get(
        f"{gateway}{BASE}/eval",
        params={"city": city, "days": days, "week": str(week).lower()},
        headers={"Authorization": f"Bearer {jwt}"},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    return response.json()


def render(stage: str, run: dict) -> str:
    """The job's summary as the artifact and the terminal print it."""
    result = run.get("result") or {}
    lines = [
        f"# {stage} — {run.get('city_profile', '?')} — {run.get('status', '?')}",
        "",
    ]
    budget = result.get("budget")
    for line in [budget] if isinstance(budget, str) else budget or []:
        lines.append(f"- {line}")
    extract = result.get("extract") or {}
    for line in extract.get("budget") or []:
        lines.append(f"- {line}")
    # A collect job counts its sources (an int); a profile job lists them.
    skip = {"budget", "extract", "pairs", "new_names", "run_ids", "seeded"}
    facts = {
        k: v
        for k, v in result.items()
        if k not in skip and not isinstance(v, (dict, list))
    }
    if facts:
        lines += ["", "| what | value |", "| --- | --- |"]
        lines += [f"| {k} | {v} |" for k, v in facts.items()]
    if extract:
        lines += ["", "| extract | value |", "| --- | --- |"]
        lines += [
            f"| {k} | {v} |"
            for k, v in extract.items()
            if not isinstance(v, (dict, list))
        ]
    if result.get("new_names"):
        lines += ["", "new sources: " + ", ".join(result["new_names"])]
    if isinstance(result.get("sources"), list):
        lines += ["", "| source | status | chosen | why |", "| --- | --- | --- | --- |"]
        lines += [
            f"| {s.get('name')} | {s.get('status')} | {', '.join(s.get('chosen') or [])} | {s.get('reason', '')} |"
            for s in result["sources"]
        ]
    if run.get("error"):
        lines += ["", f"error: {run['error']}"]
    return "\n".join(lines) + "\n"


@flow(name="discover-city")
def discover_city(
    city: str = "bergamo", mode: str = "review", cap: int | None = None
) -> dict:
    """Stage 1: 1a `intense` the first time, 1b `review` every two months."""
    body: dict[str, Any] = {"city": city, "mode": mode}
    if cap:
        body["cap"] = cap
    run = run_stage("discover", body)
    create_markdown_artifact(key=f"discover-{city}", markdown=render("discover", run))
    return run.get("result") or {}


@flow(name="profile-city")
def profile_city(
    city: str = "bergamo", cap: int | None = None, websites: bool = False
) -> dict:
    """Stage 2: each unchecked source's channels, found and chosen; with
    `websites`, the known websites re-checked for their agenda page."""
    body: dict[str, Any] = {"city": city}
    if cap:
        body["cap"] = cap
    if websites:
        body["websites"] = True
    run = run_stage("profile", body)
    create_markdown_artifact(key=f"profile-{city}", markdown=render("profile", run))
    return run.get("result") or {}


@flow(name="collect-city")
def collect_city(city: str = "bergamo", cap: int | None = None) -> dict:
    """Stages 3 and 4: the new posts of every active source into the review queue."""
    body: dict[str, Any] = {"city": city}
    if cap:
        body["cap"] = cap
    run = run_stage("collect", body)
    create_markdown_artifact(key=f"collect-{city}", markdown=render("collect", run))
    return run.get("result") or {}


@flow(name="agendas-city")
def agendas_city(city: str = "bergamo", cap: int | None = None) -> dict:
    """Stage 3b: every active source's dated web agenda into the review queue."""
    body: dict[str, Any] = {"city": city}
    if cap:
        body["cap"] = cap
    run = run_stage("agendas", body)
    create_markdown_artifact(key=f"agendas-{city}", markdown=render("agendas", run))
    return run.get("result") or {}


@flow(name="evaluate-city")
def evaluate_city(city: str = "bergamo", days: int = 7, week: bool = True) -> dict:
    """Stage 5: the numbers and the weekly improvement summary."""
    result = run_eval(city, days, week)
    create_markdown_artifact(
        key=f"evaluate-{city}", markdown="\n".join(result.get("lines") or []) + "\n"
    )
    return result


def main(argv: list[str] | None = None) -> int:
    """The make targets: the same calls, no Prefect runtime, the summary printed."""
    parser = argparse.ArgumentParser(prog="flows.city_discovery")
    parser.add_argument(
        "stage", choices=("discover", "profile", "collect", "agendas", "eval", "prune")
    )
    parser.add_argument("--city", default="bergamo")
    parser.add_argument(
        "--mode", choices=("intense", "review", "extend"), default="review"
    )
    parser.add_argument("--cap", type=int, default=None)
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--week", action="store_true")
    parser.add_argument(
        "--websites",
        action="store_true",
        help="profile: re-check the known websites for their agenda page only",
    )
    parser.add_argument(
        "--json", action="store_true", help="print the whole result as JSON"
    )
    args = parser.parse_args(argv)
    if args.stage == "prune":
        gateway = gateway_url()
        response = httpx.post(
            f"{gateway}{BASE}/prune",
            json={"city": args.city},
            headers={"Authorization": f"Bearer {get_admin_jwt()}"},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        print(json.dumps(response.json(), indent=2, ensure_ascii=False))
        return 0
    if args.stage == "eval":
        result = run_eval.fn(args.city, args.days, args.week)
        print(
            json.dumps(result, indent=2, ensure_ascii=False)
            if args.json
            else "\n".join(result.get("lines") or [])
        )
        return 0
    body: dict[str, Any] = {"city": args.city}
    if args.stage == "discover":
        body["mode"] = args.mode
    if args.stage == "profile" and args.websites:
        body["websites"] = True
    if args.cap:
        body["cap"] = args.cap
    run = run_stage.fn(args.stage, body)
    print(
        json.dumps(run, indent=2, ensure_ascii=False)
        if args.json
        else render(args.stage, run)
    )
    return 0 if run.get("status") != "failed" else 1


if __name__ == "__main__":
    sys.exit(main())
