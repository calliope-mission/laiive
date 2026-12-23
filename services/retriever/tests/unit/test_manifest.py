"""The manifest of an experiment: same hash, same arm (tests/support/manifest.py, X2)."""

import json
from unittest.mock import patch

from config import settings
from tests.support import manifest

ROLE = {
    "prompt_version": "v1",
    "prompt": "You classify asks.",
    "model": "m",
    "reasoning": None,
    "temperature": 0.0,
}
CASES = {"version": "1.0", "notes": "first draft", "test_cases": [{"id": "a", "n": 1}]}
GRAPH = {"notes": "the fixture", "events": [{"uid_hint": "e1"}]}


def _hash(roles=None, cases=CASES, graph=GRAPH, **over) -> str:
    return manifest.setup_hash(_build(roles, cases, graph, **over))


def _build(roles=None, cases=CASES, graph=GRAPH, **over) -> dict:
    return manifest.build(
        **{
            "git_sha": "abc1234",
            "dirty": False,
            "roles": roles or {"classifier": ROLE},
            "embeddings_model": "emb",
            "datasets": {"turns/test_cases.json": cases, "retrieval/graph.json": graph},
            "retrieval": {"vector_k": 20},
            **over,
        }
    )


def test_a_prompt_edit_with_no_bump_changes_the_hash():
    edited = {"classifier": {**ROLE, "prompt": "You classify every ask."}}
    assert _build(edited)["roles"]["classifier"]["prompt_version"] == "v1"
    assert _hash(edited) != _hash()
    assert "You classify" not in json.dumps(_build()), "the prompt's hash, not its text"


def test_a_notes_edit_in_a_dataset_does_not_change_the_hash():
    renoted = {**CASES, "notes": "rewritten", "description": "new prose"}
    assert _hash(cases=renoted, graph={**GRAPH, "notes": "rewritten"}) == _hash()
    # The labels, the composer's cards and the fixture's own data do.
    assert _hash(cases={**CASES, "test_cases": [{"id": "a", "n": 2}]}) != _hash()
    assert _hash(cases={**CASES, "cards": {"madrid": []}}) != _hash()
    assert _hash(graph={**GRAPH, "events": [{"uid_hint": "e2"}]}) != _hash()
    assert _build()["datasets"]["turns/test_cases.json"]["version"] == "1.0"


def test_a_model_a_setting_or_the_commit_is_another_arm():
    assert _hash({"classifier": {**ROLE, "model": "other"}}) != _hash()
    assert _hash(retrieval={"vector_k": 10}) != _hash()
    assert _hash(git_sha="def5678") != _hash()
    assert _hash() == _hash(), "the same setup hashes alike"


def test_the_manifest_of_this_tree_names_every_role_and_dataset_and_no_key():
    with (
        patch.object(settings, "query_builder_reasoning", "low"),
        patch.object(settings, "composer_reasoning", ""),
    ):
        current = manifest.current()
    assert set(current["roles"]) == {
        "classifier",
        "clarifier",
        "query_builder",
        "composer",
    }
    # What the client is sent: a reasoning model takes no temperature.
    builder, composer = current["roles"]["query_builder"], current["roles"]["composer"]
    assert builder["reasoning"] == "low" and builder["temperature"] is None
    assert composer["reasoning"] is None
    assert composer["temperature"] == settings.llm_temperature_composer
    assert composer["model"] == settings.composer_model
    assert {"turns/test_cases.json", "retrieval/embeddings.json"} <= set(
        current["datasets"]
    )
    assert current["datasets"]["turns/test_cases.json"]["version"] == "1.0"
    assert set(current["retrieval"]) == set(manifest.RETRIEVAL)
    text = json.dumps(current)
    for secret in (settings.openai_api_key, settings.neo4j_password):
        assert not secret or secret not in text


def test_the_experiment_row_is_keyed_by_the_run_stamp():
    built = _build()
    row = manifest.experiment("20261110T123453Z", built, "", partial=True)
    assert row["id"] == "20261110T123453Z" and row["kind"] == "eval"
    assert row["started_at"] == "2026-11-10T12:34:53+00:00"
    assert row["setup_hash"] == manifest.setup_hash(built)
    assert row["git_sha"] == "abc1234" and row["dirty"] is False
    assert row["label"] is None, "no label is null, never an empty string"
    assert row["partial"] and not row["backfilled"]
    assert (
        manifest.experiment("20261110T123453Z", built, "smoke", False)["label"]
        == "smoke"
    )
