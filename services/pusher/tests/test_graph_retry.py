"""The write path's answer to a waking Aura: rebuild the driver, retry once.

A driver that built its routing table while Aura was paused keeps failing
after Aura is back — on 2026-09-12 the pusher stayed not_ready through a
whole flap recovery and needed a process restart. write_event now heals that
in-process; these pin the retry to transient errors only.
"""

from unittest.mock import MagicMock, patch

from laiive_shared import EventDraft
from laiive_shared.neo4j_writer import UpdateResult, WriteResult

from agent import graph

FLAP = WriteResult(status="error", message="Unable to retrieve routing information")
OK = WriteResult(status="created", uid="e-1", name="X")


def test_no_connection_is_kept_long_enough_to_die_idle():
    with patch.object(graph, "GraphDatabase") as database:
        graph._build_driver()
    # Well under the 15 idle minutes after which a connection was found dead.
    assert database.driver.call_args.kwargs["max_connection_lifetime"] == 5 * 60


def test_transient_error_rebuilds_the_driver_and_retries(monkeypatch):
    calls = []

    def fake_shared(session, draft, **kwargs):
        calls.append(draft)
        return FLAP if len(calls) == 1 else OK

    poisoned = MagicMock(name="poisoned")
    fresh = MagicMock(name="fresh")
    monkeypatch.setattr(graph, "_shared_write_event", fake_shared)
    monkeypatch.setattr(graph, "_driver", poisoned)
    monkeypatch.setattr(graph, "_build_driver", lambda: fresh)

    result = graph.write_event(EventDraft())

    assert result.status == "created"
    assert len(calls) == 2
    poisoned.close.assert_called_once()
    assert graph._driver is fresh


def _second_try(monkeypatch, second: WriteResult) -> WriteResult:
    """What a publish answers when its first try lost the connection while it
    was writing e-1, and the second one met a night that is already there."""
    dropped = WriteResult(status="error", uid="e-1", message="SessionExpired")
    answers = iter([dropped, second])
    monkeypatch.setattr(graph, "_shared_write_event", lambda *a, **k: next(answers))
    monkeypatch.setattr(graph, "_driver", MagicMock())
    monkeypatch.setattr(graph, "_build_driver", MagicMock)
    embedded: list = []
    monkeypatch.setattr(
        graph, "backfill_embeddings", lambda *a, uids: embedded.extend(uids)
    )
    result = graph.write_event(EventDraft(), owner_id="me")
    assert embedded == (["e-1"] if result.status == "created" else [])
    return result


def test_a_write_whose_answer_was_lost_is_a_publish(monkeypatch):
    met = WriteResult(status="duplicate", own=True, uid="e-1", name="X")
    result = _second_try(monkeypatch, met)
    assert (result.status, result.uid, result.name) == ("created", "e-1", "X")


def test_a_night_that_was_there_before_stays_a_duplicate(monkeypatch):
    older = WriteResult(status="duplicate", own=True, uid="e-0")
    assert _second_try(monkeypatch, older).status == "duplicate"
    # Somebody else took the listing over between the two tries.
    theirs = WriteResult(status="duplicate", own=False, uid="e-1")
    assert _second_try(monkeypatch, theirs).status == "duplicate"


def test_a_duplicate_at_the_first_try_is_one(monkeypatch):
    met = WriteResult(status="duplicate", own=True, uid="e-1")
    monkeypatch.setattr(graph, "_shared_write_event", lambda *a, **k: met)
    monkeypatch.setattr(graph, "_driver", MagicMock())
    assert graph.write_event(EventDraft(), owner_id="me").status == "duplicate"


def test_a_real_error_is_not_retried(monkeypatch):
    broken = WriteResult(status="error", message="constraint violation")
    calls = []

    def fake_shared(session, draft, **kwargs):
        calls.append(draft)
        return broken

    driver = MagicMock()
    monkeypatch.setattr(graph, "_shared_write_event", fake_shared)
    monkeypatch.setattr(graph, "_driver", driver)

    result = graph.write_event(EventDraft())

    assert result.status == "error"
    assert len(calls) == 1
    driver.close.assert_not_called()


def test_transient_signatures_match_what_the_driver_actually_says():
    assert graph.is_transient_graph_error("Unable to retrieve routing information")
    assert graph.is_transient_graph_error("No write service currently available")
    assert graph.is_transient_graph_error(
        "SessionExpired: Failed to obtain connection towards 'READ' server."
    )
    assert not graph.is_transient_graph_error("constraint violation")


def test_update_wrapper_shares_the_transient_retry(monkeypatch):
    flap = UpdateResult(
        status="error", message="Unable to retrieve routing information"
    )
    ok = UpdateResult(status="updated", uid="e-1")
    calls = []

    def fake_shared(session, uid, fields, **kwargs):
        calls.append(uid)
        return flap if len(calls) == 1 else ok

    poisoned = MagicMock(name="poisoned")
    fresh = MagicMock(name="fresh")
    monkeypatch.setattr(graph, "_shared_update_event", fake_shared)
    monkeypatch.setattr(graph, "_driver", poisoned)
    monkeypatch.setattr(graph, "_build_driver", lambda: fresh)

    result = graph.update_event("e-1", {"price_min": 5})

    assert result.status == "updated"
    assert len(calls) == 2
    poisoned.close.assert_called_once()
    assert graph._driver is fresh
