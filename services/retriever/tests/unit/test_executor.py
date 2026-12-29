"""Executor unit tests — query builders are pure functions, execution mocked."""

from unittest.mock import Mock

from agent.stages.classifier import Constraints, Profile
from agent.stages.executor import (
    STANDARD_RETURN,
    Executor,
    _constraint_clauses,
    _vibe_words,
    build_bbox_query,
    build_count_query,
    build_uid_query,
    build_nearby_query,
    build_template_query,
    build_vector_query,
    pad_bbox,
    rows_to_cards,
    title_note,
)
from agent.stages.router import ExecutionPlan, PlanKind
from laiive_shared import EventCard
from laiive_shared.geocode import GeocodeResult

STANDARD_ROW = {
    "uid": "e1",
    "name": "Klangfeld Nacht",
    "description": "hypnotic techno",
    "start_at": "2026-08-15T23:00:00+00:00",
    "price_min": 20.0,
    "price_max": 20.0,
    "price_currency": "EUR",
    "ticket_url": "https://tickets.example/1",
    "source": "seed",
    "venue": "Berghain",
    "venue_type": "club",
    "city": "Berlin",
    "lat": 52.5111,
    "lng": 13.4433,
    # Every nearby read carries one; the ring cut reads it.
    "distance_m": 1200.0,
    "artists": ["Klangfeld", "DJ Petra"],
}
FIVE_ROWS = [{**STANDARD_ROW, "uid": f"e{i}"} for i in range(5)]


class TestTemplateQuery:
    def test_city_and_genre_filters(self):
        cypher, params = build_template_query(
            Constraints(city="Café City", genre="jazz")
        )
        assert "c.name_norm = $city_norm" in cypher
        assert params["city_norm"] == "cafe city"  # normalized
        assert "HAS_GENRE" in cypher
        assert params["genres"] == ["jazz"]
        assert "e.status = 'scheduled'" in cypher
        assert "e.start_at >= datetime()" in cypher  # upcoming by default

    def test_a_venue_is_matched_by_its_name_or_a_nickname(self):
        cypher, params = build_template_query(Constraints(city="Bergamo", venue="BAU"))
        assert "$venue_norm IN coalesce(v.aliases_norm, [])" in cypher
        assert params["venue_norm"] == "bau"

    def test_date_range_replaces_default_upcoming(self):
        cypher, params = build_template_query(
            Constraints(
                city="Berlin",
                date_from="2026-09-01T00:00:00",
                date_to="2026-09-02T00:00:00",
            )
        )
        assert "localdatetime(e.start_at) >= localdatetime($date_from)" in cypher
        assert "localdatetime(e.start_at) < localdatetime($date_to)" in cypher
        assert "e.start_at >= datetime()" not in cypher

    def test_a_date_window_is_read_on_the_venues_clock(self):
        """A window is a wall-clock question. datetime() would read the naive
        bounds as UTC and compare them against a zoned instant, shifting every
        window by the venue's offset — a 19:00 Madrid gig fell out of
        "tonight" and 01:00 the next local morning fell in."""
        cypher, _ = build_template_query(
            Constraints(date_from="2026-08-22T18:00:00", date_to="2026-08-23T06:00:00")
        )
        # The zoned form must not survive on either bound. Checked as the
        # whole clause because "localdatetime($date_from)" contains
        # "datetime($date_from)" as a substring.
        assert "e.start_at >= datetime($date_from)" not in cypher
        assert "e.start_at < datetime($date_to)" not in cypher
        assert "localdatetime(e.start_at) >= localdatetime($date_from)" in cypher
        assert "localdatetime(e.start_at) < localdatetime($date_to)" in cypher

    def test_upcoming_default_stays_an_instant_comparison(self):
        """ "Still to come" is the same moment in every zone, so the default is
        the one clause that must NOT become a wall-clock comparison."""
        cypher, _ = build_template_query(Constraints(city="Berlin"))
        assert "e.start_at >= datetime()" in cypher
        assert "localdatetime" not in cypher

    def test_a_listing_with_no_time_is_placed_by_its_date(self):
        """Stored at its day's midnight, it read as the night before's 00:30
        set: on a Friday, "tonight" (18:00 to 06:00) answered Saturday's
        listings and dropped Friday's (live, 2026-10-23)."""
        cypher, _ = build_template_query(
            Constraints(date_from="2026-10-23T18:00:00", date_to="2026-10-24T06:00:00")
        )
        assert (
            "CASE WHEN e.start_time_known = false"
            " THEN date(e.start_at) >= date(localdatetime($date_from))"
        ) in cypher
        assert (
            "CASE WHEN e.start_time_known = false"
            " THEN date(e.start_at) < date(localdatetime($date_to))"
        ) in cypher
        upcoming, _ = build_template_query(Constraints(city="Berlin"))
        assert "(e.start_time_known = false AND date(e.start_at) >= date())" in upcoming

    def test_a_start_hour_is_a_wall_clock_filter_that_takes_the_small_hours(self):
        cypher, params = build_template_query(
            Constraints(city="Madrid", start_after="22:00")
        )
        assert "localtime(e.start_at) >= localtime($start_after)" in cypher
        assert "OR localtime(e.start_at) < localtime($night_end)" in cypher
        assert params["start_after"] == "22:00" and params["night_end"] == "06:00"
        # A listing with no time cannot say when it starts.
        assert "coalesce(e.start_time_known, true)" in cypher

    def test_a_daytime_start_hour_does_not_wrap_into_the_night(self):
        cypher, params = build_template_query(Constraints(start_after="11:00"))
        assert "localtime(e.start_at) >= localtime($start_after)" in cypher
        assert "night_end" not in cypher and "night_end" not in params

    def test_after_midnight_is_the_small_hours_only(self):
        """'dopo mezzanotte' at a club is the 00:30 set, not every timed night
        (retrieval case venue-after-midnight)."""
        cypher, params = build_template_query(Constraints(start_after="00:00"))
        assert (
            "(localtime(e.start_at) >= localtime($start_after) AND "
            "localtime(e.start_at) < localtime($night_end))" in cypher
        )
        assert params["night_end"] == "06:00"

    def test_a_before_hour_is_the_latest_start_and_never_after(self):
        """Owner, 2026-10-18: "before 9" is about the start. An evening bound
        keeps the small hours out: a 00:30 set is not before nine."""
        cypher, params = build_template_query(Constraints(start_before="21:00"))
        assert (
            "(localtime(e.start_at) >= localtime($night_end) AND "
            "localtime(e.start_at) < localtime($start_before))" in cypher
        )
        assert params["start_before"] == "21:00" and "start_after" not in params
        assert "coalesce(e.start_time_known, true)" in cypher

    def test_before_the_small_hours_takes_the_evening_too(self):
        cypher, params = build_template_query(Constraints(start_before="02:00"))
        assert (
            "(localtime(e.start_at) < localtime($start_before) OR "
            "localtime(e.start_at) >= localtime($evening))" in cypher
        )
        assert params["evening"] == "18:00" and "night_end" not in params

    def test_an_evening_end_hour_stops_the_after_hour_wrapping(self):
        """ "Between 8 and 11pm" is 20:00 to 23:00, with no 00:30 set."""
        cypher, params = build_template_query(
            Constraints(start_after="20:00", start_before="23:00")
        )
        assert "OR localtime(e.start_at) < localtime($night_end)" not in cypher
        assert "localtime(e.start_at) >= localtime($start_after)" in cypher
        assert (params["start_after"], params["start_before"]) == ("20:00", "23:00")
        # An end in the small hours keeps the wrap: "after 10pm, before 2am".
        cypher, _ = build_template_query(
            Constraints(start_after="22:00", start_before="02:00")
        )
        assert "OR localtime(e.start_at) < localtime($night_end)" in cypher

    def test_artist_venue_type_and_price(self):
        cypher, params = build_template_query(
            Constraints(artist="Niña de las Dunas", venue_type="club", price_max=20)
        )
        assert params["artist_norm"] == "nina de las dunas"
        assert "v.venue_type = $venue_type" in cypher
        assert "e.price_min <= $price_max" in cypher

    def test_country_filter(self):
        _, params = build_template_query(Constraints(country_code="es"))
        assert params["country_code"] == "ES"

    def test_values_never_inlined(self):
        cypher, _ = build_template_query(Constraints(city="Berlin'}) DETACH DELETE (e"))
        assert "DETACH" not in cypher  # values only travel as parameters


