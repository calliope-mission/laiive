"""The Aura keep-alive (CLAUDE.md Decisions, 2026-11-18): a tiny read every few
hours so the free tier never pauses, and a failed read is a warning, never the
end of the thread."""

import threading
from unittest.mock import patch

import agent.api as api_module


def test_a_keepalive_read_is_one_tiny_query():
    with patch.object(api_module, "neo4j_client") as client:
        assert api_module.keepalive_once() is True
    client.execute_read_once.assert_called_once_with("RETURN 1")


def test_a_failed_read_is_swallowed_so_the_thread_lives():
    with patch.object(api_module, "neo4j_client") as client:
        client.execute_read_once.side_effect = RuntimeError("paused")
        assert api_module.keepalive_once() is False


def test_the_keepalive_thread_runs_as_a_daemon_well_inside_three_days():
    thread = next(t for t in threading.enumerate() if t.name == "aura-keepalive")
    assert thread.daemon
    assert 1 <= api_module.KEEPALIVE_HOURS < 72
