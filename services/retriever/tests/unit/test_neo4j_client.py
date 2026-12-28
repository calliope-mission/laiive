"""The graph client's time limits (docs/plans/done/chat-and-voice-limits.md, step 6)."""

import time
from unittest.mock import patch

import pytest
from neo4j.exceptions import Neo4jError

from agent.clients import neo4j_client as module


def test_the_driver_carries_its_limits():
    with patch.object(module, "GraphDatabase") as graph:
        module.Neo4jClient()
    kwargs = graph.driver.call_args.kwargs
    # Well under the 15 idle minutes after which a connection was found dead.
    assert kwargs["max_connection_lifetime"] == 5 * 60
    assert kwargs["connection_timeout"] == 5
    assert kwargs["connection_acquisition_timeout"] == 10
    assert kwargs["max_transaction_retry_time"] == 5


@pytest.mark.graph
@pytest.mark.parametrize("read", ["execute_read", "execute_read_once"])
def test_the_server_stops_a_slow_read(frozen_graph, read):
    client, _ = frozen_graph
    slow = (
        "UNWIND range(1, 100000) AS a UNWIND range(1, 100000) AS b "
        "WITH a, b WHERE (a * b) % 7 = 3 RETURN count(*) AS n"
    )
    start = time.perf_counter()
    with patch.object(module, "READ_TIMEOUT_S", 0.5):
        with pytest.raises(Neo4jError) as error:
            getattr(client, read)(slow)
    # One try: a read that was too slow once is not worth a second wait.
    assert time.perf_counter() - start < 5
    assert "TransactionTimedOut" in error.value.code


@pytest.mark.graph
@pytest.mark.parametrize("read", ["execute_read", "execute_read_once"])
def test_a_quick_read_keeps_its_parameters(frozen_graph, read):
    client, _ = frozen_graph
    assert getattr(client, read)("RETURN $x AS x", {"x": 1}) == [{"x": 1}]