class TestNearbyQuery:
    def test_shape(self):
        cypher, params = build_nearby_query(
            Constraints(genre="techno"), 52.52, 13.405, 10.0
        )
        assert "point.distance" in cypher
        assert "v.location IS NOT NULL" in cypher
        assert "e.start_at >= datetime()" in cypher  # the missing filter, fixed
        assert "distance_m" in cypher
        assert params["radius_m"] == 10000


class TestVectorQuery:
    def test_shape(self):
        cypher, params = build_vector_query(
            Constraints(free_text="candle-lit jazz", city="Madrid")
        )
        assert "score >= $threshold" in cypher
        # Filtered before it is scored: the index's nearest 20 were mostly
        # over or in another city.
        assert "queryNodes" not in cypher
        assert cypher.index("c.name_norm = $city_norm") < cypher.index(
            "vector.similarity.cosine"
        )


class TestVibe:
    """A vibe sorts what the other words find, and drops nothing (step 4a)."""

    HERE = {"latitude": 52.52, "longitude": 13.405}

    def run(self, kind, rows, embed=None, **constraints):
        neo4j = Mock()
        neo4j.execute_read.return_value = rows
        embed = embed or Mock(return_value=[0.1])
        plan = ExecutionPlan(kind, Constraints(free_text="intimate", **constraints))
        return Executor(neo4j, embed_fn=embed).execute(plan, self.HERE), neo4j

    def test_it_sorts_and_has_no_threshold(self):
        outcome, neo4j = self.run(PlanKind.TEMPLATE, FIVE_ROWS, venue="Sala")
        cypher, params = neo4j.execute_read.call_args[0]
        assert "ORDER BY vibe DESC, start_at" in cypher and "threshold" not in params
        assert params["embedding"] == [0.1] and params["limit"] == 50
        assert "only sorted, the closest to 'intimate' first" in outcome.note

    def test_a_town_comes_before_the_better_fits_an_hour_away(self):
        cypher, params = build_nearby_query(Constraints(), 45.0, 9.0, 50, [0.1], 20)
        assert "distance_m > $from_m), vibe DESC" in cypher
        assert params["from_m"] == 20000
        cypher, params = build_nearby_query(Constraints(), 45.0, 9.0, 50)
        assert "vibe" not in cypher and "embedding" not in params

    def test_near_me_is_no_longer_said_to_be_nearest_first(self):
        rows = [
            {**STANDARD_ROW, "uid": f"e{i}", "name": f"n{i}", "distance_m": 100.0}
            for i in range(5)
        ]
        outcome, _ = self.run(PlanKind.NEARBY, rows, near_me=True)
        assert len(outcome.cards) == 5
        assert "nearest first" not in outcome.note and "within" in outcome.note

    def test_a_failed_embedding_still_answers_and_says_so(self):
        outcome, neo4j = self.run(
            PlanKind.TEMPLATE,
            FIVE_ROWS,
            embed=Mock(side_effect=RuntimeError("no embedding")),
            venue="Sala",
        )
        assert outcome.cards and not outcome.error
        assert "ORDER BY start_at" in neo4j.execute_read.call_args[0][0]
        assert "could not be used to sort" in outcome.note

    def test_the_other_nights_of_a_show_come_after_the_rest(self):
        rows = [
            {**STANDARD_ROW, "uid": uid, "name": name}
            for uid, name in (("a1", "A"), ("a2", "A"), ("b1", "B"), ("a3", "A"))
        ]
        outcome, _ = self.run(PlanKind.TEMPLATE, rows, venue="Sala")
        assert [c.uid for c in outcome.cards] == ["a1", "b1", "a2", "a3"]


class TestVenueKind:
    """ "Clubs in Milano" hid the 734 events at venues with no kind (2026-12-29)."""

    def test_a_venue_with_no_kind_comes_after_the_known_ones(self):
        cypher, params = build_template_query(Constraints(venue_type="club"), [0.1])
        assert "(v.venue_type = $venue_type OR v.venue_type IS NULL)" in cypher
        known = "coalesce(venue_type = $venue_type, false)"
        # The known ones stay by date; only the others are sorted by likeness.
        assert (
            f"ORDER BY {known} DESC, CASE WHEN {known} THEN 0 ELSE vibe END DESC, "
            "start_at" in cypher
        )
        assert params["venue_type"] == "club"
        cypher, _ = build_template_query(
            Constraints(venue_type="bar", free_text="cosy"), [0.1]
        )
        assert f"ORDER BY {known} DESC, vibe DESC, start_at" in cypher

    def test_an_arena_stays_an_arena(self):
        for kind in ("arena", "open_air"):
            cypher, _ = build_template_query(Constraints(venue_type=kind))
            assert "venue_type IS NULL" not in cypher
            assert "ORDER BY start_at" in cypher

    def test_the_reply_is_told_which_venues_are_known(self):
        rows = [
            {**STANDARD_ROW, "uid": f"e{i}", "name": f"n{i}", "venue_type": kind}
            for i, kind in enumerate([None, "club", None, None, "club"])
        ]
        neo4j = Mock()
        neo4j.execute_read.return_value = rows
        embed = Mock(return_value=[0.1])
        run = Executor(neo4j, embed_fn=embed).execute
        plan = ExecutionPlan(PlanKind.TEMPLATE, Constraints(venue_type="club"))
        outcome = run(plan)
        embed.assert_called_once_with("a club night with DJs and dancing")
        assert [c.uid for c in outcome.cards] == ["e1", "e4", "e0", "e2", "e3"]
        assert "2 of these 5 are at a venue filed as a club" in outcome.note
        assert "closest to" not in outcome.note
        neo4j.execute_read.return_value = [
            {**row, "venue_type": "club"} for row in rows
        ]
        assert run(plan).note is None


