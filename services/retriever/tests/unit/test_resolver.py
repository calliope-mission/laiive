"""The resolver reads names against the graph — the graph is a Mock here;
the frozen-graph cases are in test_resolver_cases.py."""

import re
from unittest.mock import Mock

from laiive_shared.geocode import GeocodeResult

from agent.stages.classifier import Classification, Constraints, Profile
from agent.stages.resolver import Resolver, closest, same_name, title_regex

CITIES = ["Madrid", "Bergamo", "Lecce", "Marseille", "Torino"]
VENUES = {
    "Razzmatazz": "Barcelona",
    "Sala Apolo": "Barcelona",
    "Sala Apolo 2": "Barcelona",
    "Chorus Life Arena": "Bergamo",
    "Café Central": "Madrid",
    "Le Molotov": "Marseille",
    "Hiroshima Mon Amour": "Torino",
    "OGR": "Torino",
    "CPG Torino": "Torino",
    "Forge": "Bergamo",  # an act and a venue of one name
    "Dieci10 Bergamo": "Bergamo",
}
ARTISTS = ["Klangfeld", "Trio Nocturno", "Forge"]
# The names people use for a place that are not in its name.
ALIASES = {"Chorus Life Arena": ["Palabau"]}
# Names that upcoming events say in their own ("Candlelight: Coldplay").
IN_TITLES = [
    "candlelight: coldplay",
    "the jazz room: a tribute",
    "klangfelt",
    "swing my friend!",
]


def graph():
    neo4j = Mock()

    def read(cypher, params=None):
        if "$title" in cypher:
            title = params["title"].replace(r"[\p{L}\p{N}]", r"\w")
            said = any(re.match(title, name) for name in IN_TITLES)
            return [{"uid": "e1"}] if said else []
        if "EventGroup" in cypher:
            return [{"name": "Club to Club", "aliases": ["C2C"]}]
        if "(c:City)" in cypher and "Venue" not in cypher:
            return [{"names": CITIES}]
        if "Venue" in cypher:
            return [{"venues": [[n, c, ALIASES.get(n)] for n, c in VENUES.items()]}]
        return [{"names": ARTISTS}]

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


class TestTitles:
    """A name that sits in event titles only is no unknown name (step 4b)."""

    def test_an_act_nobody_is_filed_under_is_searched_without_a_doubt(self):
        q, notes = resolve(artist="Coldplay", city="Madrid")
        assert (q.artist, q.doubts, notes) == ("Coldplay", [], [])

    def test_a_series_filed_as_a_venue_is_looked_for_in_the_titles(self):
        q, notes = resolve(venue="The Jazz Room", city="Madrid")
        assert (q.artist, q.venue, q.doubts) == ("The Jazz Room", None, [])
        assert "no venue is called 'The Jazz Room', but events are" in notes[0]

    def test_a_name_the_titles_spell_is_no_misspelling(self):
        q, notes = resolve(artist="Klangfelt")
        assert (q.artist, notes) == ("Klangfelt", [])

    def test_a_tribute_to_someone_is_found_by_the_name_alone(self):
        for word in ("tribute", "tribute-band"):
            assert resolve(artist="Coldplay", genre=word)[0].genre is None
        assert resolve(genre="tribute")[0].genre == "tribute"
        assert resolve(artist="Coldplay", genre="jazz")[0].genre == "jazz"

    def test_a_genre_word_that_opens_a_nights_name_goes_back_to_it(self):
        q, notes = resolve(artist="My Friend", genre="swing", city="Madrid")
        assert (q.artist, q.genre, q.doubts, notes) == (
            "swing My Friend",
            None,
            [],
            [],
        )

    def test_the_title_has_to_say_it_as_whole_words(self):
        pattern = title_regex("Mr. Low")
        assert re.escape("mr. low") in pattern
        python = pattern.replace(r"[\p{L}\p{N}]", r"\w")
        assert re.match(python, "nye: mr. low & friends")
        assert not re.match(python, "mr. lowell")


class TestAliases:
    def test_a_venues_nickname_is_a_name_and_stays_as_typed(self):
        # The executor matches v.aliases_norm, so "palabau" needs no rewrite.
        q, notes = resolve(venue="palabau", city="Bergamo")
        assert (q.venue, notes) == ("palabau", [])

    def test_the_words_of_a_name_in_any_order_reach_it(self):
        names = ["Fires de Girona", "Festes de Sant Narcís", "Sala Apolo"]
        assert closest("girona fires", names) == ("Fires de Girona", "words")
        assert closest("festes sant narcis", names) == (
            "Festes de Sant Narcís",
            "words",
        )
        # One word is "contains"; a word the name does not have is nothing.
        assert closest("apolo", names) == ("Sala Apolo", "contains")
        assert closest("fires barcelona", names) == (None, "none")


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

    def test_the_same_name_is_a_form_of_the_first_word_or_a_near_exact_spelling(self):
        assert same_name("Hiro Mon Amour", "Hiroshima Mon Amour")  # a shorter form
        assert same_name("Molotov club", "Le Molotov")  # a longer one, article aside
        assert same_name("the Molotov", "Le Molotov")
        assert same_name("Hirochima Mon Amour", "Hiroshima Mon Amour")  # a typo
        assert not same_name("Velluto Nero", "Vetro Nero")  # a different word
        assert not same_name("OGR Torino", "CPG Torino")
        assert not same_name("Forge", "")

    def test_a_hit_carried_by_the_shared_city_word_alone_is_refused(self):
        """Live, 2026-10-18: "OGR Torino" was fuzzed to "CPG Torino" at 0.80."""
        assert closest("ogr torino", ["CPG Torino"]) == (None, "none")
        # A misspelling in the first word is still a misspelling.
        assert closest("hirosima mon amour", VENUES) == ("Hiroshima Mon Amour", "close")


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


