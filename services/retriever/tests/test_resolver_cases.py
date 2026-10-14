"""The resolver against the frozen graph: real name_norm values, real venues,
and a geocoder that knows only the fixture's three cities."""

import pytest

from agent.classifier import Classification, Constraints
from agent.resolver import Resolver
from tests.graph_fixture import _FrozenGeocoder

pytestmark = pytest.mark.graph


@pytest.fixture(scope="module")
def resolver(frozen_graph):
    client, _ = frozen_graph
    return Resolver(client, geocoder=_FrozenGeocoder())


def read(resolver, **fields):
    c = Classification(
        query_type="event_search",
        moment="first_query",
        sub_queries=[Constraints(**fields)],
    )
    notes = resolver.resolve(c)
    return c.sub_queries[0], notes


@pytest.mark.parametrize(
    "asked, want",
    [
        ("razmatazz", "Razzmatazz"),  # a letter short
        ("sala apollo", "Sala Apolo"),  # a letter too many, and not the second room
        ("razz matazz", "Razzmatazz"),  # a space the graph does not have
    ],
)
def test_a_misspelled_venue_reaches_the_graphs_spelling(resolver, asked, want):
    q, notes = read(resolver, city="Barcelona", venue=asked)
    assert q.venue == want
    assert notes == [
        f"read the venue {asked!r} as {want!r}, the graph's spelling; confirm it in passing"
    ]


def test_a_venue_the_executor_already_finds_is_left_alone(resolver):
    q, notes = read(resolver, city="Madrid", venue="cafe central")
    assert q.venue == "cafe central" and notes == []


def test_a_venue_in_another_city_is_not_offered(resolver):
    q, notes = read(resolver, city="Madrid", venue="razmatazz")
    assert q.venue == "razmatazz"
    assert notes == ["no venue called 'razmatazz' is known in Madrid; say so"]


def test_a_misspelled_city_and_artist(resolver):
    q, notes = read(resolver, city="bergmao", artist="trio nocturnos")
    assert q.city == "Bergamo" and q.artist == "Trio Nocturno"
    assert len(notes) == 2