class TestNamesInTitles:
    """ "Coldplay" was in 54 upcoming titles and on 5 line-ups (2026-12-29)."""

    def test_a_name_is_read_in_the_title_too_and_the_act_itself_comes_first(self):
        cypher, params = build_template_query(Constraints(artist="Coldplay"))
        assert "OR e.name_norm =~ $artist_title)" in cypher
        assert "coldplay" in params["artist_title"]
        assert "ORDER BY plays DESC, start_at" in cypher
        cypher, _ = build_nearby_query(Constraints(artist="Coldplay"), 45.0, 9.0, 50)
        assert "AS distance_m" in cypher and "ORDER BY plays DESC, distance_m" in cypher
        assert "plays" not in build_template_query(Constraints(city="Bergamo"))[0]

    def test_the_reply_is_told_who_is_only_in_the_title(self):
        rows = [
            {**STANDARD_ROW, "uid": f"e{i}", "artists": artists}
            for i, artists in enumerate([["Klangfeld"], ["Quartet"], [], [], []])
        ]
        neo4j = Mock()
        neo4j.execute_read.return_value = rows
        plan = ExecutionPlan(PlanKind.TEMPLATE, Constraints(artist="Klangfeld"))
        note = Executor(neo4j, embed_fn=Mock()).execute(plan).note
        assert "4 of these 5 only have 'Klangfeld' in the event's name" in note
        neo4j.execute_read.return_value = [rows[0]] * 5
        assert Executor(neo4j, embed_fn=Mock()).execute(plan).note is None


class TestCardMapping:
    def test_standard_row_to_card(self):
        card = rows_to_cards([dict(STANDARD_ROW, distance_m=365.0)])[0]
        assert card.uid == "e1"
        assert card.artists == ["Klangfeld", "DJ Petra"]
        assert card.lat == 52.5111
        assert card.distance_km == 0.36
        assert card.source == "seed"


class TestExecutorDispatch:
    def test_template_plan_executes_and_maps(self):
        neo4j = Mock()
        neo4j.execute_read.return_value = [STANDARD_ROW]
        executor = Executor(neo4j, embed_fn=Mock())
        outcome = executor.execute(
            ExecutionPlan(PlanKind.TEMPLATE, Constraints(city="Berlin"))
        )
        assert outcome.error is None
        assert outcome.cards[0].name == "Klangfeld Nacht"
        assert outcome.cypher is not None  # cypher always reported

    def test_a_start_hour_tells_the_reply_what_was_left_out(self):
        neo4j = Mock()
        neo4j.execute_read.return_value = FIVE_ROWS
        executor = Executor(neo4j, embed_fn=Mock())
        outcome = executor.execute(
            ExecutionPlan(
                PlanKind.TEMPLATE, Constraints(city="Berlin", start_after="22:00")
            )
        )
        assert "at or after 22:00" in outcome.note
        assert "no time were left out" in outcome.note

    def test_an_end_hour_names_the_window_in_the_note(self):
        neo4j = Mock()
        neo4j.execute_read.return_value = FIVE_ROWS
        executor = Executor(neo4j, embed_fn=Mock())
        before = executor.execute(
            ExecutionPlan(
                PlanKind.TEMPLATE, Constraints(city="Berlin", start_before="21:00")
            )
        )
        assert "known start time before 21:00" in before.note
        both = executor.execute(
            ExecutionPlan(
                PlanKind.TEMPLATE,
                Constraints(city="Berlin", start_after="20:00", start_before="23:00"),
            )
        )
        assert "between 20:00 and 23:00" in both.note

    def test_vector_plan_embeds_free_text(self):
        neo4j = Mock()
        neo4j.execute_read.return_value = []
        embed = Mock(return_value=[0.1] * 1536)
        executor = Executor(neo4j, embed_fn=embed)
        executor.execute(
            ExecutionPlan(PlanKind.VECTOR, Constraints(free_text="dreamy shoegaze"))
        )
        embed.assert_called_once_with("dreamy shoegaze")
        params = neo4j.execute_read.call_args[0][1]
        assert params["embedding"] == [0.1] * 1536

    HERE = {"latitude": 52.52, "longitude": 13.405}

    def nearby(self, rows, **constraints):
        neo4j = Mock()
        neo4j.execute_read.return_value = rows
        executor = Executor(neo4j, embed_fn=Mock())
        plan = ExecutionPlan(PlanKind.NEARBY, Constraints(near_me=True, **constraints))
        return executor.execute(plan, location=self.HERE), neo4j

    def test_nearby_cuts_the_smallest_ring_with_enough_events(self):
        """One read out to the cap; the rings are cut on the distance each row
        carries. Five rows inside 3 km: the 3 km ring answers, and the reply
        is told to offer the next one."""
        from config import settings

        metres = [500, 1500, 1800, 2500, 2900, 4000, 20000]
        outcome, neo4j = self.nearby(
            [
                {**STANDARD_ROW, "uid": f"e{i}", "distance_m": float(d)}
                for i, d in enumerate(metres)
            ]
        )
        assert neo4j.execute_read.call_count == 1
        assert neo4j.execute_read.call_args[0][1]["radius_m"] == (
            settings.location_radius_steps[-1] * 1000
        )
        assert outcome.within_km == 3.0
        assert [c.distance_km for c in outcome.cards] == [0.5, 1.5, 1.8, 2.5, 2.9]
        assert "within 3 km" in outcome.note and "up to 5 km" in outcome.note

    def test_nothing_near_is_answered_from_the_cap_with_no_offer(self):
        outcome, _ = self.nearby([])
        assert outcome.cards == [] and outcome.within_km == 50.0
        assert "nothing within 50 km" in outcome.note
        assert "look further" not in outcome.note

    def test_a_ring_past_ten_km_offers_nothing_further(self):
        outcome, _ = self.nearby(
            [{**STANDARD_ROW, "uid": f"e{i}", "distance_m": 12000.0} for i in range(5)]
        )
        assert outcome.within_km == 15.0
        assert "look further" not in outcome.note

    def test_an_explicit_radius_is_one_ring(self):
        outcome, neo4j = self.nearby([], radius_km=3.0)
        assert neo4j.execute_read.call_count == 1
        assert neo4j.execute_read.call_args[0][1]["radius_m"] == 3000.0
        assert outcome.within_km == 3.0


class TestGeocodePrecisionRanking:
    """Nearby search has to distrust the pins the repair sweep flagged.

    A 'suspect' location is one the backfill measured as being outside its own
    city — worse than no location, because it places the event confidently
    somewhere it is not. A 'city_centroid' one only means "somewhere in this
    city", so it stays findable but sorts behind anything actually located.
    """

    def build(self):
        return build_nearby_query(
            Constraints(near_me=True), lat=52.52, lng=13.405, radius_km=5.0
        )

    def test_suspect_locations_are_excluded(self):
        cypher, _ = self.build()
        assert "coalesce(v.geocode_precision, 'venue') <> 'suspect'" in cypher

    def test_rows_predating_the_flag_are_still_trusted(self):
        """A NULL precision is legacy data, not a known-bad pin."""
        cypher, _ = self.build()
        assert "coalesce(v.geocode_precision, 'venue')" in cypher

    def test_centroid_pins_are_penalised_in_the_sort_only(self):
        from config import settings

        cypher, params = self.build()
        assert (
            "ORDER BY distance_m + CASE WHEN v.geocode_precision = 'city_centroid'"
            in cypher
        )
        assert params["centroid_penalty_m"] == (
            settings.location_centroid_penalty_km * 1000
        )
        # the distance the card reports stays the true one
        assert ", distance_m" in cypher

    def test_template_and_vector_paths_neither_filter_nor_rank_on_it(self):
        """Only nearby ranks on location, so only nearby pays for the check.

        Both still *return* the flag — every card says how much its pin is
        worth — but neither hides a row or reorders one because of it.
        """
        for cypher, _ in (
            build_template_query(Constraints(city="Berlin")),
            build_vector_query(Constraints(free_text="loud")),
        ):
            assert "v.geocode_precision AS geocode_precision" in cypher
            assert "coalesce(v.geocode_precision" not in cypher
            assert "CASE WHEN v.geocode_precision" not in cypher


