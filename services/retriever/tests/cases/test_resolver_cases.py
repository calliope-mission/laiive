"""The resolver against the frozen graph: real name_norm values, real venues,
and a geocoder that knows only the fixture's seven cities."""

import pytest

from agent.stages.classifier import Classification, Constraints
from agent.stages.resolver import Resolver
from tests.support.graph_fixture import _FrozenGeocoder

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


def test_a_festival_filed_as_a_venue_is_the_group(resolver):
    """The classifier puts 'Club to Club' in `venue` after "at"; the graph
    holds it as an EventGroup (docs/plans/done/event-groups-and-scenarios.md)."""
    q, notes = read(resolver, city="Torino", venue="Club to Club")
    assert (q.venue, q.group) == (None, "Club to Club")
    assert notes == [
        "read 'Club to Club' as the festival 'Club to Club'; confirm it in passing"
    ]


def test_a_festival_filed_as_an_artist_is_the_group(resolver):
    q, _ = read(resolver, artist="club to club")
    assert (q.artist, q.group) == (None, "Club to Club")


def test_a_festivals_alias_reaches_its_name(resolver):
    q, notes = read(resolver, city="Torino", group="C2C")
    assert q.group == "Club to Club"
    assert notes == [
        "read the festival 'C2C' as 'Club to Club', the graph's spelling; confirm it in passing"
    ]


def test_a_festival_the_graph_holds_is_left_alone(resolver):
    q, notes = read(resolver, group="club to club", venue="Hiroshima")
    assert (q.group, q.venue, notes) == ("Club to Club", "Hiroshima", [])


def test_a_venue_filed_as_a_festival_goes_back_to_the_venue(resolver):
    q, _ = read(resolver, city="Torino", group="Hiroshima Mon Amour")
    assert (q.group, q.venue) == (None, "Hiroshima Mon Amour")


def test_an_unknown_festival_goes_to_the_vector_leg(resolver):
    """Not in the graph as a group: its name may still be in a description."""
    q, notes = read(resolver, city="Torino", group="Kappa FuturFestival")
    assert (q.group, q.free_text) == (None, "Kappa FuturFestival")
    assert q.free_text_is_name
    assert notes == [
        "no festival called 'Kappa FuturFestival' is known; say so if nothing matches"
    ]


def test_a_venue_typed_with_another_article_gets_the_graphs_spelling(resolver):
    """'the molotov' is an exact match for 'Le Molotov' through the article,
    and the executor's CONTAINS on it would miss 'le molotov' as typed."""
    q, notes = read(resolver, city="Marseille", venue="the Molotov")
    assert q.venue == "Le Molotov"
    assert notes == [
        "read the venue 'the Molotov' as 'Le Molotov', the graph's spelling; confirm it in passing"
    ]


def test_the_city_after_the_venue_is_not_the_name(resolver):
    """ "Blah Blah Torino" scores "Blah Blah" 0.72, under the cutoff; the city
    is the user's bearing (live, "OGR Torino" went to "CPG Torino")."""
    q, notes = read(resolver, city="Torino", venue="Blah Blah Torino")
    assert q.venue == "Blah Blah"
    assert notes == [
        "read the venue 'Blah Blah Torino' as 'Blah Blah', the graph's spelling; confirm it in passing"
    ]


def test_a_hit_on_the_shared_city_word_alone_is_refused(resolver):
    """ "CPG Torino" scores the fixture's "OGR Torino" 0.80 on " torino"."""
    q, notes = read(resolver, city="Torino", venue="CPG Torino")
    assert q.venue == "CPG Torino"
    assert notes == ["no venue called 'CPG Torino' is known in Torino; say so"]


@pytest.mark.parametrize(
    "asked, venue, city",
    [
        ("Hiroshima", "Hiroshima Mon Amour", "Torino"),  # "the hiroshima tonight"
        ("the Hiroshima", "Hiroshima Mon Amour", "Torino"),
        ("spazio 211", "sPAZIO211", "Torino"),
        ("La Mirona", "La Mirona", "Girona"),
        ("Molotov", "Le Molotov", "Marseille"),
    ],
)
def test_a_bare_venue_name_filed_as_the_city_is_the_venue(resolver, asked, venue, city):
    """The classifier files a venue it does not know as the city; read against
    the venues before Nominatim, which knows a Hiroshima of its own."""
    q, notes = read(resolver, city=asked)
    assert (q.venue, q.city) == (venue, None)
    assert notes == [
        f"read {asked!r} as the venue {venue!r} in {city}; confirm it in passing"
    ]


def test_a_town_the_graph_does_not_hold_stays_a_town(resolver):
    """Lecco is in no venue name; the named-place fallback keeps it."""
    q, notes = read(resolver, city="Lecco")
    assert (q.venue, q.city, notes) == (None, "Lecco", [])


@pytest.mark.parametrize(
    "filed, name, field, want",
    [
        ("venue", "Fiume Lento", "artist", "Fiume Lento"),
        ("venue", "DJ Tramuntana", "artist", "DJ Tramuntana"),
        ("artist", "Blah Blah", "venue", "Blah Blah"),
        ("artist", "spazio 211", "venue", "sPAZIO211"),
    ],
)
def test_a_name_filed_under_the_wrong_kind_is_moved(resolver, filed, name, field, want):
    """The model guesses the kind of a name it does not know (prompt v12);
    the graph knows it under the other one."""
    q, notes = read(resolver, **{filed: name})
    assert getattr(q, field) == want and getattr(q, filed) is None
    assert notes == [f"read {name!r} as the {field} {want!r}; confirm it in passing"]


def test_a_name_only_the_titles_hold_is_known(resolver):
    """The Candlelight night is filed under its quartet, not under Morricone."""
    q, notes = read(resolver, artist="Morricone", city="Bergamo")
    assert (q.artist, q.doubts, notes) == ("Morricone", [], [])


def test_a_misspelled_city_and_artist(resolver):
    q, notes = read(resolver, city="bergmao", artist="trio nocturnos")
    assert q.city == "Bergamo" and q.artist == "Trio Nocturno"
    assert len(notes) == 2
