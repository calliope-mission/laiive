"""The model bench's proxy client and result (tests/support/bench_plugin.py), with fake
clients: no network, no key. The live side is `make bench`."""

from types import SimpleNamespace

import pytest

from tests.support import bench_plugin as bp

ROUTER_KEY = "fake-router"  # pragma: allowlist secret
OPENAI_KEY = "fake-openai"  # pragma: allowlist secret

JOB = {
    "bench": "20261107T120000Z",
    "role": "composer",
    "model": "vendor/model-a",
    "label": "Model A",
    "reasoning": "none",
    "repeat": 1,
    "baseline": False,
    "data_collection": "deny",
    "budget_usd": 0.01,
    "price_in": 0.1,
    "price_out": 0.5,
}


def usage(prompt=100, completion=20, reasoning=5, cached=10, cost=0.0003):
    return {
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "completion_tokens_details": {"reasoning_tokens": reasoning},
        "prompt_tokens_details": {"cached_tokens": cached},
        "cost": cost,
    }


def reply(content, **extra):
    return {"choices": [{"message": {"content": content}}], "usage": usage(), **extra}


def chunk(text=None, with_usage=False):
    return {
        "choices": [{"delta": {"content": text}}] if text is not None else [],
        "usage": usage() if with_usage else None,
        "provider": "SomeHost",
    }


class FakeOpenAI:
    """Built twice by the proxy (the real client, then OpenRouter's): every
    instance shares the class's queue and keeps its own constructor args."""

    made: list["FakeOpenAI"] = []
    replies: list = []

    def __init__(self, **kwargs):
        self.kwargs = kwargs
        self.calls: list[dict] = []
        self.embeddings = "real embeddings"
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))
        FakeOpenAI.made.append(self)

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        next_reply = FakeOpenAI.replies.pop(0)
        if isinstance(next_reply, Exception):
            raise next_reply
        return next_reply


@pytest.fixture
def proxy():
    FakeOpenAI.made, FakeOpenAI.replies = [], []
    log = bp.CallLog(None)
    client = bp.BenchOpenAI(
        real_cls=FakeOpenAI,
        log=log,
        body=bp.extra_body(JOB),
        router_key=ROUTER_KEY,
        api_key=OPENAI_KEY,
        max_retries=3,
    )
    return client, log


def test_a_slug_goes_to_openrouter_with_the_bench_body_and_a_plain_name_stays_on_openai(
    proxy,
):
    client, log = proxy
    FakeOpenAI.replies = [reply("hi", provider="SomeHost"), reply("hello")]

    client.chat.completions.create(
        model="vendor/model-a", messages=[], extra_body={"x": 1}
    )
    client.chat.completions.create(model="gpt-4o-mini-2024-07-18", messages=[])

    real, router = FakeOpenAI.made
    assert real.kwargs == {"api_key": OPENAI_KEY, "max_retries": 3}
    assert router.kwargs == {
        "api_key": ROUTER_KEY,
        "base_url": "https://openrouter.ai/api/v1",
        "max_retries": 3,
        "timeout": 120.0,
    }
    sent = router.calls[0]["extra_body"]
    assert sent == {
        "provider": {"data_collection": "deny"},
        "reasoning": {"effort": "none"},
        "x": 1,
    }
    assert "extra_body" not in real.calls[0]
    assert [r["bench"] for r in log.records] == [True, False]
    # Everything that is not a chat call is the real client's.
    assert client.embeddings == "real embeddings"


def test_default_reasoning_sends_no_reasoning_field():
    assert bp.extra_body({**JOB, "reasoning": "default"}) == {
        "provider": {"data_collection": "deny"}
    }
    assert bp.extra_body({**JOB, "reasoning": "low"})["reasoning"] == {"effort": "low"}


def test_a_reply_records_tokens_cost_provider_and_json_validity(proxy):
    client, log = proxy
    FakeOpenAI.replies = [
        reply('{"ok": true}', provider="SomeHost"),
        reply("not json"),
        reply("   "),
    ]
    for _ in range(3):
        client.chat.completions.create(
            model="vendor/model-a", messages=[], response_format={"type": "json_object"}
        )

    good, bad, empty = log.records
    assert good["prompt_tokens"] == 100
    assert good["completion_tokens"] == 20
    assert good["reasoning_tokens"] == 5
    assert good["cached_tokens"] == 10
    assert good["usd"] == 0.0003
    assert good["provider"] == "SomeHost"
    assert good["invalid_json"] is False and good["empty"] is False
    assert bad["invalid_json"] is True
    assert empty["empty"] is True and empty["invalid_json"] is False
    assert log.cost == pytest.approx(0.0009)


