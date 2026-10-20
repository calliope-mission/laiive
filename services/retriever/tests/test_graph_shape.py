"""What the writer leaves in the frozen graph for groups and scenarios
(plans/event-groups-and-scenarios.md, step 1)."""

import pytest

pytestmark = pytest.mark.graph


def test_every_venue_is_a_scenario_of_kind_venue(frozen_graph):
    client, _ = frozen_graph
    rows = client.execute_read(
        "MATCH (v:Venue) RETURN count(v) AS n, "
        "count(CASE WHEN v:Scenario AND v.kind = 'venue' THEN 1 END) AS ok"
    )
    assert rows[0]["n"] > 0 and rows[0]["ok"] == rows[0]["n"]


def test_the_c2c_nights_are_one_group_in_torino(frozen_graph):
    client, uids = frozen_graph
    rows = client.execute_read(
        "MATCH (e:Event)-[:PART_OF]->(g:EventGroup)-[:IN]->(c:City) "
        "RETURN g.name AS name, g.kind AS kind, g.aliases AS aliases, "
        "collect(DISTINCT c.name) AS cities, collect(e.uid) AS events"
    )
    assert len(rows) == 1
    group = rows[0]
    assert (group["name"], group["kind"], group["aliases"]) == (
        "Club to Club",
        "festival",
        ["C2C"],
    )
    assert group["cities"] == ["Torino"]
    assert sorted(group["events"]) == sorted(
        uids[h] for h in ("tor-c2c-1", "tor-c2c-2", "tor-c2c-3")
    )


def test_the_lingotto_night_is_on_a_stage_inside_lingotto(frozen_graph):
    client, uids = frozen_graph
    rows = client.execute_read(
        "MATCH (e:Event {uid: $uid})-[:AT_STAGE]->(s:Scenario)-[:INSIDE]->(v:Venue), "
        "(e)-[:HOSTED_AT]->(v) "
        "RETURN s.name AS stage, s.kind AS kind, v.name AS venue, s:Venue AS is_venue",
        {"uid": uids["tor-c2c-2"]},
    )
    assert rows == [
        {
            "stage": "Sala Gialla",
            "kind": "stage",
            "venue": "Lingotto Fiere",
            "is_venue": False,
        }
    ]