class TestNumberName:
    """A venue with a number for a name is no hour."""

    @staticmethod
    def _read(message, **fields):
        c = Classification(
            query_type="event_search",
            moment="first_query",
            sub_queries=[Constraints(city="Bergamo", **fields)],
        )
        notes = Resolver(graph()).resolve(c, None, message)
        return c.sub_queries[0], notes

    def test_the_bar_is_read_and_the_hour_goes(self):
        for said in ("al dieci 10", "al Dieci10", "al dieci-10"):
            q, notes = self._read(f"concerti {said} a Bergamo", start_after="10:00")
            assert (q.venue, q.start_after, notes) == ("Dieci10 Bergamo", None, [])

    def test_the_evening_the_hour_brought_goes_with_it(self):
        fields = {"start_after": "22:00", "when": "tonight", "date_from": "2026-12-29"}
        q, _ = self._read("concerti al dieci 10", **fields)
        assert (q.when, q.date_from) == (None, None)
        q, _ = self._read("concerti al dieci 10 stasera", **fields)
        assert (q.when, q.date_from) == ("tonight", "2026-12-29")

    def test_an_hour_stays_an_hour(self):
        for said in ("dopo le 10", "alle dieci", "dalle dieci 100 concerti"):
            q, _ = self._read(f"concerti {said} a Bergamo", start_after="22:00")
            assert (q.venue, q.start_after) == (None, "22:00")


class TestNotCities:
    def test_a_town_left_out_is_spelled_as_the_town_searched(self):
        q, _ = resolve(city="bergmao", not_cities=["Bergmao", "Lecco"])
        assert (q.city, q.not_cities) == ("Bergamo", ["Bergamo", "Lecco"])


class TestVenueAsPlace:
    """A bare venue name the model filed as the city (docs/plans/done/name-clarifier.md)."""

    def test_the_venue_is_read_before_nominatim_is_asked(self):
        """Live, 2026-10-18: "the hiroshima tonight" searched Hiroshima, Japan."""
        geocoder = Mock()
        geocoder.geocode.return_value = GeocodeResult(
            34.4, 132.5, "JP", "Hiroshima, Japan"
        )
        q, notes = resolve(geocoder, city="the Hiroshima")
        assert (q.venue, q.city) == ("Hiroshima Mon Amour", None)
        assert notes == [
            "read 'the Hiroshima' as the venue 'Hiroshima Mon Amour' in Torino; confirm it in passing"
        ]
        geocoder.geocode.assert_not_called()

    def test_the_users_own_towns_are_read_first(self):
        """docs/plans/done/user-places.md: two venues of one name, the user's town wins."""
        neo4j = graph()
        venues = [["Teatro Sociale", "Como", None], ["Teatro Sociale", "Bergamo", None]]
        neo4j.execute_read.side_effect = lambda cypher, params=None: (
            [{"venues": venues}] if "Venue" in cypher else [{"names": CITIES}]
        )
        for towns, want in ((None, "Como"), (["Bergamo"], "Bergamo")):
            c = Classification(
                query_type="event_search",
                moment="first_query",
                sub_queries=[Constraints(city="teatro sociale")],
            )
            places = Profile(home_place=towns[0]) if towns else None
            notes = Resolver(neo4j).resolve(c, places)
            assert notes[0].endswith(f"in {want}; confirm it in passing"), towns

    def test_a_misspelled_venue_yields_to_a_real_place_of_that_name(self):
        geocoder = Mock()
        geocoder.geocode.return_value = None
        q, _ = resolve(geocoder, city="Razmatazz")
        assert (q.venue, q.city) == ("Razzmatazz", None)
        geocoder.geocode.return_value = GeocodeResult(
            41.0, 2.0, "ES", "Razmatazz, España"
        )
        q, notes = resolve(geocoder, city="Razmatazz")
        assert (q.venue, q.city, notes) == (None, "Razmatazz", [])

    def test_a_city_the_graph_holds_or_a_venue_already_named_is_left_alone(self):
        q, _ = resolve(city="Torino")
        assert (q.venue, q.city) == (None, "Torino")
        q, _ = resolve(city="Hiroshima", venue="Café Central")
        assert (q.venue, q.city) == ("Café Central", "Hiroshima")


