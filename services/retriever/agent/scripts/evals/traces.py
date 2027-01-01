"""Pull production traces into the local Phoenix, then send its costs back.

`make traces` (docs/plans/done/production-tracing.md). Production posts OTLP to the
gateway, which keeps each batch untouched in Supabase `trace_batches`. This
replays every batch into the Phoenix on this machine under `prod-<project>`,
so production and local runs stay apart, deletes what Phoenix took, and
writes Phoenix's daily cost per laiive project into `daily_costs` for the
admin console. What it loads, Phoenix deletes after 90 days.

A batch Phoenix refuses stays in Supabase for the next run (the cron drops it
after 30 days). Run from services/retriever, Phoenix up (`make phoenix`):

    uv run --no-sync python -m agent.scripts.evals.traces
"""

import argparse
import base64
import gzip
import re
from datetime import datetime, time, timedelta, timezone

import httpx
from google.protobuf import json_format
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
)

from config import settings

PROJECT_KEY = "openinference.project.name"
PREFIX = "prod-"
PAGE = 100

COSTS = """query ($start: DateTime!, $end: DateTime!) {
  projects { edges { node {
    name
    costSummary(timeRange: {start: $start, end: $end}) { total { cost tokens } }
  } } }
}"""


def replayable(row: dict) -> bytes:
    """A stored batch as protobuf for Phoenix, its projects renamed prod-*."""
    raw = base64.b64decode(row["body"])
    if row.get("content_encoding") == "gzip":
        raw = gzip.decompress(raw)
    request = ExportTraceServiceRequest()
    if "json" in (row.get("content_type") or ""):
        json_format.Parse(raw, request)
    else:
        request.ParseFromString(raw)
    for resource_spans in request.resource_spans:
        for attribute in resource_spans.resource.attributes:
            name = attribute.value.string_value
            if attribute.key == PROJECT_KEY and not name.startswith(PREFIX):
                attribute.value.string_value = PREFIX + name
    return request.SerializeToString()


def pull(supabase: httpx.Client, phoenix: httpx.Client) -> tuple[int, int]:
    loaded = failed = 0
    after = 0
    while True:
        rows = (
            supabase.get(
                "/trace_batches",
                params={
                    "select": "id,content_type,content_encoding,body",
                    "id": f"gt.{after}",
                    "order": "id",
                    "limit": PAGE,
                },
            )
            .raise_for_status()
            .json()
        )
        if not rows:
            return loaded, failed
        done = []
        for row in rows:
            after = row["id"]
            try:
                phoenix.post(
                    "/v1/traces",
                    content=replayable(row),
                    headers={"content-type": "application/x-protobuf"},
                ).raise_for_status()
                done.append(row["id"])
            except Exception as e:
                failed += 1
                print(f"batch {row['id']} not loaded: {e}")
        if done:
            supabase.delete(
                "/trace_batches", params={"id": f"in.({','.join(map(str, done))})"}
            ).raise_for_status()
            loaded += len(done)


# Dollars per million tokens in and out. The production models picked off the
# model bench (docs/plans/done/model-bench.md step 9): Haiku from Anthropic's list,
# the OpenAI two as OpenRouter lists them at OpenAI's price (2026-11-07).
# Phoenix ships without them and costs a span when it takes it, so they go in
# before the replay; a model with no price counts as $0 there. An eval run's
# per-case cost reads this table too (tests/support/eval_collector.py, E4), so two more
# follow at OpenAI's list price: the evals' language detector (Phoenix has it,
# so add_prices skips it) and the embedder (Phoenix lacks it and gains it).
# whisper-1 costs $0.006 a minute; laiive_shared.speech counts each second of a
# recording as one prompt token, so $100 a million "tokens" is that price.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "gpt-6-luna": (0.10, 0.50),
    "gpt-6.1-terra": (1.00, 5.00),
    "gpt-4o-mini-2024-07-18": (0.15, 0.60),
    "text-embedding-3-small": (0.02, 0.0),
    "whisper-1": (100.0, 0.0),
}
MODELS = "{ generativeModels(first: 1000) { edges { node { name } } } }"
CREATE_MODEL = """mutation ($input: CreateModelMutationInput!) {
  createModel(input: $input) { __typename }
}"""


def ask(phoenix: httpx.Client, query: str, variables: dict | None = None) -> dict:
    """One GraphQL call to Phoenix, which answers 200 to a query it refuses."""
    body = {"query": query, "variables": variables or {}}
    answer = phoenix.post("/graphql", json=body).raise_for_status().json()
    if answer.get("errors"):
        raise RuntimeError(answer["errors"][0]["message"])
    return answer["data"]


