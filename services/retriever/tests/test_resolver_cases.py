"""The resolver against the frozen graph: real name_norm values, real venues,
and a geocoder that knows only the fixture's seven cities."""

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
    "city, asked, want",
    [
        ("Barcelona", "razmatazz", "Razzmatazz"),  # a letter short
        (
            "Barcelona",
            "sala apollo",
            "Sala Apolo",
        ),  # a letter too many, not the second room
        ("Barcelona", "razz matazz", "Razzmatazz"),  # a space the graph does not have
        ("Torino", "spazio 211", "sPAZIO211"),  # the one-word name typed as two
        (
            "Torino",
            "hiroshima mon amur",
            "Hiroshima Mon Amour",
        ),  # a letter short, three words
        ("Marseille", "le molotof", "Le Molotov"),  # a letter off, article and all
    ],
)
def test_a_misspelled_venue_reaches_the_graphs_spelling(resolver, city, asked, want):
    q, notes = read(resolver, city=city, venue=asked)
    assert q.venue == want
    assert notes == [
        f"read the venue {asked!r} as {want!r}, the graph's spelling; confirm it in passing"
    ]


def test_a_venue_the_executor_already_finds_is_left_alone(resolver):
    q, notes = read(resolver, city="Madrid", venue="cafe central")
    assert q.venue == "cafe central" and notes == []


def test_a_venue_named_by_one_word_is_left_alone(resolver):
    """CONTAINS on the normalised name already reaches 'Hiroshima Mon Amour'."""
    q, notes = read(resolver, city="Torino", venue="hiroshima")
    assert q.venue == "hiroshima" and notes == []


def test_a_venue_in_another_city_is_not_offered(resolver):
    q, notes = read(resolver, city="Madrid", venue="razmatazz")
    assert q.venue == "razmatazz"
    assert notes == ["no venue called 'razmatazz' is known in Madrid; say so"]


def test_a_festival_filed_as_a_venue_is_unknown(resolver):
    """What happens when the classifier puts 'Club to Club' in `venue`: no
    Festival node exists, so the reply can only say the venue is unknown."""
    q, notes = read(resolver, city="Torino", venue="Club to Club")
    assert q.venue == "Club to Club"
    assert notes == ["no venue called 'Club to Club' is known in Torino; say so"]


@pytest.mark.xfail(
    strict=False,
    reason="`_core` strips the article on both sides, so 'the molotov' is an "
    "exact match for 'Le Molotov' and is left as typed; the executor's CONTAINS "
    "on 'the molotov' then misses 'le molotov' (plans/venue-artist-evals.md)",
)
def test_a_venue_typed_with_another_article_gets_the_graphs_spelling(resolver):
    q, _ = read(resolver, city="Marseille", venue="the Molotov")
    assert q.venue == "Le Molotov"


def test_a_misspelled_city_and_artist(resolver):
    q, notes = read(resolver, city="bergmao", artist="trio nocturnos")
    assert q.city == "Bergamo" and q.artist == "Trio Nocturno"
    assert len(notes) == 2
