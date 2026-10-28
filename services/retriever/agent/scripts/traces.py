"""Pull production traces into the local Phoenix, then send its costs back.

`make traces` (docs/plans/production-tracing.md). Production posts OTLP to the
gateway, which keeps each batch untouched in Supabase `trace_batches`. This
replays every batch into the Phoenix on this machine under `prod-<project>`,
so production and local runs stay apart, deletes what Phoenix took, and
writes Phoenix's daily cost per laiive project into `daily_costs` for the
admin console.

A batch Phoenix refuses stays in Supabase for the next run (the cron drops it
after 30 days). Run from services/retriever, Phoenix up (`make phoenix`):

    uv run --no-sync python -m agent.scripts.traces
"""

import argparse
import base64
import gzip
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

    loaded, failed = pull(supabase, phoenix)
    print(f"{loaded} batches loaded into Phoenix, {failed} left for the next run")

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
