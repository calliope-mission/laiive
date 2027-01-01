"""agent.scripts.evals.traces: a stored batch comes back as protobuf, renamed prod-*."""

import base64
import json
import gzip

from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
)
from opentelemetry.proto.common.v1.common_pb2 import AnyValue, KeyValue

from agent.scripts.evals.traces import PROJECT_KEY, replayable


def _batch(project: str) -> ExportTraceServiceRequest:
    request = ExportTraceServiceRequest()
    spans = request.resource_spans.add()
    spans.resource.attributes.append(
        KeyValue(key=PROJECT_KEY, value=AnyValue(string_value=project))
    )
    spans.resource.attributes.append(
        KeyValue(key="service.name", value=AnyValue(string_value="retriever"))
    )
    spans.scope_spans.add().spans.add(name="turn", trace_id=b"t" * 16, span_id=b"s" * 8)
    return request


def _projects(raw: bytes) -> list[str]:
    request = ExportTraceServiceRequest()
    request.ParseFromString(raw)
    return [
        a.value.string_value
        for rs in request.resource_spans
        for a in rs.resource.attributes
        if a.key == PROJECT_KEY
    ]


def test_renames_the_project_and_keeps_the_spans():
    raw = _batch("laiive-retriever").SerializeToString()
    row = {
        "body": base64.b64encode(raw).decode(),
        "content_type": "application/x-protobuf",
    }
    out = replayable(row)
    assert _projects(out) == ["prod-laiive-retriever"]
    request = ExportTraceServiceRequest()
    request.ParseFromString(out)
    assert request.resource_spans[0].scope_spans[0].spans[0].name == "turn"


def test_a_gzipped_batch_is_opened_and_a_renamed_one_left_alone():
    raw = gzip.compress(_batch("prod-laiive-pusher").SerializeToString())
    row = {
        "body": base64.b64encode(raw).decode(),
        "content_type": "application/x-protobuf",
        "content_encoding": "gzip",
    }
    assert _projects(replayable(row)) == ["prod-laiive-pusher"]


def test_only_the_missing_prices_are_added():
    import httpx

    from agent.scripts.evals.traces import PRICES, add_prices

    created = []

    def phoenix(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if "createModel" in body["query"]:
            created.append(body["variables"]["input"])
            return httpx.Response(200, json={"data": {"createModel": {}}})
        known = [{"node": {"name": "gpt-6-luna"}}]
        return httpx.Response(
            200, json={"data": {"generativeModels": {"edges": known}}}
        )

    client = httpx.Client(
        base_url="http://phoenix", transport=httpx.MockTransport(phoenix)
    )
    added = add_prices(client)
    assert added == [name for name in PRICES if name != "gpt-6-luna"]
    haiku = created[0]
    assert haiku["namePattern"] == r"^claude\-haiku\-5\-5$"
    assert [c["costPerMillionTokens"] for c in haiku["costs"]] == [0.10, 0.50]


def _phoenix_with(policies: list[dict]):
    """A Phoenix with two production projects, the evals and somebody else's."""
    import httpx

    sent = []
    names = ["prod-laiive-retriever", "prod-laiive-pusher", "laiive-evals", "other"]

    def phoenix(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if "mutation" in body["query"]:
            sent.append(body["variables"]["input"])
            return httpx.Response(200, json={"data": {}})
        projects = [{"node": {"id": f"id-{name}", "name": name}} for name in names]
        data = {
            "projects": {"edges": projects},
            "projectTraceRetentionPolicies": {"edges": [{"node": p} for p in policies]},
        }
        return httpx.Response(200, json={"data": data})

    transport = httpx.MockTransport(phoenix)
    return httpx.Client(base_url="http://phoenix", transport=transport), sent


def _policy(name: str, *projects: str) -> dict:
    held = [{"node": {"id": f"id-{project}"}} for project in projects]
    return {"id": "policy", "name": name, "projects": {"edges": held}}


def test_only_production_traces_get_the_90_days():
    from agent.scripts.evals.traces import limit_traces

    client, sent = _phoenix_with([_policy("Default", "prod-laiive-retriever")])
    assert limit_traces(client) == ["prod-laiive-retriever", "prod-laiive-pusher"]
    (created,) = sent
    assert created["rule"] == {"maxDays": {"maxDays": 90}}
    assert created["addProjects"] == [
        "id-prod-laiive-retriever",
        "id-prod-laiive-pusher",
    ]


def test_a_new_production_project_joins_the_policy_and_then_nothing_is_sent():
    from agent.scripts.evals.traces import POLICY, limit_traces

    client, sent = _phoenix_with([_policy(POLICY["name"], "prod-laiive-retriever")])
    assert limit_traces(client) == ["prod-laiive-pusher"]
    assert sent == [{"id": "policy", "addProjects": ["id-prod-laiive-pusher"]}]

    both = _policy(POLICY["name"], "prod-laiive-retriever", "prod-laiive-pusher")
    client, sent = _phoenix_with([both])
    assert limit_traces(client) == []
    assert sent == []