def test_an_error_is_recorded_and_still_raised(proxy):
    client, log = proxy

    class APITimeoutError(Exception):
        pass

    FakeOpenAI.replies = [APITimeoutError("slow")]
    with pytest.raises(APITimeoutError):
        client.chat.completions.create(model="vendor/model-a", messages=[])
    (record,) = log.records
    assert record["error"] == "APITimeoutError: slow"
    assert record["timeout"] is True
    assert "usd" not in record


def test_a_stream_passes_each_chunk_on_before_the_next_is_read(proxy, monkeypatch):
    """No buffering: the composer must see chunk 1 while chunk 2 is still
    unread, and the first-token time is when the first text arrived."""
    client, log = proxy
    pulled: list[int] = []

    def upstream():
        for i, c in enumerate(
            [chunk(""), chunk("Hel"), chunk("lo"), chunk(with_usage=True)]
        ):
            pulled.append(i)
            yield c

    clock = iter([0.0, 0.25, 0.9])
    monkeypatch.setattr(bp.time, "perf_counter", lambda: next(clock))
    FakeOpenAI.replies = [upstream()]

    stream = client.chat.completions.create(
        model="vendor/model-a", messages=[], stream=True
    )
    assert pulled == []  # nothing read before the caller asks
    first = next(stream)
    assert first["choices"][0]["delta"]["content"] == ""
    assert pulled == [0]
    second = next(stream)
    assert second["choices"][0]["delta"]["content"] == "Hel"
    assert pulled == [0, 1]
    rest = list(stream)
    assert len(rest) == 2

    (record,) = log.records
    assert record["ttft_ms"] == 250
    assert record["ms"] == 900
    assert record["usd"] == 0.0003
    assert record["provider"] == "SomeHost"
    assert record["empty"] is False


def test_a_stream_that_breaks_is_recorded_once(proxy):
    client, log = proxy

    def upstream():
        yield chunk("Hel")
        raise ConnectionError("dropped")

    FakeOpenAI.replies = [upstream()]
    stream = client.chat.completions.create(
        model="vendor/model-a", messages=[], stream=True
    )
    with pytest.raises(ConnectionError):
        list(stream)
    (record,) = log.records
    assert record["error"] == "ConnectionError: dropped"
    assert "ttft_ms" in record


def test_the_current_test_tags_each_call(proxy):
    client, log = proxy
    FakeOpenAI.replies = [reply("hi")]
    token = bp.CURRENT_TEST.set(
        "tests/cases/test_composer_cases.py::test_composed_reply_case[a]"
    )
    try:
        client.chat.completions.create(model="vendor/model-a", messages=[])
    finally:
        bp.CURRENT_TEST.reset(token)
    assert log.records[0]["test"].endswith("[a]")


def test_percentile_is_a_measured_value():
    assert bp.percentile([], 0.5) is None
    assert bp.percentile([300, 100, 200], 0.5) == 200
    assert bp.percentile(list(range(1, 101)), 0.95) == 95
    assert bp.percentile([7], 0.95) == 7


ROWS = [
    {
        "suite": "answer_quality",
        "prompt_version": "v3",
        "git_sha": "abc1234",
        "passed": 2,
        "failed": 1,
        "xfailed": 0,
        "skipped": 0,
        "cases": [
            {"id": "a", "outcome": "passed", "tags": []},
            {"id": "b", "outcome": "passed", "tags": []},
            {"id": "c", "outcome": "failed", "tags": []},
        ],
    }
]
NODE = "tests/cases/test_composer_cases.py::test_composed_reply_case[{}]"


def call(case, ms, usd=0.001, **extra):
    record = {
        "test": NODE.format(case),
        "model": "vendor/model-a",
        "bench": True,
        "ms": ms,
        "usd": usd,
        "prompt_tokens": 100,
        "completion_tokens": 10,
        "reasoning_tokens": 0,
        "cached_tokens": 0,
        "provider": "SomeHost",
        "empty": False,
        "invalid_json": False,
    }
    record.update(extra)
    return record