class TestNamedPlaceFallback:
    """A named place that is not a City node: "techno in Kreuzberg".

    The classifier has nowhere else to put a place name, so it arrives as
    `city` and matches no City node. Rather than answer nothing, the place is
    geocoded to a bounding box — but only after the ordinary template returned
    zero rows, so a real city with events never pays for the extra lookup.
    """

    KREUZBERG = GeocodeResult(
        lat=52.4979,
        lng=13.4184,
        country_code="DE",
        display_name="Friedrichshain-Kreuzberg, Berlin",
        bbox=(52.4823, 52.5170, 13.3823, 13.4657),
    )
    CATALONIA = GeocodeResult(
        lat=41.8,
        lng=1.5,
        country_code="ES",
        display_name="Catalunya, España",
        bbox=(40.5, 42.9, 0.15, 3.33),
    )

    def executor(self, rows, geocoder=None):
        neo4j = Mock()
        # Any read past the scripted ones finds nothing (the widening steps).
        neo4j.execute_read.side_effect = [*rows, *[[]] * 10]
        ex = Executor(neo4j, embed_fn=Mock(), geocoder=geocoder)
        return ex, neo4j

    def run(self, ex, city="Kreuzberg", **kwargs):
        return ex.execute(
            ExecutionPlan(PlanKind.TEMPLATE, Constraints(city=city, **kwargs))
        )

    def test_zero_rows_for_a_place_are_retried_as_a_bbox(self):
        geocoder = Mock()
        geocoder.geocode.return_value = self.KREUZBERG
        ex, neo4j = self.executor([[], [STANDARD_ROW]], geocoder)
        outcome = self.run(ex)
        assert [c.name for c in outcome.cards] == ["Klangfeld Nacht"]
        geocoder.geocode.assert_called_with("Kreuzberg")  # the real one caches
        params = neo4j.execute_read.call_args_list[1][0][1]  # the bbox read
        assert (params["south"], params["north"]) == (52.4823, 52.5170)
        assert (params["west"], params["east"]) == (13.3823, 13.4657)

    def test_a_city_that_has_events_never_geocodes(self):
        """The happy path must stay free of Nominatim — this is the whole
        design constraint. The 20 km ring (2026-11-12) reads the graph's own
        City centre instead."""
        geocoder = Mock()
        centre = [{"lat": 52.52, "lng": 13.405}]
        circle = [{**row, "distance_m": 500.0} for row in FIVE_ROWS]
        ex, _ = self.executor([FIVE_ROWS, centre, circle], geocoder)
        outcome = self.run(ex, city="Berlin")
        assert len(outcome.cards) == 5 and outcome.within_km == 20.0
        geocoder.geocode.assert_not_called()

    def test_other_constraints_survive_the_retry(self):
        geocoder = Mock()
        geocoder.geocode.return_value = self.KREUZBERG
        ex, neo4j = self.executor([[], [STANDARD_ROW]], geocoder)
        self.run(ex, genre="techno")
        cypher, params = neo4j.execute_read.call_args_list[1][0]
        assert params["genres"] == ["techno"]
        assert "c.name_norm = $city_norm" not in cypher  # the box replaced it
        assert "city_norm" not in params

    def test_a_region_sized_box_is_refused(self):
        """ "in Catalonia" would box in the whole graph and filter nothing."""
        geocoder = Mock()
        geocoder.geocode.return_value = self.CATALONIA
        ex, neo4j = self.executor([[]], geocoder)
        outcome = self.run(ex, city="Catalonia")
        assert outcome.cards == []
        assert (
            neo4j.execute_read.call_count == 2
        )  # template + City lookup; never retried

    def test_a_place_with_no_box_is_refused(self):
        geocoder = Mock()
        geocoder.geocode.return_value = GeocodeResult(1.0, 2.0, "DE", "somewhere")
        ex, neo4j = self.executor([[]], geocoder)
        assert self.run(ex).cards == []
        assert neo4j.execute_read.call_count == 2  # template + City lookup

    def test_an_unresolvable_place_keeps_the_empty_answer(self):
        geocoder = Mock()
        geocoder.geocode.return_value = None
        ex, _ = self.executor([[]], geocoder)
        outcome = self.run(ex, city="Nowheresville")
        assert outcome.cards == [] and outcome.error is None
        assert "c.name_norm = $city_norm" in outcome.cypher  # the template's

    def test_a_box_with_no_events_keeps_the_empty_answer(self):
        geocoder = Mock()
        geocoder.geocode.return_value = self.KREUZBERG
        ex, _ = self.executor([[], []], geocoder)
        outcome = self.run(ex)
        assert outcome.cards == []
        assert "c.name_norm = $city_norm" in outcome.cypher

    def test_without_a_geocoder_nothing_changes(self):
        ex, neo4j = self.executor([[]])
        assert self.run(ex).cards == []
        assert neo4j.execute_read.call_count == 2  # template + City lookup


class TestBboxQuery:
    def build(self, **kwargs):
        return build_bbox_query(
            Constraints(city="Kreuzberg", **kwargs), (52.48, 52.51, 13.38, 13.46)
        )

    def test_only_venue_precision_pins_are_inside_a_neighbourhood(self):
        """A centroid pin sits in whichever central district contains it.

        Ranking it down (what nearby does) is not enough here: "in Mitte" would
        list every un-located venue in Berlin, which is a wrong answer rather
        than an imprecise one.
        """
        cypher, _ = self.build()
        assert "coalesce(v.geocode_precision, 'venue') = 'venue'" in cypher
        assert "v.location IS NOT NULL" in cypher

    def test_the_box_is_a_filter_not_a_ranking(self):
        cypher, params = self.build()
        assert "v.location.latitude >= $south" in cypher
        assert "v.location.longitude <= $east" in cypher
        assert "ORDER BY start_at" in cypher  # date order, as the template
        assert params["south"] == 52.48 and params["east"] == 13.46


class TestPrecisionOnTheCard:
    """The card has to say how much its pin is worth, or the map overstates it."""

    def test_a_city_centroid_keeps_its_precision_and_loses_its_pin(self):
        """Twenty nights on the centroid read as a venue (owner, 2026-10-15)."""
        row = {**STANDARD_ROW, "geocode_precision": "city_centroid"}
        card = rows_to_cards([row])[0]
        assert card.geocode_precision == "city_centroid"  # the card still says so
        assert card.lat is None and card.lng is None

    def test_a_venue_named_after_its_city_is_not_a_place(self):
        """The listing gave only the town; its pin is the town's own point."""
        row = {**STANDARD_ROW, "venue": "Berlin", "geocode_precision": "venue"}
        card = rows_to_cards([row])[0]
        assert card.venue == "Berlin"  # the card is honest about what it has
        assert card.lat is None and card.lng is None

    def test_a_suspect_pin_loses_its_coordinates(self):
        """Known-wrong is not the same as imprecise: it is not drawn at all."""
        row = {**STANDARD_ROW, "geocode_precision": "suspect"}
        card = rows_to_cards([row])[0]
        assert card.lat is None and card.lng is None
        assert card.name == "Klangfeld Nacht"  # the event itself survives

    def test_legacy_rows_stay_trusted(self):
        card = rows_to_cards([STANDARD_ROW])[0]
        assert card.geocode_precision is None
        assert (card.lat, card.lng) == (52.5111, 13.4433)


