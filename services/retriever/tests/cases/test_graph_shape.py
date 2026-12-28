"""What the writer leaves in the frozen graph for groups and scenarios
(docs/plans/done/event-groups-and-scenarios.md, step 1)."""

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


def test_a_group_is_completed_on_a_sweep_duplicate_and_edited_by_its_owner(
    frozen_graph,
):
    """Step 3a, on a night of its own that no search can reach: it is past, in a
    town no case asks about, and every node it made is deleted at the end."""
    from laiive_shared import EventDraft, EventGroupDraft
    from laiive_shared.neo4j_writer import update_event, write_event

    from tests.support import graph_fixture

    draft = EventDraft(
        name="Group Shape Night",
        artists=["Shape Act"],
        start_at="2020-05-01T21:00:00",
        venue="Shape Hall",
        address="Via Shape 1",
        city="Shapetown",
        price_min=10.0,
    )
    festival = {"name": "Shape Fest", "kind": "festival", "aliases": ["SF"]}

    def groups(session, uid):
        return [
            (r["name"], r["aliases"])
            for r in session.run(
                "MATCH (:Event {uid: $uid})-[:PART_OF]->(g:EventGroup) "
                "RETURN g.name AS name, g.aliases AS aliases",
                uid=uid,
            )
        ]

    geo = graph_fixture._FrozenGeocoder()  # knows no Shapetown: no network
    with graph_fixture.driver() as d, d.session() as s:
        try:
            uid = write_event(s, draft, source="admin_search", geocoder=geo).uid
            assert groups(s, uid) == []

            again = write_event(
                s,
                draft.model_copy(update={"group": EventGroupDraft(**festival)}),
                source="admin_search",
                geocoder=geo,
            )
            assert again.status == "duplicate"
            assert again.warnings == ["Linked to Shape Fest."]
            assert groups(s, uid) == [("Shape Fest", ["SF"])]

            # Completing never overwrites: a second page's group is not linked.
            other = EventGroupDraft(name="Other Fest")
            write_event(
                s,
                draft.model_copy(update={"group": other}),
                source="admin_search",
                geocoder=geo,
            )
            assert groups(s, uid) == [("Shape Fest", ["SF"])]

            # The owner's edit replaces it, and null clears it.
            edited = update_event(
                s, uid, {"group": {"name": "Shape Season", "kind": "season"}}
            )
            assert edited.status == "updated", edited.message
            assert edited.changed["group"] == {
                "old": "Shape Fest",
                "new": "Shape Season",
            }
            assert groups(s, uid) == [("Shape Season", [])]
            assert update_event(s, uid, {"group": None}).status == "updated"
            assert groups(s, uid) == []
        finally:
            s.run(
                "MATCH (n) WHERE n.name IN ['Group Shape Night', 'Shape Act', "
                "'Shape Hall', 'Shapetown', 'Shape Fest', 'Other Fest', 'Shape Season'] "
                "DETACH DELETE n"
            )


def test_a_group_met_under_another_of_its_names_is_the_same_group(frozen_graph):
    """The C2C page says "C2C Festival"; the graph says "Club to Club", alias
    C2C. A second name joins the aliases rather than forking a second group."""
    from laiive_shared import EventDraft, EventGroupDraft
    from laiive_shared.neo4j_writer import write_event

    from tests.support import graph_fixture

    def night(day, group):
        return EventDraft(
            name=f"Alias Night {day}",
            artists=["Alias Act"],
            start_at=f"2020-05-0{day}T21:00:00",
            venue="Alias Hall",
            address="Via Alias 1",
            city="Aliastown",
            price_min=10.0,
            group=EventGroupDraft(**group),
        )

    geo = graph_fixture._FrozenGeocoder()
    with graph_fixture.driver() as d, d.session() as s:
        try:
            write_event(
                s,
                night(1, {"name": "Club Two", "aliases": ["CT"]}),
                source="seed",
                geocoder=geo,
            )
            write_event(
                s,
                night(2, {"name": "CT Festival", "aliases": ["CT"]}),
                source="seed",
                geocoder=geo,
            )
            rows = s.run(
                "MATCH (e:Event)-[:PART_OF]->(g:EventGroup) WHERE e.name STARTS WITH 'Alias Night' "
                "RETURN g.name AS name, g.aliases AS aliases, count(e) AS nights"
            ).data()
            assert rows == [
                {"name": "Club Two", "aliases": ["CT", "CT Festival"], "nights": 2}
            ]
        finally:
            s.run(
                "MATCH (n) WHERE n.name STARTS WITH 'Alias Night' OR n.name IN "
                "['Alias Act', 'Alias Hall', 'Aliastown', 'Club Two'] DETACH DELETE n"
            )


def test_the_same_concert_in_two_towns_is_two_events(frozen_graph):
    """A Teatro Sociale stands in more than one town and each has its New Year
    concert. The writer matched name, day and hall only, so the promoter in one
    town took over the other's listing, which then hung on both halls."""
    from laiive_shared import EventDraft
    from laiive_shared.geocode import GeocodeResult
    from laiive_shared.neo4j_writer import update_event, write_event

    from tests.support import graph_fixture

    class Geocoder(graph_fixture._FrozenGeocoder):
        def geocode(self, query):
            name = {"Twintown": "Twinburg", "Twinburg": "Twinburg"}.get(query, query)
            return GeocodeResult(
                lat=45.8, lng=9.0, country_code="IT", display_name=f"{name}, Italia"
            )

        geocode_city = geocode

    geo = Geocoder()
    here = EventDraft(
        name="Twin Concert",
        artists=["Twin Act"],
        start_at="2020-01-01T17:00:00",
        venue="Twin Hall",
        address="Via Twin 1",
        city="Twinburg",
        price_min=10.0,
    )
    there = here.model_copy(update={"city": "Othertown"})

    with graph_fixture.driver() as d, d.session() as s:

        def towns(uid):
            return sorted(
                r["city"]
                for r in s.run(
                    "MATCH (:Event {uid: $uid})-[:HOSTED_AT]->(:Venue)"
                    "-[:LOCATED_IN]->(c:City) RETURN c.name AS city",
                    uid=uid,
                )
            )

        def publish(draft, owner):
            return write_event(
                s, draft, source="pro_submission", owner_id=owner, geocoder=geo
            )

        try:
            swept = write_event(s, here, source="admin_search", geocoder=geo)
            other = publish(there, "u-other")
            assert other.status == "created"
            assert towns(swept.uid) == ["Twinburg"]
            assert towns(other.uid) == ["Othertown"]

            # Its own promoter still takes the listing over, whichever way they
            # spell the town, and a second one is told it is taken.
            own = publish(here.model_copy(update={"city": "Twintown"}), "u-own")
            assert (own.status, own.uid) == ("adopted", swept.uid)
            assert towns(swept.uid) == ["Twinburg"]
            assert publish(here, "u-late").status == "duplicate"

            # An edit clashes inside its own town only.
            def renamed(city):
                uid = publish(
                    here.model_copy(update={"name": "Twin Draft", "city": city}), "u"
                ).uid
                return update_event(s, uid, {"name": "Twin Concert"}, geocoder=geo)

            assert renamed("Twinburg").status == "duplicate"
            assert renamed("Thirdtown").status == "updated"
        finally:
            s.run(
                "MATCH (n) WHERE n.name IN ['Twin Concert', 'Twin Draft', 'Twin Act', 'Twin Hall', "
                "'Twinburg', 'Othertown', 'Thirdtown'] DETACH DELETE n"
            )
