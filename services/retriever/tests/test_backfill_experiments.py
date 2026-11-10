"""The one-off backfill of old eval runs into experiments (X3)."""

import json
from unittest.mock import patch

import pytest

from agent.scripts import backfill_experiments as backfill
from agent.scripts import eval_runs
from tests import manifest

SOURCE = '''
VERSION = "v3"
PROMPT = """Line one.
{language_rule}"""
NAMED = f"x{VERSION}"


class Settings:
    model: str = Field("m-1", alias="MODEL")
    key: str = Field(..., alias="KEY")
    k: int = 20
    steps: list[float] = [1.0, 2.0]


def helper():
    LOCAL = "not a constant"
'''


def test_the_constants_of_an_old_file_are_read_without_running_it():
    assert backfill.constants(SOURCE) == {
        "VERSION": "v3",
        "PROMPT": "Line one.\n{language_rule}",
        "model": "m-1",
        "key": ...,
        "k": 20,
        "steps": [1.0, 2.0],
    }
    assert backfill.constants(None) == {}


def test_a_rebuilt_manifest_matches_the_live_one_at_the_same_commit():
    if manifest.dirty() is not False:
        pytest.skip("the tree has edits: HEAD is not what the live manifest reads")
    live = manifest.current()
    roles = live["roles"]
    rows = {
        "classifier": roles["classifier"]["model"],
        "query_generation": roles["query_builder"]["model"],
        "answer_quality": roles["composer"]["model"],
        "retrieval_vector": live["embeddings_model"],
    }
    rebuilt = backfill.rebuild(live["git_sha"], rows)
    for name, role in roles.items():
        again = rebuilt["roles"][name]
        assert again["prompt_sha256"] == role["prompt_sha256"], name
        assert again["prompt_version"] == role["prompt_version"], name
        assert again["model"] == role["model"], name
        assert again["reasoning"] is None and again["temperature"] is None
    assert rebuilt["datasets"] == live["datasets"]
    assert rebuilt["retrieval"] == live["retrieval"]
    assert rebuilt["embeddings_model"] == live["embeddings_model"]
    assert rebuilt["dirty"] is None


def _file(directory, stamp, ran_at, suite="turns"):
    (directory / f"{stamp}.json").write_text(
        json.dumps([{"suite": suite, "ran_at": ran_at}]), encoding="utf-8"
    )


def test_a_run_takes_its_file_stamp_or_one_made_from_its_ran_at(tmp_path):
    at = "2026-11-07T08:54:43.984319+00:00"
    _file(tmp_path, "20261107T085444Z", at)
    # Never posted: a run of its own, its rows from the file.
    _file(tmp_path, "20261030T114040Z", "2026-10-30T11:40:40.716948+00:00")
    # From X2 on, the poster's: its parent is beside it.
    _file(tmp_path, "20261110T123453Z", "2026-11-10T12:40:00+00:00")
    (tmp_path / "20261110T123453Z.experiment.json").write_text("{}", encoding="utf-8")
    rows = [
        {"id": 7, "ran_at": at, "suite": "turns", "experiment_id": None},
        {"id": 3, "ran_at": "2026-10-29T10:00:00.5+00:00", "suite": "classifier"},
        {"id": 8, "ran_at": at, "suite": "classifier", "experiment_id": None},
        # Linked already: neither a run to link nor a file to post.
        {"id": 9, "ran_at": "2026-11-05T10:00:00+00:00", "experiment_id": "x"},
    ]
    _file(tmp_path, "20261105T100000Z", "2026-11-05T10:00:00+00:00")
    found = backfill.runs(rows, tmp_path)
    assert [(run["id"], run["file"], run.get("unposted", False)) for run in found] == [
        ("20261029T100000Z", False, False),
        ("20261030T114040Z", True, True),
        ("20261107T085444Z", True, False),
    ]
    assert found[1]["rows"] == [
        {"suite": "turns", "ran_at": "2026-10-30T11:40:40.716948+00:00"}
    ]
    assert [row["id"] for row in found[2]["rows"]] == [7, 8]


def _manifest(version="v1", prompt="p", model="m", sha="a"):
    role = {
        "prompt_version": version,
        "prompt": prompt,
        "model": model,
        "reasoning": None,
        "temperature": None,
    }
    return manifest.build(
        git_sha=sha,
        dirty=None,
        roles={"classifier": role, "composer": role},
        embeddings_model="e",
        datasets={"turns/test_cases.json": {"test_cases": []}},
        retrieval={"vector_k": 20},
    )


def test_the_marks_say_what_changed_and_a_prompt_edit_with_no_bump():
    assert backfill.changes(None, _manifest()) == "first"
    assert backfill.changes(_manifest(), _manifest()) == "same setup"
    assert (
        backfill.changes(_manifest(), _manifest("v2", "q", sha="b"))
        == "C; P classifier v1>v2, composer v1>v2"
    )
    assert backfill.changes(_manifest(), _manifest(prompt="q")) == (
        "P classifier (no bump), composer (no bump)"
    )
    assert backfill.changes(_manifest(), _manifest(model="n")).startswith(
        "M classifier"
    )


def test_a_dry_run_writes_nothing_and_a_post_links_every_row(tmp_path, capsys):
    rows = [
        {
            "id": 1,
            "ran_at": "2026-10-30T11:40:40+00:00",
            "suite": "classifier",
            "model": "m",
            "git_sha": "a",
        },
        {
            "id": 2,
            "ran_at": "2026-10-30T11:40:40+00:00",
            "suite": "turns",
            "model": None,
            "git_sha": "a",
        },
        {
            "id": 3,
            "ran_at": "2026-10-31T09:00:00+00:00",
            "suite": "classifier",
            "model": "m",
            "git_sha": None,
        },
    ]
    never = {"suite": "safety", "ran_at": "2026-10-29T08:00:00+00:00", "git_sha": "a"}
    (tmp_path / "20261029T080000Z.json").write_text(
        json.dumps([never]), encoding="utf-8"
    )
    with (
        patch.object(backfill, "fetch", return_value=rows),
        patch.object(backfill, "show", return_value="CONFIG = 1"),
        patch.object(backfill, "rebuild", return_value=_manifest()) as rebuild,
        patch.object(
            backfill, "suites_at", return_value={"classifier", "turns", "safety"}
        ),
        patch.object(eval_runs, "post") as post,
        patch.object(backfill, "link") as link,
    ):
        backfill.main(["--runs", str(tmp_path)])
        assert not post.called and not link.called
        out = capsys.readouterr().out
        assert "3 of 3 suite rows with no experiment; 3 runs" in out
        assert "20261029T080000Z  a  1 rows" in out and "never posted" in out
        assert "20261030T114040Z  a  2 rows" in out and "partial  | same setup" in out
        assert "20261031T090000Z: skipped" in out
        assert rebuild.call_args.args == ("a", {"classifier": "m"})

        backfill.main(["--runs", str(tmp_path), "--post"])
    (experiments, parents), (suites, plain) = post.call_args_list
    assert parents == {"table": "experiment_runs", "on_conflict": "id"}
    posted = experiments[0]
    assert [row["id"] for row in posted] == ["20261029T080000Z", "20261030T114040Z"]
    assert posted[1]["backfilled"] and posted[1]["dirty"] is None
    assert posted[1]["partial"], "two of the three suites its commit had"
    # The file never posted goes in with its parent; the posted rows are linked.
    assert suites == ([{**never, "experiment_id": "20261029T080000Z"}],) and not plain
    link.assert_called_once_with([1, 2], "20261030T114040Z")