class TestBboxPadding:
    """Nominatim answers a place with whatever object carries the name.

    For seven of the 22 places measured that is a square, a street or a
    building, not the district: Lavapiés, Poblenou and Barceloneta all come
    back as a 10 m box. Unpadded, those match only a venue standing on the
    exact same coordinate — which is to say, never.
    """

    POINT = (41.3874, 41.3874, 2.1900, 2.1900)  # Poblenou, as OSM answers it

    def test_a_point_becomes_the_smallest_plausible_place(self):
        south, north, west, east = pad_bbox(self.POINT)
        assert round((north - south) * 111.32, 1) == 2.0
        # Longitude degrees are shorter this far north, so the pad is wider.
        assert (east - west) > (north - south)

    def test_a_real_neighbourhood_is_left_alone(self):
        kreuzberg = (52.4823, 52.5170, 13.3823, 13.4657)
        assert pad_bbox(kreuzberg) == kreuzberg

    def test_padding_is_centred(self):
        south, north, west, east = pad_bbox(self.POINT)
        assert round((south + north) / 2, 6) == 41.3874
        assert round((west + east) / 2, 6) == 2.1900


class TestCollapsedPinsInsideABox:
    """The flag cannot carry this on its own — 34 of 35 venues predate it."""

    def test_a_pin_on_the_city_centre_is_not_an_address(self):
        cypher, params = build_bbox_query(
            Constraints(city="Malasaña"), (40.41, 40.43, -3.71, -3.69)
        )
        assert "point.distance(v.location, c.location) > $centroid_collapse_m" in cypher
        assert params["centroid_collapse_m"] == 100.0

    def test_a_pin_two_venues_share_is_not_an_address(self):
        """Eight Barcelona venues sat on one point 888 m from c.location.

        Far enough that the centre test missed it, so the second rule is
        geometric in a different way: two venues cannot share a doorway.
        """
        cypher, _ = build_bbox_query(
            Constraints(city="Gòtic"), (41.37, 41.39, 2.16, 2.19)
        )
        assert "NOT EXISTS { MATCH (other:Venue)-[:LOCATED_IN]->(c)" in cypher
        assert "other.location = v.location AND other.uid <> v.uid" in cypher


class TestGenreSpellings:
    """One genre, several spellings, and words that are not genres at all."""

    def test_a_query_reaches_the_spelling_already_in_the_graph(self):
        """'electronica' is on two artists; canonicalising writes cannot help them."""
        _, params = build_template_query(Constraints(genre="Electronic"))
        assert params["genres"] == ["edm", "electro", "electronic", "electronica"]

    def test_asking_by_the_variant_finds_the_canonical_too(self):
        _, params = build_template_query(Constraints(genre="electronica"))
        assert "electronic" in params["genres"]

    def test_a_format_asked_as_a_genre_filters_on_the_format(self):
        cypher, params = build_template_query(Constraints(genre="Tribute"))
        assert params["format"] == "tribute" and "$format" in cypher
        assert "$genres" not in cypher
        _, params = build_template_query(Constraints(genre="concert"))
        assert "format" not in params  # most concerts never say so

    def test_a_non_genre_filters_nothing(self):
        """'various' is a tag nobody can query for — it must not become one."""
        cypher, params = build_template_query(Constraints(genre="various"))
        # HAS_GENRE is still in the RETURN, which shows the card's genres.
        assert "$genres" not in cypher
        assert "genres" not in params


class TestGenresLeftOut:
    """ "But not rock" is a filter, and the reply says what it could not check."""

    def test_the_asked_genre_and_the_ones_left_out_keep_their_own_words(self):
        cypher, params = build_template_query(
            Constraints(genre="jazz", not_genres=["rock", "tribute"])
        )
        assert params["genres"] == ["jazz"]
        assert params["not0_genres"] == ["rock"] and params["not1_format"] == "tribute"
        assert cypher.count("NOT (") == 2
        # 708 upcoming events had no format on 2026-12-29: NOT NULL drops them.
        assert "coalesce(e.format, '') = $not1_format" in cypher

    def test_every_leg_applies_it(self):
        c = Constraints(free_text="something loud", not_genres=["rock"])
        for cypher, params in (
            build_nearby_query(c, 45.0, 9.0, 10.0),
            build_count_query(c),
            build_vector_query(c),
        ):
            assert "$not0_genres" in cypher and params["not0_genres"] == ["rock"]

    def test_a_format_that_is_also_a_genre_slug_goes_by_either(self):
        """Asked for or left out: 1,227 upcoming DJ sets, 15 of them by genre."""
        cypher, params = build_template_query(
            Constraints(genre="dj-set", not_genres=["jam-session"])
        )
        assert params["format"] == "dj-set" and params["genres"] == ["dj-set"]
        assert params["not0_format"] == "jam-session"
        assert params["not0_genres"] == ["jam-session"]
        assert "coalesce(e.format, '') = $format" in cypher
        assert cypher.count("NOT (") == 1
        _, params = build_template_query(Constraints(genre="tribute-band"))
        assert params["format"] == "tribute"

    def test_a_word_that_is_no_genre_leaves_nothing_out(self):
        cypher, _ = build_template_query(Constraints(not_genres=["live"]))
        assert "$not0_" not in cypher

    def run(self, rows, **fields):
        neo4j = Mock()
        neo4j.execute_read.return_value = rows
        plan = ExecutionPlan(PlanKind.TEMPLATE, Constraints(venue="Druso", **fields))
        return Executor(neo4j, Mock()).execute(plan)

    def test_the_reply_is_told_how_many_list_no_genre(self):
        rows = [{**FIVE_ROWS[0], "event_genres": ["jazz"]}, *FIVE_ROWS[1:]]
        note = self.run(rows, not_genres=["rock"]).note
        assert "events filed as rock were left out" in note
        assert "4 of these 5 list no genre" in note
        known = [{**row, "event_genres": ["jazz"]} for row in FIVE_ROWS]
        for quiet in (
            self.run(known, not_genres=["rock"]),
            self.run(rows, not_genres=["tribute"]),
        ):
            assert "were left out" in quiet.note and "no genre" not in quiet.note
        assert self.run(rows).note is None
        assert self.run(rows, not_genres=["live"]).note is None

    def test_a_thin_answer_counts_the_genre_back_in(self):
        neo4j = Mock()
        neo4j.execute_read.side_effect = [[{"n": 6}], [{"n": 2}]]
        profile = Profile(interests=["indie-rock", "jazz"])
        c = Constraints(venue="Druso", not_genres=["rock"])
        found = Executor(neo4j, Mock()).alternatives(
            c.model_copy(update={"venue": None}), PlanKind.TEMPLATE, None, profile
        )
        # A liked genre the user has just left out is no way out.
        assert found == ["6 with rock included", "2 jazz (a genre they like)"]
        assert "not0_genres" not in neo4j.execute_read.call_args_list[0][0][1]