class TestKind:
    """A name the model filed under the wrong kind (prompt v12 says to guess
    rather than drop) is moved to the one the graph knows it under."""

    def test_an_act_filed_as_a_venue_and_a_venue_filed_as_an_act(self):
        q, notes = resolve(venue="Klangfeldt")
        assert (q.artist, q.venue) == ("Klangfeld", None)
        assert notes == [
            "read 'Klangfeldt' as the artist 'Klangfeld'; confirm it in passing"
        ]
        q, notes = resolve(city="Madrid", artist="cafe central")
        assert (q.venue, q.artist) == ("Café Central", None)
        assert notes == [
            "read 'cafe central' as the venue 'Café Central'; confirm it in passing"
        ]

    def test_a_name_that_turns_out_a_venue_is_a_place_not_near_me(self):
        """Replay, 2026-10-19: "the hiroshima tonight" came as an artist near
        me and the search ran 50 km around the user, far from the club."""
        q, _ = resolve(artist="the hiroshima", near_me=True)
        assert (q.venue, q.artist, q.near_me) == ("Hiroshima Mon Amour", None, False)
        q, _ = resolve(city="the Hiroshima", near_me=True)
        assert (q.venue, q.city, q.near_me) == ("Hiroshima Mon Amour", None, False)

    def test_a_name_the_graph_holds_under_both_kinds_stays_as_filed(self):
        q, notes = resolve(venue="Forge")
        assert (q.artist, q.venue, notes) == (None, "Forge", [])
        q, notes = resolve(artist="Forge")
        assert (q.artist, q.venue, notes) == ("Forge", None, [])

    def test_the_other_kind_is_not_read_when_it_is_already_filled(self):
        q, notes = resolve(venue="Klangfeldt", artist="Trio Nocturno")
        assert (q.artist, q.venue) == ("Trio Nocturno", "Klangfeldt")
        assert notes == ["no venue called 'Klangfeldt' is known; say so"]


class TestDoubts:
    """What code cannot settle goes to the clarifier with the nearest names."""

    def test_a_name_under_both_kinds(self):
        q, notes = resolve(venue="Forge")
        assert notes == [] and q.venue == "Forge"
        assert q.doubts == [
            {
                "field": "venue",
                "asked": "Forge",
                "candidates": [
                    {"kind": "venue", "name": "Forge", "city": "Bergamo"},
                    {"kind": "artist", "name": "Forge"},
                ],
                "note": None,
            }
        ]

    def test_a_name_under_neither_kind_carries_its_note_and_the_nearest_names(self):
        q, notes = resolve(city="Marseille", venue="Molotov club")
        assert notes == ["no venue called 'Molotov club' is known in Marseille; say so"]
        assert q.doubts == [
            {
                "field": "venue",
                "asked": "Molotov club",
                "candidates": [
                    {"kind": "venue", "name": "Le Molotov", "city": "Marseille"}
                ],
                "note": notes[0],
            }
        ]
        q, notes = resolve(artist="Nobody Here")
        assert q.doubts[0]["field"] == "artist" and q.doubts[0]["note"] == notes[0]

    def test_a_town_nobody_knows(self):
        geocoder = Mock()
        geocoder.geocode.return_value = None
        q, notes = resolve(geocoder, city="Zxqv")
        assert (q.city, notes) == ("Zxqv", [])
        assert q.doubts == [
            {"field": "city", "asked": "Zxqv", "candidates": [], "note": None}
        ]

    def test_a_settled_name_leaves_no_doubt(self):
        for fields in (
            {"venue": "razmatazz"},
            {"city": "Bergamo"},
            {"artist": "Forge"},
        ):
            q, _ = resolve(**fields)
            assert q.doubts == [], fields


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

    def test_an_article_the_graph_spells_otherwise_is_rewritten(self):
        """The executor's CONTAINS on "the molotov" misses "le molotov"."""
        q, notes = resolve(city="Marseille", venue="the Molotov")
        assert q.venue == "Le Molotov"
        assert notes == [
            "read the venue 'the Molotov' as 'Le Molotov', the graph's spelling; confirm it in passing"
        ]

    def test_the_city_after_the_name_is_not_the_name(self):
        """Live, 2026-10-18: "OGR Torino" was fuzzed to "CPG Torino"."""
        q, notes = resolve(city="Torino", venue="OGR Torino")
        assert q.venue == "OGR"
        assert notes == [
            "read the venue 'OGR Torino' as 'OGR', the graph's spelling; confirm it in passing"
        ]
        q, notes = resolve(city="Torino", venue="CPG Torino")
        assert q.venue == "CPG Torino" and notes == []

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
            c for c in neo4j.execute_read.call_args_list if "$city_norm" in c[0][0]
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