def test_the_result_sums_the_bench_calls_and_attributes_them_to_cases():
    calls = [
        call("a", 100, ttft_ms=40),
        call("b", 300, ttft_ms=90),
        call("c", 200, usd=None),
        {
            "test": NODE.format("c"),
            "model": "vendor/model-a",
            "bench": True,
            "ms": 5000,
            "error": "APITimeoutError: slow",
            "timeout": True,
        },
        # The language check at the default classifier: a harness call.
        {
            "test": NODE.format("a"),
            "model": "gpt-4o-mini",
            "bench": False,
            "ms": 50,
            "usd": None,
            "prompt_tokens": 9,
            "provider": None,
            "empty": False,
            "invalid_json": False,
        },
    ]
    result = bp.summarise(JOB, ROWS, calls, partial=False)

    assert (result["passed"], result["failed"]) == (2, 1)
    assert result["prompt_version"] == "answer_quality v3"
    assert result["suites"] == "answer_quality"
    assert result["calls"] == 4
    assert result["errors"] == 1 and result["timeouts"] == 1
    assert result["uncosted_calls"] == 1
    assert result["harness_calls"] == 1
    assert result["prompt_tokens"] == 300  # the harness call's 9 are not the model's
    assert result["cost_usd"] == pytest.approx(0.002)
    assert result["latency_p50_ms"] == 200  # errors are not latency
    assert result["ttft_p50_ms"] == 40 and result["ttft_p95_ms"] == 90
    assert result["providers"] == {"SomeHost": 3}
    by_id = {c["id"]: c for c in result["cases"]}
    assert by_id["c"] == {
        "suite": "answer_quality",
        "id": "c",
        "outcome": "failed",
        "ms": 5200,
        "usd": 0.0,
        "error": True,
    }
    assert by_id["a"]["ms"] == 100  # the harness call's 50 ms is not the model's
    assert by_id["a"]["error"] is False


def test_a_case_whose_model_call_failed_is_a_miss_even_if_the_fallback_passed():
    """The composer's "hit a snag" reply passes some rule checks: seen live,
    17 errored calls read as 7 of 17 passed."""
    failed_call = {**call("b", 50), "error": "BadRequestError: 400"}
    result = bp.summarise(JOB, ROWS, [call("a", 100), failed_call], partial=False)
    by_id = {c["id"]: c for c in result["cases"]}
    assert by_id["b"]["outcome"] == "failed" and by_id["b"]["error"] is True
    assert by_id["a"]["outcome"] == "passed"
    assert (result["passed"], result["failed"]) == (1, 2)


class FakeSession:
    shouldstop = False


def drive(plugin, when):
    item = SimpleNamespace(nodeid=NODE.format("a"), session=FakeSession(), config=None)
    report = SimpleNamespace(
        when=when, passed=True, failed=False, skipped=False, duration=0
    )
    hook = plugin.pytest_runtest_makereport(item, None)
    next(hook)
    with pytest.raises(StopIteration):
        hook.send(report)
    return item.session


def test_the_session_stops_once_the_run_passes_its_budget():
    plugin = bp.BenchPlugin(dict(JOB), None, ROUTER_KEY)
    try:
        plugin.log.add(call("a", 100, usd=0.004))
        assert drive(plugin, "teardown").shouldstop is False
        plugin.log.add(call("a", 100, usd=0.007))
        assert drive(plugin, "call").shouldstop is False  # only between tests
        stopped = drive(plugin, "teardown")
        assert stopped.shouldstop and "budget" in stopped.shouldstop
        assert plugin.stopped
    finally:
        plugin._patch.stop()


def test_the_plugin_puts_the_proxy_behind_get_openai_client():
    from agent.utils import llm_utils

    plugin = bp.BenchPlugin(dict(JOB), None, ROUTER_KEY)
    try:
        assert isinstance(llm_utils.get_openai_client(), bp.BenchOpenAI)
    finally:
        plugin._patch.stop()
    assert not isinstance(llm_utils.get_openai_client(), bp.BenchOpenAI)