class TestGenreBoundaries:
    """A genre matches whole parts of a slug, never a substring of a word."""

    def build(self, genre):
        cypher, params = build_template_query(Constraints(genre=genre))
        return cypher, params["genres"]

    def test_a_multi_part_variant_reaches_a_composite_slug(self):
        """'r-b' has to reach 'r-b-pop-new-wave', which split() never offers."""
        cypher, genres = self.build("R&B")
        assert "r-b" in genres
        assert "g.slug STARTS WITH asked + '-'" in cypher

    def test_the_boundaries_are_what_stop_a_substring_match(self):
        """ "rap" must not answer 'trap' — different genre, shared letters."""
        cypher, _ = self.build("rap")
        assert "g.slug ENDS WITH '-' + asked" in cypher
        assert "g.slug CONTAINS asked" not in cypher  # never the bare form


class TestGenresOnTheCard:
    def test_the_events_own_genres_win(self):
        row = {**STANDARD_ROW, "event_genres": ["jazz"], "artist_genres": ["rock"]}
        assert rows_to_cards([row])[0].genres == ["jazz"]

    def test_an_untagged_event_borrows_its_artists(self):
        row = {**STANDARD_ROW, "event_genres": [], "artist_genres": ["rock", "blues"]}
        assert rows_to_cards([row])[0].genres == ["blues", "rock"]

    def test_no_genre_anywhere_is_an_empty_list(self):
        assert rows_to_cards([STANDARD_ROW])[0].genres == []

    def test_every_search_path_returns_them(self):
        cypher = STANDARD_RETURN.format(extra_with="", extra_return="")
        assert "AS event_genres" in cypher and "AS artist_genres" in cypher


class TestStartTimeOnTheCard:
    def test_a_date_only_event_says_so(self):
        card = rows_to_cards([{**STANDARD_ROW, "start_time_known": False}])[0]
        assert card.start_time_known is False
        assert card.start_at == "2026-08-15T23:00:00+00:00"  # the value is unchanged

    def test_legacy_rows_keep_their_time(self):
        """No flag means the old behaviour, which was right for every seed row."""
        assert rows_to_cards([STANDARD_ROW])[0].start_time_known is None

    def test_the_flag_is_returned_by_every_template_path(self):
        for cypher, _ in (
            build_template_query(Constraints(city="Berlin")),
            build_nearby_query(Constraints(near_me=True), 52.5, 13.4, 5.0),
            build_vector_query(Constraints(free_text="loud")),
        ):
            assert "e.start_time_known AS start_time_known" in cypher


class TestUidLookupQuery:
    """Fetching a saved list is a lookup, and lookups do not filter."""

    def test_it_asks_only_for_the_uids(self):
        cypher, params = build_uid_query(["e1", "e2"])
        assert "e.uid IN $uids" in cypher
        assert params == {"uids": ["e1", "e2"]}
        # No LIMIT: the caller already bounded the set by naming it.
        assert "$limit" not in cypher

    def test_a_saved_event_that_has_passed_is_still_returned(self):
        """It is what somebody put aside. A card vanishing from the list with
        no explanation is worse than a card showing a past date."""
        cypher, _ = build_uid_query(["e1"])
        assert "e.status" not in cypher
        assert "datetime()" not in cypher
        assert "localdatetime()" not in cypher

    def test_the_rows_are_the_standard_shape(self):
        """So rows_to_cards builds these exactly as it builds a search's."""
        cypher, _ = build_uid_query(["e1"])
        assert "RETURN e.uid AS uid" in cypher
        assert "v.geocode_precision AS geocode_precision" in cypher
        assert "e.source_url AS source_url" in cypher


class TestAroundAPlace:
    """ "near Bergamo" and a thin "in Bergamo": widen around the place's point.

    The second scripted read is the City-centre lookup; an empty one sends the
    executor to the geocoder.
    """

    BERGAMO = GeocodeResult(
        lat=45.6983,
        lng=9.6773,
        country_code="IT",
        display_name="Bergamo, Lombardia, Italia",
        bbox=(45.6680, 45.7317, 9.6247, 9.7230),
    )

    def executor(self, rows, place=BERGAMO):
        neo4j = Mock()
        neo4j.execute_read.side_effect = [*rows, *[[]] * 10]
        geocoder = Mock()
        geocoder.geocode.return_value = place
        return Executor(neo4j, Mock(), geocoder=geocoder), neo4j

    def run(self, ex, **kwargs):
        return ex.execute(
            ExecutionPlan(PlanKind.TEMPLATE, Constraints(city="Bergamo", **kwargs))
        )

    def test_near_a_place_searches_the_circle_even_when_the_city_has_events(self):
        ex, neo4j = self.executor([FIVE_ROWS, [], FIVE_ROWS])
        outcome = self.run(ex, radius_km=30, genre="rock")
        cypher, params = neo4j.execute_read.call_args[0]
        assert params["radius_m"] == 30000 and params["lat"] == 45.6983
        assert params["genres"] == ["rock"]
        assert "city_norm" not in params  # the circle replaces the city
        assert "30 km of 'Bergamo'" in outcome.note

    @staticmethod
    def circle(*metres):
        return [
            {**STANDARD_ROW, "uid": f"e{i}", "distance_m": d}
            for i, d in enumerate(metres)
        ]

    def test_a_city_is_answered_with_the_towns_twenty_km_around(self):
        """Owner, 2026-11-12: "in Bergamo" takes Seriate and Osio Sopra too,
        even when the city has five nights of its own. One read out to the
        cap; the rings start at 20 km, nearest first."""
        circle = self.circle(800.0, 900.0, 1000.0, 4000.0, 9000.0, 18000.0, 30000.0)
        ex, neo4j = self.executor([FIVE_ROWS, [], circle])
        outcome = self.run(ex)
        assert len(outcome.cards) == 6 and outcome.within_km == 20.0
        assert neo4j.execute_read.call_args[0][1]["radius_m"] == 50000
        assert "within 20 km of 'Bergamo'" in outcome.note
        assert "look further" not in outcome.note

    def test_a_thin_city_ring_grows_past_twenty_km(self):
        circle = self.circle(800.0, 4000.0, 19000.0, 40000.0, 45000.0)
        ex, _ = self.executor([[STANDARD_ROW], [], circle])
        outcome = self.run(ex)
        assert len(outcome.cards) == 5 and outcome.within_km == 50.0

    def test_a_place_whose_own_nights_did_not_match_starts_close(self):
        """No row in the city itself: the rings start at 1 km as before, and
        a close ring offers the next. Reads: template, box, City, circle."""
        circle = self.circle(*[900.0] * 5)
        ex, _ = self.executor([[], [], [], circle])
        outcome = self.run(ex)
        assert outcome.within_km == 1.0
        assert "up to 2 km" in outcome.note

    def test_the_radius_is_capped_at_fifty_km(self):
        ex, neo4j = self.executor([[], [], FIVE_ROWS])
        self.run(ex, radius_km=200)
        assert neo4j.execute_read.call_args[0][1]["radius_m"] == 50000

    def test_widening_that_finds_no_more_keeps_the_city_answer(self):
        ex, _ = self.executor([[STANDARD_ROW]])
        outcome = self.run(ex)
        assert len(outcome.cards) == 1 and outcome.note is None

    def test_a_place_of_unknown_size_is_not_widened(self):
        ex, neo4j = self.executor([[]], place=GeocodeResult(1.0, 2.0, "IT", "x"))
        assert self.run(ex).cards == []
        assert neo4j.execute_read.call_count == 2  # template, City lookup

    def test_a_home_place_is_the_location_nobody_shared(self):
        """docs/plans/done/user-places.md: the graph's centre first, marked as home."""
        centre = [{"lat": 45.6983, "lng": 9.6773}]
        ex, _ = self.executor([centre], place=None)
        assert ex.home_location("Bergamo") == {
            "latitude": 45.6983,
            "longitude": 9.6773,
            "city": "Bergamo",
            "home": True,
        }
        ex, _ = self.executor([[]], place=None)  # nowhere the graph or Nominatim knows
        assert ex.home_location("Nowhere") is None
        neo4j = Mock()
        neo4j.execute_read.side_effect = Exception("down")
        assert Executor(neo4j, Mock()).home_location("Bergamo") is None

    def test_a_search_from_home_says_whose_place_it_is(self):
        ex, _ = self.executor([FIVE_ROWS])
        home = {"latitude": 45.69, "longitude": 9.67, "city": "Bergamo", "home": True}
        outcome = ex.execute(
            ExecutionPlan(PlanKind.NEARBY, Constraints(near_me=True)), home
        )
        assert outcome.note.startswith("searched around their home place 'Bergamo'")

    def test_a_city_in_the_graph_is_widened_from_its_own_centre(self):
        """Nominatim answers "Bergamo" with the province, centred off the city."""
        centre = [{"lat": 45.6983, "lng": 9.6773}]
        ex, neo4j = self.executor([[], centre, FIVE_ROWS], place=None)
        assert len(self.run(ex).cards) == 5
        params = neo4j.execute_read.call_args[0][1]
        assert (params["lat"], params["lng"]) == (45.6983, 9.6773)


