"""The resolver reads names against the graph — the graph is a Mock here;
the frozen-graph cases are in test_resolver_cases.py."""

from unittest.mock import Mock

from laiive_shared.geocode import GeocodeResult

from agent.classifier import Classification, Constraints
from agent.resolver import Resolver, closest

CITIES = ["Madrid", "Bergamo", "Lecce", "Marseille"]
VENUES = [
    "Razzmatazz",
    "Sala Apolo",
    "Sala Apolo 2",
    "Chorus Life Arena",
    "Café Central",
]
ARTISTS = ["Klangfeld", "Trio Nocturno"]


def graph():
    neo4j = Mock()

    def read(cypher, params=None):
        if "(c:City)" in cypher and "Venue" not in cypher:
            names = CITIES
        elif "Venue" in cypher:
            names = VENUES
        else:
            names = ARTISTS
        return [{"name": n} for n in names]

    neo4j.execute_read.side_effect = read
    return neo4j


def resolve(geocoder=None, **fields):
    c = Classification(
        query_type="event_search",
        moment="first_query",
        sub_queries=[Constraints(**fields)],
    )
    notes = Resolver(graph(), geocoder=geocoder).resolve(c)
    return c.sub_queries[0], notes


class TestClosest:
    def test_the_executor_already_matches_exact_and_contains(self):
        assert closest("cafe central", VENUES) == ("Café Central", "exact")
        assert closest("apolo", VENUES) == ("Sala Apolo", "contains")  # the shortest

    def test_a_leading_article_is_not_part_of_the_name(self):
        """Live, 2026-10-14: "molotof" missed "Le Molotov" by the article."""
        assert closest("molotof", ["Le Molotov"]) == ("Le Molotov", "close")
        assert closest("the molotov", ["Le Molotov"]) == ("Le Molotov", "exact")

    def test_a_venue_written_as_one_word_is_found(self):
        """Feedback thread name-spelling: "ChorusLife" found half the venue."""
        assert closest("choruslife", VENUES) == ("Chorus Life Arena", "squeezed")

    def test_a_misspelling_is_found_and_a_different_name_is_not(self):
        assert closest("razmatazz", VENUES) == ("Razzmatazz", "close")
        assert closest("sala apollo", VENUES) == ("Sala Apolo", "close")
        assert closest("the cavern", VENUES) == (None, "none")


class TestCity:
    def test_a_city_the_graph_holds_is_left_as_typed(self):
        q, notes = resolve(city="Bergamo")
        assert q.city == "Bergamo" and notes == []

    def test_a_misspelling_with_no_place_behind_it_is_corrected(self):
        geocoder = Mock()
        geocoder.geocode.return_value = None
        q, notes = resolve(geocoder, city="Bergmao")
        assert q.city == "Bergamo"
        assert notes == [
            "read the city 'Bergmao' as 'Bergamo', the graph's spelling; confirm it in passing"
        ]

    def test_an_exonym_is_the_local_name_nominatim_gives(self):
        geocoder = Mock()
        geocoder.geocode.return_value = GeocodeResult(
            43.3, 5.4, "FR", "Marseille, Bouches-du-Rhône, France"
        )
        q, notes = resolve(geocoder, city="Marsella")
        assert q.city == "Marseille" and "'Marsella' as 'Marseille'" in notes[0]
        geocoder.geocode.assert_called_once_with("Marsella")

    def test_a_real_place_is_never_fuzzed_into_a_neighbour(self):
        """Lecco scores Lecce 0.8; it is a town of its own, not a typo."""
        geocoder = Mock()
        geocoder.geocode.return_value = GeocodeResult(
            45.85, 9.39, "IT", "Lecco, Lombardia, Italia"
        )
        q, notes = resolve(geocoder, city="Lecco")
        assert q.city == "Lecco" and notes == []

    def test_without_a_geocoder_only_the_fuzz_runs(self):
        q, notes = resolve(city="Lecco")
        assert q.city == "Lecce"  # the known ceiling without Nominatim


class TestVenueAndArtist:
    def test_the_venue_takes_the_graphs_spelling_and_the_reply_is_told(self):
        q, notes = resolve(city="Madrid", venue="razmatazz")
        assert q.venue == "Razzmatazz"
        assert notes == [
            "read the venue 'razmatazz' as 'Razzmatazz', the graph's spelling; confirm it in passing"
        ]

    def test_a_venue_the_executor_already_finds_is_left_alone(self):
        q, notes = resolve(venue="apolo")
        assert q.venue == "apolo" and notes == []

    def test_an_unknown_venue_is_said_so(self):
        q, notes = resolve(city="Bergamo", venue="The Cavern")
        assert q.venue == "The Cavern"
        assert notes == ["no venue called 'The Cavern' is known in Bergamo; say so"]

    def test_the_venue_list_is_the_citys(self):
        neo4j = graph()
        c = Classification(
            query_type="event_search",
            moment="first_query",
            sub_queries=[Constraints(city="Bergamo", venue="druso")],
        )
        Resolver(neo4j).resolve(c)
        venue_read = [
            c for c in neo4j.execute_read.call_args_list if "Venue" in c[0][0]
        ]
        assert venue_read[0][0][1] == {"city_norm": "bergamo"}

    def test_an_artist_is_read_the_same_way(self):
        q, notes = resolve(artist="Klangfeldt")
        assert q.artist == "Klangfeld" and "the artist 'Klangfeldt'" in notes[0]
        q, notes = resolve(artist="Nobody Here")
        assert q.artist == "Nobody Here" and notes == [
            "no artist called 'Nobody Here' is known; say so"
        ]

    def test_nothing_named_reads_nothing(self):
        neo4j = graph()
        c = Classification(
            query_type="event_search",
            moment="first_query",
            sub_queries=[Constraints(genre="jazz")],
        )
        assert Resolver(neo4j).resolve(c) == []
        neo4j.execute_read.assert_not_called()

    def test_a_graph_error_never_fails_the_turn(self):
        neo4j = Mock()
        neo4j.execute_read.side_effect = Exception("down")
        c = Classification(
            query_type="event_search",
            moment="first_query",
            sub_queries=[Constraints(city="X")],
        )
        assert Resolver(neo4j).resolve(c) == [] and c.sub_queries[0].city == "X"