def add_prices(phoenix: httpx.Client) -> list[str]:
    """The PRICES Phoenix lacks, added as custom models; the names added."""
    edges = ask(phoenix, MODELS)["generativeModels"]["edges"]
    known = {edge["node"]["name"] for edge in edges}
    added = []
    for name, (p_in, p_out) in PRICES.items():
        if name in known:
            continue
        costs = [
            {"tokenType": "input", "kind": "PROMPT", "costPerMillionTokens": p_in},
            {
                "tokenType": "output",
                "kind": "COMPLETION",
                "costPerMillionTokens": p_out,
            },
        ]
        pattern = f"^{re.escape(name)}$"
        ask(
            phoenix,
            CREATE_MODEL,
            {"input": {"name": name, "namePattern": pattern, "costs": costs}},
        )
        added.append(name)
    return added


# What people wrote is in these traces, and the privacy page says 90 days
# (docs/plans/privacy-page.md). The laptop's Phoenix also holds the eval runs and
# other projects, so the limit is a policy of its own, never Phoenix's default.
POLICY = {
    "name": "laiive production: 90 days",
    "cronExpression": "0 3 * * *",
    "rule": {"maxDays": {"maxDays": 90}},
}
POLICIES = """{
  projects { edges { node { id name } } }
  projectTraceRetentionPolicies { edges { node {
    id name projects { edges { node { id } } }
  } } }
}"""
CREATE_POLICY = """mutation ($input: CreateProjectTraceRetentionPolicyInput!) {
  createProjectTraceRetentionPolicy(input: $input) { __typename }
}"""
PATCH_POLICY = """mutation ($input: PatchProjectTraceRetentionPolicyInput!) {
  patchProjectTraceRetentionPolicy(input: $input) { __typename }
}"""


def limit_traces(phoenix: httpx.Client) -> list[str]:
    """Put each production project under POLICY; the names newly put there."""
    found = ask(phoenix, POLICIES)
    production = {
        edge["node"]["id"]: edge["node"]["name"]
        for edge in found["projects"]["edges"]
        if edge["node"]["name"].startswith(f"{PREFIX}laiive")
    }
    policy = next(
        (
            edge["node"]
            for edge in found["projectTraceRetentionPolicies"]["edges"]
            if edge["node"]["name"] == POLICY["name"]
        ),
        None,
    )
    held = {e["node"]["id"] for e in policy["projects"]["edges"]} if policy else set()
    missing = [project for project in production if project not in held]
    if missing and policy:
        ask(
            phoenix,
            PATCH_POLICY,
            {"input": {"id": policy["id"], "addProjects": missing}},
        )
    elif missing:
        ask(phoenix, CREATE_POLICY, {"input": {**POLICY, "addProjects": missing}})
    return [production[project] for project in missing]


def daily_costs(phoenix: httpx.Client, days: int) -> list[dict]:
    """Phoenix's cost per laiive project and UTC day, for the last `days`."""
    now = datetime.now(timezone.utc)
    rows = []
    for back in range(days):
        day = (now - timedelta(days=back)).date()
        start = datetime.combine(day, time(), timezone.utc)
        answer = (
            phoenix.post(
                "/graphql",
                json={
                    "query": COSTS,
                    "variables": {
                        "start": start.isoformat(),
                        "end": (start + timedelta(days=1)).isoformat(),
                    },
                },
            )
            .raise_for_status()
            .json()
        )
        for edge in answer["data"]["projects"]["edges"]:
            node = edge["node"]
            total = node["costSummary"]["total"]
            if "laiive" in node["name"] and total["cost"]:
                rows.append(
                    {
                        "day": day.isoformat(),
                        "project": node["name"],
                        "cost_usd": round(total["cost"], 6),
                        "tokens": int(total["tokens"] or 0),
                        "updated_at": now.isoformat(),
                    }
                )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--phoenix", default="http://localhost:6006")
    parser.add_argument("--days", type=int, default=35)
    args = parser.parse_args()

    key = settings.supabase_service_role_key
    supabase = httpx.Client(
        base_url=settings.supabase_url.rstrip("/") + "/rest/v1",
        headers={"apikey": key, "Authorization": f"Bearer {key}"},
        timeout=60,
    )
    phoenix = httpx.Client(base_url=args.phoenix, timeout=60)

    if added := add_prices(phoenix):
        print(f"prices added to Phoenix: {', '.join(added)}")
    loaded, failed = pull(supabase, phoenix)
    print(f"{loaded} batches loaded into Phoenix, {failed} left for the next run")
    if limited := limit_traces(phoenix):
        print(f"deleted after 90 days from now on: {', '.join(limited)}")

    rows = daily_costs(phoenix, args.days)
    if rows:
        supabase.post(
            "/daily_costs",
            params={"on_conflict": "day,project"},
            json=rows,
            headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
        ).raise_for_status()
    month = sum(
        r["cost_usd"]
        for r in rows
        if r["day"] >= f"{datetime.now(timezone.utc):%Y-%m}-01"
    )
    print(f"{len(rows)} daily costs sent to the console; this month ${month:.2f}")


if __name__ == "__main__":
    main()