class TestAlternatives:
    """A thin answer counts its ways out, one read per constraint dropped."""

    HERE = {"latitude": 45.07, "longitude": 7.69}

    def test_the_users_places_and_likes_are_counted_by_name(self):
        """docs/plans/done/user-places.md: "nothing in Bergamo; 4 in Torino, 2 in Girona"."""
        neo4j = Mock()
        neo4j.execute_read.side_effect = [
            [{"n": 1}],
            [{"n": 5}],
            [{"n": 4}],
            [{"n": 2}],
        ]
        ex = Executor(neo4j, Mock())
        profile = Profile(
            home_place="Bergamo",
            usual_places=["Torino", "Girona"],
            interests=["techno"],
        )
        c = Constraints(city="Bergamo", venue="Druso")
        assert ex.alternatives(c, PlanKind.TEMPLATE, None, profile) == [
            "1 any venue",
            "5 techno (a genre they like)",
            "4 in Torino (a usual place)",
            "2 in Girona (a usual place)",
        ]
        calls = [call[0] for call in neo4j.execute_read.call_args_list]
        # Bergamo was the asked city, so it is not counted again; a town is a
        # whole town, the venue dropped.
        torino = calls[2][1]
        assert torino["city_norm"] == "torino" and "venue_norm" not in torino

    def test_a_liked_genre_is_counted_and_a_home_search_is_not_repeated(self):
        neo4j = Mock()
        neo4j.execute_read.side_effect = [[{"n": 0}], [{"n": 3}], [{"n": 6}]]
        ex = Executor(neo4j, Mock())
        profile = Profile(
            home_place="Bergamo", usual_places=["Torino"], interests=["techno", "jazz"]
        )
        home = {**self.HERE, "city": "Bergamo", "home": True}
        c = Constraints(near_me=True, genre="rock")
        assert ex.alternatives(c, PlanKind.NEARBY, home, profile) == [
            "0 any genre",
            "3 techno or jazz (genres they like)",
            "6 in Torino (a usual place)",
        ]
        calls = [call[0] for call in neo4j.execute_read.call_args_list]
        liked = calls[1][1]
        assert set(liked["genres"]) >= {"techno", "jazz"} and "radius_m" in liked
        torino = calls[2][1]
        assert torino["city_norm"] == "torino" and "radius_m" not in torino

    def test_a_liked_genre_asked_for_counts_the_other_liked_ones(self):
        """Replay, 2026-10-20: a thin techno answer had only "8 any genre" and
        the reply called them jazz; jazz is now counted by name."""
        neo4j = Mock()
        neo4j.execute_read.side_effect = [[{"n": 8}], [{"n": 3}]]
        ex = Executor(neo4j, Mock())
        profile = Profile(interests=["techno", "jazz"])
        c = Constraints(city="Bergamo", genre="techno")
        assert ex.alternatives(c, PlanKind.TEMPLATE, None, profile) == [
            "8 any genre",
            "3 jazz (a genre they like)",
        ]
        assert neo4j.execute_read.call_args_list[1][0][1]["genres"] == ["jazz"]

    def test_without_a_profile_nothing_changes(self):
        neo4j = Mock()
        neo4j.execute_read.side_effect = [[{"n": 4}]]
        ex = Executor(neo4j, Mock())
        assert ex.alternatives(
            Constraints(city="Torino", genre="rock"), PlanKind.TEMPLATE, None
        ) == ["4 any genre"]

    def test_each_constraint_is_dropped_in_turn_and_counted(self):
        neo4j = Mock()
        neo4j.execute_read.side_effect = [[{"n": 0}], [{"n": 4}], [{"n": 7}]]
        ex = Executor(neo4j, Mock())
        c = Constraints(
            city="Torino",
            genre="rock",
            date_from="2026-10-14T00:00:00",
            date_to="2026-10-19T06:00:00",
            start_after="22:00",
        )
        assert ex.alternatives(c, PlanKind.TEMPLATE, None) == [
            "0 after 2026-10-19",
            "4 any genre",
            "7 any start time",
        ]
        later_cypher, later = neo4j.execute_read.call_args_list[0][0]
        assert "count(DISTINCT e)" in later_cypher and "LIMIT" not in later_cypher
        assert later["date_from"] == "2026-10-19T06:00:00" and "date_to" not in later
        any_genre = neo4j.execute_read.call_args_list[1][0][1]
        assert (
            "genres" not in any_genre and any_genre["date_to"] == "2026-10-19T06:00:00"
        )

    def test_a_thin_day_is_counted_over_its_weekend_and_its_week(self):
        """Owner, 2026-10-18: Saturday is Saturday; when it is thin the reply
        suggests the weekend or further, from a count."""
        neo4j = Mock()
        neo4j.execute_read.side_effect = [[{"n": 3}], [{"n": 5}], [{"n": 9}]]
        ex = Executor(neo4j, Mock())
        saturday = Constraints(
            venue="Druso",
            date_from="2026-11-07T00:00:00",
            date_to="2026-11-08T06:00:00",
        )
        assert ex.alternatives(saturday, PlanKind.TEMPLATE, None) == [
            "3 over the weekend (2026-11-06 to 2026-11-08)",
            "5 over the week (2026-11-02 to 2026-11-08)",
            "9 after 2026-11-08",
        ]
        weekend = neo4j.execute_read.call_args_list[0][0][1]
        assert (weekend["date_from"], weekend["date_to"]) == (
            "2026-11-06T00:00:00",
            "2026-11-09T06:00:00",
        )
        assert weekend["venue_norm"] == "druso"
        neo4j.execute_read.side_effect = [[{"n": 2}], [{"n": 4}]]
        wednesday = saturday.model_copy(
            update={
                "date_from": "2026-11-04T00:00:00",
                "date_to": "2026-11-05T06:00:00",
            }
        )
        assert ex.alternatives(wednesday, PlanKind.TEMPLATE, None) == [
            "2 over the week (2026-11-02 to 2026-11-08)",
            "4 after 2026-11-05",
        ]

    def test_a_pinned_ring_is_widened_to_the_cap_only_near_me(self):
        neo4j = Mock()
        neo4j.execute_read.return_value = [{"n": 9}]
        ex = Executor(neo4j, Mock())
        pinned = Constraints(near_me=True, radius_km=3.0)
        assert ex.alternatives(pinned, PlanKind.NEARBY, self.HERE) == ["9 within 50 km"]
        assert neo4j.execute_read.call_args[0][1]["radius_m"] == 50000
        # Left alone, the rings reached the cap before the answer came back thin.
        assert (
            ex.alternatives(Constraints(near_me=True), PlanKind.NEARBY, self.HERE) == []
        )
        assert ex.alternatives(pinned, PlanKind.NEARBY, None) == []

    def test_an_unknown_venue_or_artist_counts_the_place_without_it(self):
        neo4j = Mock()
        neo4j.execute_read.return_value = [{"n": 12}]
        ex = Executor(neo4j, Mock())
        c = Constraints(city="Bergamo", venue="The Cavern", artist="Nobody")
        assert ex.alternatives(c, PlanKind.TEMPLATE, None) == [
            "12 any venue",
            "12 any artist",
        ]
        without_venue = neo4j.execute_read.call_args_list[0][0][1]
        assert (
            "venue_norm" not in without_venue
            and without_venue["artist_norm"] == "nobody"
        )

    def test_an_end_hour_is_dropped_together_with_the_start_hour(self):
        neo4j = Mock()
        neo4j.execute_read.return_value = [{"n": 6}]
        ex = Executor(neo4j, Mock())
        c = Constraints(city="Torino", start_after="20:00", start_before="23:00")
        assert ex.alternatives(c, PlanKind.TEMPLATE, None) == ["6 any start time"]
        params = neo4j.execute_read.call_args[0][1]
        assert "start_before" not in params and "start_after" not in params

    def test_a_failed_count_is_skipped_not_fatal(self):
        neo4j = Mock()
        neo4j.execute_read.side_effect = Exception("boom")
        ex = Executor(neo4j, Mock())
        assert ex.alternatives(Constraints(genre="rock"), PlanKind.TEMPLATE, None) == []

    def test_the_count_query_shares_the_circle_predicates(self):
        cypher, params = build_count_query(
            Constraints(genre="rock"), (45.07, 7.69, 5.0)
        )
        assert "point.distance" in cypher and "<> 'suspect'" in cypher
        assert params["radius_m"] == 5000 and "limit" not in params
        assert cypher.strip().endswith("RETURN count(DISTINCT e) AS n")

    def test_shown_uids_are_left_out_of_every_leg(self):
        for cypher, params in (
            build_template_query(Constraints(city="X", exclude_uids=["e1"])),
            build_nearby_query(Constraints(exclude_uids=["e1"]), 1.0, 2.0, 5.0),
            build_vector_query(Constraints(exclude_uids=["e1"])),
        ):
            assert "NOT e.uid IN $exclude_uids" in cypher
            assert params["exclude_uids"] == ["e1"]


class TestCloseGenres:
    """A thin genre answer also takes the genres the graph scores close."""

    HERE = {"latitude": 45.07, "longitude": 7.69}

    def run(self, reads, **kwargs):
        neo4j = Mock()
        neo4j.execute_read.side_effect = reads
        plan = ExecutionPlan(
            PlanKind.NEARBY, Constraints(near_me=True, radius_km=10, **kwargs)
        )
        return Executor(neo4j, Mock()).execute(plan, self.HERE), neo4j

    def test_a_thin_genre_adds_its_close_genres_and_says_so(self):
        near = [{"slug": "punk-rock", "score": 0.67}]
        outcome, neo4j = self.run([[STANDARD_ROW], near, FIVE_ROWS], genre="rock")
        assert len(outcome.cards) == 5
        assert neo4j.execute_read.call_args[0][1]["genres"] == ["rock", "punk-rock"]
        assert "close genres were added (punk rock)" in outcome.note

    def test_widening_that_adds_nothing_keeps_the_narrow_answer(self):
        near = [{"slug": "punk-rock", "score": 0.67}]
        outcome, _ = self.run([[STANDARD_ROW], near, [STANDARD_ROW]], genre="rock")
        assert len(outcome.cards) == 1
        # The nearby note still names the ring; no genre was added to it.
        assert "close genres" not in outcome.note

    def test_enough_events_or_no_genre_never_looks_for_close_genres(self):
        _, neo4j = self.run([FIVE_ROWS], genre="rock")
        assert neo4j.execute_read.call_count == 1
        _, neo4j = self.run([[STANDARD_ROW]])
        assert neo4j.execute_read.call_count == 1


class TestTheNightsOwnName:
    """Weak spots of docs/plans/done/retrieval-accuracy.md, 2026-12-29."""

    @staticmethod
    def _card(name, artists=()):
        return EventCard(uid=name, name=name, artists=list(artists), source="x")

    def test_a_night_called_what_was_asked_is_no_tribute(self):
        own = self._card("SWING MY FRIEND!")
        assert title_note("swing my friend", [own]) is None
        note = title_note("Coldplay", [self._card("Candlelight: Coldplay"), own])
        assert note.startswith("2 of these 2")


class TestVibeWords:
    LINE = "Soft acoustic guitar in a small room."

    def test_one_word_is_embedded_as_its_line(self):
        for text in ("chill", "something loud", "qualcosa di intimo"):
            c = Constraints(free_text=text, vibe_line=self.LINE)
            assert _vibe_words(c) == self.LINE

    def test_more_words_and_a_missing_line_stay_as_typed(self):
        for text, line in (("small loud room", self.LINE), ("chill", None)):
            assert _vibe_words(Constraints(free_text=text, vibe_line=line)) == text
        assert _vibe_words(Constraints(vibe_line=self.LINE)) is None


class TestDanceNights:
    def test_a_dj_night_is_its_format_or_its_music(self):
        where, params = _constraint_clauses(Constraints(genre="dj-set"))
        assert params["dance_formats"] == ["dj-set"]
        assert "techno" in params["dance_genres"]
        _, params = _constraint_clauses(Constraints(genre="club-night"))
        assert params["dance_formats"] == ["dj-set", "party"]

    def test_leaving_dj_sets_out_leaves_techno_in(self):
        _, params = _constraint_clauses(Constraints(not_genres=["dj-set"]))
        assert "dance_genres" not in params

    def test_a_town_is_left_out(self):
        where, params = _constraint_clauses(Constraints(not_cities=["Forlì"]))
        assert "NOT c.name_norm IN $not_cities" in where
        assert params["not_cities"] == ["forli"]
