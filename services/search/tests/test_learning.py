"""The source and query ranking: decay, promotion, and how it steers a sweep."""

import json
from datetime import date, datetime
from unittest.mock import MagicMock

import conftest
import pytest
from agent import learning, page_reader, sweep
from conftest import http_response


def store(mock_http, *, sources=None, queries=None):
    """Answer GETs by table, because one sweep reads both in an order the
    tests should not have to know."""

    def get(url, *args, **kwargs):
        if "search_sources" in url:
            return http_response(200, sources or [])
        if "search_queries" in url:
            return http_response(200, queries or [])
        return http_response(200, [])

    mock_http.get.side_effect = get


def posted(mock_http, table):
    """The rows upserted to one table across the whole call."""
    out = []
    for call in mock_http.post.call_args_list:
        if call.args and table in call.args[0]:
            out.extend(call.kwargs["json"])
    return out


class TestDecay:
    def test_a_burst_fades_instead_of_ranking_forever(self):
        """A three-week festival is real while it runs and misleading after.
        Straight accumulation would leave it top of the ranking in December."""
        row = {"pages": 100.0}
        for _ in range(14):
            row = learning._merged(row, {}, ("pages",))
        assert row["pages"] < 100 * 0.15

    def test_a_site_that_keeps_listing_holds_its_place(self):
        row = {"pages": 0.0}
        for _ in range(14):
            row = learning._merged(row, {"pages": 5}, ("pages",))
        # Converges to observed / (1 - DECAY) rather than growing without bound.
        assert 28 < row["pages"] < 34


class TestSourceStatus:
    def test_one_lucky_page_is_not_evidence(self):
        assert (
            learning._source_status({"pages": 1, "pages_with_events": 1}) == "candidate"
        )

    def test_a_site_that_keeps_yielding_is_trusted(self):
        assert (
            learning._source_status({"pages": 10, "pages_with_events": 6}) == "trusted"
        )

    def test_a_site_that_never_yields_is_blocked(self):
        assert (
            learning._source_status({"pages": 10, "pages_with_events": 0}) == "blocked"
        )

    def test_a_quiet_but_untested_site_is_left_alone(self):
        """Below the block threshold it stays a candidate: the sweep has not
        looked at it enough to say it is empty."""
        assert (
            learning._source_status({"pages": 3, "pages_with_events": 0}) == "candidate"
        )


class TestRecordSources:
    def test_an_owner_block_survives_a_good_week(self, mock_learning_http):
        """Blocked is the one verdict a human sets by hand, so yield must not
        quietly undo it."""
        store(
            mock_learning_http,
            sources=[{"domain": "junk.example", "status": "blocked", "pages": 0}],
        )
        learning.record_sources(
            {"junk.example": {"pages": 10, "pages_with_events": 9, "candidates_new": 9}}
        )
        (row,) = posted(mock_learning_http, "search_sources")
        assert row["status"] == "blocked"

    def test_the_timestamps_are_timestamps(self, mock_learning_http):
        """Both tables shipped `"now()"` as a literal string. PostgREST sends
        the value as JSON, so Postgres received the six characters and refused
        to cast them — and _upsert raises, which the sweep catches and logs as
        a warning, so the whole learning loop was dead behind one line."""
        store(mock_learning_http)
        learning.record_sources({"venue.example": {"pages": 1}})
        learning.record_queries({"conciertos madrid": {"candidates_new": 1}})
        (source,) = posted(mock_learning_http, "search_sources")
        (query,) = posted(mock_learning_http, "search_queries")
        for value in (source["last_seen_at"], query["last_used_at"]):
            datetime.fromisoformat(value)


class TestQueryPromotion:
    def test_a_trial_that_beats_the_standing_median_is_promoted(
        self, mock_learning_http
    ):
        store(
            mock_learning_http,
            queries=[
                {
                    "template": "a",
                    "status": "standing",
                    "runs": 5,
                    "candidates_new": 10,
                },
                {"template": "b", "status": "trial", "runs": 5, "candidates_new": 20},
            ],
        )
        learning.promote_queries()
        changed = {
            r["template"]: r["status"]
            for r in posted(mock_learning_http, "search_queries")
        }
        assert changed == {"b": "standing"}

    def test_a_phrasing_is_not_judged_before_it_has_run(self, mock_learning_http):
        """One quiet week in one town must not retire a good phrasing."""
        store(
            mock_learning_http,
            queries=[
                {
                    "template": "a",
                    "status": "standing",
                    "runs": 9,
                    "candidates_new": 90,
                },
                {"template": "b", "status": "trial", "runs": 1, "candidates_new": 0},
            ],
        )
        learning.promote_queries()
        assert posted(mock_learning_http, "search_queries") == []

    def test_a_standing_phrasing_that_stops_earning_retires(self, mock_learning_http):
        store(
            mock_learning_http,
            queries=[
                {
                    "template": "a",
                    "status": "standing",
                    "runs": 5,
                    "candidates_new": 50,
                },
                {"template": "b", "status": "standing", "runs": 5, "candidates_new": 0},
            ],
        )
        learning.promote_queries()
        changed = {
            r["template"]: r["status"]
            for r in posted(mock_learning_http, "search_queries")
        }
        assert changed["b"] == "retired"


class TestTrialSelection:
    def test_the_least_tested_phrasing_gets_the_slot(self, mock_learning_http):
        store(
            mock_learning_http,
            queries=[
                {"template": "a", "status": "trial", "runs": 4},
                {"template": "b", "status": "trial", "runs": 1},
            ],
        )
        assert learning.select_trial(["a", "b", "c"]) == "c"  # c has never run

    def test_a_retired_phrasing_never_comes_back(self, mock_learning_http):
        store(
            mock_learning_http,
            queries=[{"template": "a", "status": "retired", "runs": 0}],
        )
        assert learning.select_trial(["a"]) is None


class TestSteeringTheSweep:
    def test_a_fresh_database_sweeps_exactly_as_before(self, mock_learning_http):
        """Nothing learned yet is the normal first-run state, and it must not
        change what the sweep does."""
        templates = sweep.plan_queries()
        assert templates[:-1] == sweep.QUERY_TEMPLATES
        # Nothing has run yet, so the trial slot takes the first in line.
        assert templates[-1] == sweep.TRIAL_TEMPLATES[0]

    def test_one_slot_is_always_a_trial(self, mock_learning_http):
        planned = sweep.plan_queries()
        assert len(planned) == 5
        assert planned[-1] in sweep.TRIAL_TEMPLATES

    def test_known_empty_domains_are_excluded_from_every_query(
        self, mock_learning_http, mock_tavily
    ):
        store(
            mock_learning_http,
            sources=[{"domain": "junk.example", "status": "blocked"}],
        )
        sweep.sweep_city("Ivrea")
        for call in mock_tavily.post.call_args_list:
            assert call.kwargs["json"]["exclude_domains"] == ["junk.example"]

    def test_trusted_domains_narrow_one_slot_and_only_one(
        self, mock_learning_http, mock_tavily
    ):
        """A search restricted to the sites it already knows can only confirm
        them, so the other slots stay open or the list closes on itself."""
        store(
            mock_learning_http,
            sources=[
                {"domain": f"good{i}.example", "status": "trusted"} for i in range(3)
            ],
        )
        sweep.sweep_city("Ivrea")
        narrowed = [
            call
            for call in mock_tavily.post.call_args_list
            if "include_domains" in call.kwargs["json"]
        ]
        assert len(narrowed) == 1

    def test_thin_evidence_does_not_narrow_anything(
        self, mock_learning_http, mock_tavily, monkeypatch
    ):
        """The focused slot needs three trusted domains. The vouched seeds meet
        that on their own, so this checks the guard itself with none of them --
        one lucky domain must not be allowed to become the whole search."""
        monkeypatch.setattr(learning, "SEED_SOURCES", {})
        store(
            mock_learning_http,
            sources=[{"domain": "good.example", "status": "trusted"}],
        )
        sweep.sweep_city("Ivrea")
        assert not any(
            "include_domains" in call.kwargs["json"]
            for call in mock_tavily.post.call_args_list
        )

    def test_a_store_outage_does_not_lose_the_sweep(
        self, mock_learning_http, mock_tavily
    ):
        """The ranking is an optimisation for next time, never a dependency."""
        mock_learning_http.get.side_effect = RuntimeError("supabase down")
        mock_learning_http.post.side_effect = RuntimeError("supabase down")
        result = sweep.sweep_city("Ivrea")
        assert result.candidates


class TestWriteBack:
    def test_an_approved_event_counts_for_its_source(self, mock_learning_http):
        store(
            mock_learning_http,
            sources=[
                {"domain": "venue.example", "status": "candidate", "events_written": 2}
            ],
        )
        learning.record_writes(["venue.example", "venue.example"])
        (row,) = posted(mock_learning_http, "search_sources")
        assert row["events_written"] == 4

    def test_a_domain_the_sweep_never_saw_is_not_invented(self, mock_learning_http):
        """A row with a write and no pages behind it would rank on nothing."""
        learning.record_writes(["stranger.example"])
        assert posted(mock_learning_http, "search_sources") == []

    def test_a_store_outage_does_not_fail_the_approve(self, mock_learning_http):
        mock_learning_http.get.side_effect = RuntimeError("supabase down")
        learning.record_writes(["venue.example"])  # must not raise


class TestSeedSources:
    def test_a_vouched_source_is_included_before_anything_is_learned(
        self, mock_learning_http
    ):
        """The point of vouching: the ranking otherwise has to find a good site
        by accident before it can prefer it."""
        include, _ = learning.domain_filters("Bergamo")
        assert "drusobg.com" in include
        assert "dastebergamo.com" in include
        assert "ecodibergamo.it" in include

    def test_they_are_enough_to_open_the_focused_slot(
        self, mock_learning_http, mock_tavily
    ):
        """Three trusted domains is the threshold, and the seeds meet it on the
        first sweep of a fresh database."""
        sweep.sweep_city("Bergamo")
        narrowed = [
            call.kwargs["json"]
            for call in mock_tavily.post.call_args_list
            if "include_domains" in call.kwargs["json"]
        ]
        assert len(narrowed) == 1
        assert "drusobg.com" in narrowed[0]["include_domains"]

    def test_a_vouched_source_is_never_auto_blocked(self, mock_learning_http):
        """A quiet fortnight at Druso is an extraction problem to look at, not
        a verdict on the club."""
        store(
            mock_learning_http,
            sources=[{"domain": "drusobg.com", "status": "trusted", "pages": 20}],
        )
        learning.record_sources({"drusobg.com": {"pages": 20, "pages_with_events": 0}})
        (row,) = posted(mock_learning_http, "search_sources")
        assert row["status"] == "trusted"

    def test_the_arithmetic_still_blocks_everyone_else(self, mock_learning_http):
        learning.record_sources({"junk.example": {"pages": 20, "pages_with_events": 0}})
        (row,) = posted(mock_learning_http, "search_sources")
        assert row["status"] == "blocked"

    def test_a_subdomain_of_a_vouched_source_counts_too(self):
        assert learning._seeded("eventi.ecodibergamo.it")
        assert not learning._seeded("notecodibergamo.it")


class TestVouchedAgendas:
    def test_a_vouched_agenda_is_fetched_not_searched_for(
        self, mock_learning_http, mock_tavily
    ):
        """Search cannot read these pages -- restricted to the three domains it
        answered with 106-156 characters each. Extract returns the agenda."""
        sweep.sweep_city("Bergamo")
        extracts = [
            call.kwargs["json"]
            for call in mock_tavily.post.call_args_list
            if "extract" in call.args[0]
        ]
        # One call per depth in use, never one per page.
        assert len(extracts) == 2
        daste = next(
            e for e in extracts if "https://www.dastebergamo.com/eventi/" in e["urls"]
        )
        # Basic, not advanced: half the price, and advanced failed outright on
        # drusobg.it/eventi/ where basic succeeded.
        assert daste["extract_depth"] == "basic"

    def test_a_city_with_no_vouched_source_does_not_extract(
        self, mock_learning_http, mock_tavily
    ):
        """Ivrea has no seeds, and the credit must not be spent on nothing."""
        sweep.sweep_city("Ivrea")
        assert not any(
            "extract" in call.args[0] for call in mock_tavily.post.call_args_list
        )

    def test_the_agenda_survives_the_page_budget(self, mock_learning_http, mock_openai):
        """max_pages truncates, and a page someone vouched for is the last one
        that should fall off the end. Nor does it use the budget up: Marseille's
        twenty-two vouched pages once left three searched pages read of eighty
        found, with the eight search credits already spent."""
        sweep.sweep_city("Bergamo", max_pages=1)
        read = "".join(
            call.kwargs["messages"][0]["content"]
            for call in mock_openai.chat.completions.create.call_args_list
        )
        assert "dastebergamo.com" in read
        assert "https://example.com/agenda" in read

    def test_the_extract_is_billed_in_the_report(self, mock_learning_http):
        """One credit per five successful extractions, on top of the five
        search slots -- and only for the cities that have a vouched agenda."""
        bergamo = sweep.sweep_city("Bergamo")
        ivrea = sweep.sweep_city("Ivrea")
        assert bergamo.stats["tavily_credits"] == 6
        assert ivrea.stats["tavily_credits"] == 5

    def test_a_page_that_cannot_be_fetched_is_not_billed(self, mock_tavily):
        """Tavily bills successful extractions only."""
        from agent import tavily

        mock_tavily.post.side_effect = None
        mock_tavily.post.return_value = http_response(
            payload={
                "results": [],
                "failed_results": [
                    {"url": "https://www.drusobg.com/event-list", "error": "boom"}
                ],
            }
        )
        assert tavily.extract(["https://www.drusobg.com/event-list"]) == []
        assert tavily.extract_credits(0) == 0

    def test_extract_credit_arithmetic(self):
        from agent import tavily

        assert tavily.extract_credits(1) == 1
        assert tavily.extract_credits(5) == 1
        assert tavily.extract_credits(6) == 2
        assert tavily.extract_credits(6, "advanced") == 4


def _prompts(mock_openai) -> list[str]:
    """The extraction calls: the format and group calls per page label, never read."""
    return [
        content
        for call in mock_openai.chat.completions.create.call_args_list
        if not (content := call.kwargs["messages"][0]["content"]).startswith(
            ("For each live music event below", "These live music events were read")
        )
    ]


def _reply(*events: dict) -> MagicMock:
    """One extraction call's answer."""
    reply = MagicMock()
    reply.choices = [MagicMock()]
    reply.choices[0].message.content = json.dumps({"events": list(events)})
    return reply


def _night(name: str, **fields) -> dict:
    return {
        "name": name,
        "venue": "Daste",
        "city": "Bergamo",
        "start_at": "2027-04-01T21:00:00",
        **fields,
    }


class TestVouchedPagesAreReadInWholeEntries:
    """The model skims a long list, so a long listing is shown a little at a
    time — and everything turns on where the text is cut. Overlapping character
    windows mis-dated the entries at their edges, and asking for a page's events
    a batch at a time made the model invent nights once the page ran out. So
    the text is cut only where a line opens with a date."""

    # Eppen's shape: a preamble, then entries that each open with their date.
    LISTING = "Menu / Cerca eventi\n" + "".join(
        f"{day} Sab Settembre h.21:00 / 23:00\nSala {day} Bergamo\n\nSerata numero {day}\n"
        + "Una serata di musica dal vivo. " * 12
        + "\nMusica\n"
        for day in range(1, 13)
    )
    # Daste's shape: a dated archive first, well past any cap, and the one
    # thing worth reading at the very end.
    ARCHIVE = (
        "Il 16 novembre A SHOT IN THE DARK "
        + "archivio 12.03.2021 " * 2000
        + "IN-PROGRAMMA 19.09 | The Jazz Room"
    )
    DASTE = {"url": "https://www.dastebergamo.com/eventi/", "raw_content": ARCHIVE}

    def test_the_text_is_cut_only_where_a_line_opens_with_a_date(self):
        chunks = page_reader._entry_chunks(self.LISTING)
        assert len(chunks) > 2
        # Nothing lost, nothing repeated: no overlap, so no entry is seen twice.
        assert "".join(chunks) == self.LISTING
        for chunk in chunks[1:]:
            assert chunk.split(" ")[1] == "Sab", chunk[:40]
        # Every entry is whole in its chunk: its date line and its title together.
        for day in range(1, 13):
            home = [c for c in chunks if f"Serata numero {day}\n" in c]
            assert len(home) == 1
            assert f"{day} Sab Settembre" in home[0]

    def test_an_english_weekday_line_opens_an_entry(self):
        """19hz.info's rows open "Thu: Nov 5"; uncut, its 78,000 characters
        went to the model as one block."""
        rows = "".join(
            f"Thu: Nov {day}\n(9pm-2am)\tNight {day} @ Audio (San Francisco)\t"
            + "house " * 30
            + "\n"
            for day in range(1, 29)
        )
        chunks = page_reader._entry_chunks(rows)
        assert len(chunks) > 2
        assert all(chunk.startswith("Thu: Nov ") for chunk in chunks)

    def test_a_date_first_page_is_read_a_chunk_at_a_time(self, mock_openai):
        chunks = page_reader._entry_chunks(self.LISTING)
        mock_openai.chat.completions.create.side_effect = [
            _reply(_night(f"Night {i}")) for i in range(len(chunks))
        ]
        drafts = page_reader.extract_events_from_page(
            self.LISTING,
            url="https://x.com",
            city="Bergamo",
            vouched=True,
            date_first=True,
        )
        # Every chunk's nights add up, and each call saw its own chunk only.
        assert [draft.name for draft in drafts] == [
            f"Night {i}" for i in range(len(chunks))
        ]
        prompts = _prompts(mock_openai)
        assert len(prompts) == len(chunks)
        assert (
            "Serata numero 1\n" in prompts[0] and "Serata numero 12\n" not in prompts[0]
        )
        assert "Serata numero 12\n" in prompts[-1]

    def test_a_page_that_does_not_say_date_first_is_one_call(self, mock_openai):
        """It is the source's to say, never guessed: on a page that puts the
        title first, a cut at a date line parts every title from its date."""

        text = self.LISTING * 4
        assert len(text) > page_reader.PAGE_MAX_CHARS
        page_reader.extract_events_from_page(
            text, url="https://x.com", city="Bergamo", vouched=True
        )
        prompts = _prompts(mock_openai)
        assert len(prompts) == 1
        assert len(prompts[0]) < page_reader.PAGE_MAX_CHARS + 4000

    def test_a_page_costs_a_bounded_number_of_calls(self, mock_openai):
        page_reader.extract_events_from_page(
            self.LISTING * 40,
            url="https://x.com",
            city="Bergamo",
            vouched=True,
            date_first=True,
        )
        assert len(_prompts(mock_openai)) == page_reader.AGENDA_MAX_CHUNKS

    def test_a_page_with_its_programme_at_the_end_is_read_from_the_end(
        self, mock_learning_http, mock_tavily, mock_openai, monkeypatch
    ):
        """Not the head, which found nothing every sweep — and not the whole
        page either: the 2021 entries give a day and no year, and the model
        dated "Il 16 novembre" as next November's gig."""
        monkeypatch.setitem(conftest.TAVILY_EXTRACT_PAYLOAD, "results", [self.DASTE])
        mock_tavily.post.return_value = http_response(payload={"results": []})

        sweep.sweep_city("Bergamo")
        daste = [p for p in _prompts(mock_openai) if "dastebergamo.com" in p]
        assert len(daste) == 1
        assert "IN-PROGRAMMA 19.09 | The Jazz Room" in daste[0]
        assert "A SHOT IN THE DARK" not in daste[0]

    def test_a_source_that_does_not_say_so_is_read_from_its_start(self):
        text = "x" * 50000
        assert learning.programme_of("livemusicdieci10.it", text) == text
        assert learning.programme_of("example.com", text) == text
        assert len(learning.programme_of("dastebergamo.com", text)) == 4000

    def test_a_vouched_page_that_lost_its_dates_is_not_read(self, mock_openai):
        """Tavily's advanced extract sometimes answers with its basic text, and
        Eppen's then has titles and blurbs and no dates. Read anyway, the model
        dated the titles Oct 1, Oct 2, Oct 3 down the list."""

        text = "Papa Roach – Rise Of The Roach / Fiorella Mannoia in concerto / " * 120
        drafts = page_reader.extract_events_from_page(
            text, url="https://x.com", city="Bergamo", vouched=True, date_first=True
        )
        assert drafts == []
        assert mock_openai.chat.completions.create.call_count == 0

    def test_what_counts_as_a_date(self):
        for dated in (
            "GIO 2club",  # Ink Club: the tag is glued to the day
            "19 Sab Settembre h.11:00",  # Eppen
            "sab 19 set",  # Druso
            "18.09.26 ROCK NIGHT",  # Dieci10
            "Venerdì 18.09.2026 | h 21.30",  # Daste
            "2026-07-02 (giovedì 2 luglio 2026) club",  # the pre-parsed calendar
            "Sept 19 at the arena",
            # French, for the Marseille schedule: the forms the Italian and
            # English prefixes miss (marseille-sweep.md knew them).
            "Jeudi 22 octobre 2026 à 20h30",  # infoconcert
            "sam. 15 mai",
            "dim 7 juin",
            "Vendredi 3 juillet",
            "14 août 2026",
            "mer 2 déc",
            "jeu 5 févr.",
            "ven 24 avril",
            # Spanish and Catalan, since every page is gated (2026-10-20).
            "viernes 24 de octubre",
            "dissabte 24 d'octubre",
            "12 d’abril",
            "3 de enero de 2027",
            "20 desembre",
            # Portuguese (Lisboa and Porto, 2026-12-24).
            "sábado 6 de fevereiro",
            "12 de outubro",
            "12 out",
            "31 dez 2026",
        ):
            assert page_reader._dated(dated), dated
        # An hour is not a date, and nor is a year on its own.
        for undated in (
            "dalle 21.30",
            "h 22:00",
            "Sonus Loci 2026",
            "ingresso 10 euro",
            "à 20h30",
            "entrée 10 euros",
            "5 outdoor stages",
        ):
            assert not page_reader._dated(undated), undated
        # An inline image is length, not words: it must not dilute the dates.
        blob = "data:image/gif;base64," + "R0lGOD" * 2000
        assert page_reader._dated(f"![]({blob}) 15 Ott 2026 Jazz night")

    def test_a_searched_page_is_still_one_call_cut_at_the_cap(
        self, mock_learning_http, mock_tavily, mock_openai
    ):
        """Nobody vouched for it, and it is one of twenty-five."""
        mock_tavily.post.return_value = http_response(
            payload={
                "results": [
                    {
                        "url": "https://example.com/agenda",
                        "content": "snippet",
                        "raw_content": self.ARCHIVE,
                        "score": 0.9,
                    }
                ]
            }
        )
        sweep.sweep_city("Ivrea")
        prompts = _prompts(mock_openai)
        assert len(prompts) == 1
        assert "IN-PROGRAMMA" not in prompts[0]

    def test_a_search_hit_does_not_displace_the_vouched_copy(
        self, mock_learning_http, mock_tavily, mock_openai
    ):
        """Search surfaces these sites and cannot read them. When it returned a
        vouched URL first, its snippet was kept and the fetched page dropped as
        already seen."""
        mock_tavily.post.return_value = http_response(
            payload={
                "results": [
                    {
                        "url": "https://www.dastebergamo.com/eventi/",
                        "content": "snippet",
                        "raw_content": "SEARCH-SNIPPET",
                        "score": 0.9,
                    }
                ]
            }
        )
        sweep.sweep_city("Bergamo")
        daste = [p for p in _prompts(mock_openai) if "dastebergamo.com" in p]
        assert len(daste) == 1
        # What the /extract fake answers with for this URL, and only that.
        assert "DASTE eventi" in daste[0]
        assert "SEARCH-SNIPPET" not in daste[0]

    def test_each_source_is_fetched_at_its_own_depth(
        self, mock_learning_http, mock_tavily
    ):
        """Basic strips Eppen's listing to titles — no date, hour, venue or
        town — and the model then dated every event "tomorrow". Advanced keeps
        them, at twice the price, so it is per source and not for everyone:
        it failed outright on Druso's old site, where basic worked."""
        sweep.sweep_city("Bergamo")
        asked = {
            call.kwargs["json"]["extract_depth"]: call.kwargs["json"]["urls"]
            for call in mock_tavily.post.call_args_list
            if "extract" in call.args[0]
        }
        assert any("category=musica" in url for url in asked["advanced"])
        # Basic dropped Ink Club's day lines on both archived versions.
        assert "https://www.inkclub.bergamo.it/calendario" in asked["advanced"]
        assert not any("ecodibergamo.it" in url for url in asked["basic"])
        assert not any("inkclub" in url for url in asked["basic"])
        assert "https://livemusicdieci10.it/" in asked["basic"]

    def test_a_weekday_calendar_reaches_the_model_already_dated(
        self, mock_learning_http, mock_tavily, mock_openai, monkeypatch
    ):
        """Shown "GIO 2" under "Luglio" as printed, the model moved July's
        nights to September. The source says so, and the dates are resolved
        before the page is read."""
        page = "Luglio\nGIO 2club\ndalle 22:00\nPUNK ROCK RADUNO\n#liveband\n"
        monkeypatch.setitem(
            conftest.TAVILY_EXTRACT_PAYLOAD,
            "results",
            [{"url": "https://www.inkclub.bergamo.it/calendario", "raw_content": page}],
        )
        mock_tavily.post.return_value = http_response(payload={"results": []})
        sweep.sweep_city("Bergamo")
        ink = [p for p in _prompts(mock_openai) if "inkclub.bergamo.it" in p]
        assert len(ink) == 1
        assert "(giovedì 2 luglio" in ink[0]
        assert "\nGIO 2club" not in ink[0]

    def test_only_the_sources_that_say_so_are_read_in_chunks(self):
        assert learning.date_first("ecodibergamo.it")
        # Druso puts the title first ("NAME / sab 19 set / Druso").
        assert not learning.date_first("drusobg.com")
        assert not learning.date_first("example.com")

    def test_advanced_pages_are_billed_at_the_advanced_rate(
        self, mock_learning_http, monkeypatch
    ):
        monkeypatch.setitem(
            conftest.TAVILY_EXTRACT_PAYLOAD,
            "results",
            [
                {"url": url, "raw_content": "x"}
                for url in learning.agenda_urls("Bergamo", "advanced")
            ],
        )
        # Five search slots, plus two credits for up to five advanced pages.
        assert sweep.sweep_city("Bergamo").stats["tavily_credits"] == 7


class TestTrialSlotIntegrity:
    def test_a_promoted_phrasing_leaves_the_trial_pool(self, mock_learning_http):
        """Standing already earns a slot; keeping it trial-eligible ran the
        identical query twice in one sweep and double-counted its runs."""
        store(
            mock_learning_http,
            queries=[
                {"template": "a", "status": "standing", "runs": 1},
                {"template": "b", "status": "candidate", "runs": 5},
            ],
        )
        assert learning.select_trial(["a", "b"]) == "b"

    def test_all_promoted_or_retired_means_no_trial(self, mock_learning_http):
        store(
            mock_learning_http,
            queries=[
                {"template": "a", "status": "standing", "runs": 1},
                {"template": "b", "status": "retired", "runs": 9},
            ],
        )
        assert learning.select_trial(["a", "b"]) is None


class TestSeedsAreLocal:
    def test_another_citys_seeds_do_not_narrow_this_sweep(self, mock_learning_http):
        """Prepending every seed for every city made the first-slot focus fire
        everywhere, so Torino's best query ran restricted to Bergamo-only sites
        — a guaranteed zero that then counted against the phrasing's yield."""
        include, _ = learning.domain_filters("Ivrea")
        assert include == []

    def test_a_citys_own_seeds_still_hold_from_the_first_sweep(
        self, mock_learning_http
    ):
        include, _ = learning.domain_filters("Bergamo")
        assert include[:3] == ["drusobg.com", "dastebergamo.com", "ecodibergamo.it"]


class TestDatedAgendas:
    """A URL that carries a date is built when the sweep runs: written once,
    the weekly sweep would read the week of 19-25 October 2026 forever."""

    def test_jds_is_read_a_day_at_a_time_from_today(self):
        urls = learning.jds_days("Marseille", date(2026, 10, 29))
        assert urls[0].endswith(
            "/marseille/agenda/agenda-du-jour/jeudi-29-octobre-2026-29-10-2026_JPJ"
        )
        # The first of a month is "1er", which is where the site redirects "1".
        assert urls[3].endswith("/dimanche-1er-novembre-2026-1-11-2026_JPJ")
        assert len(urls) == learning.JDS_DAYS + 1
        assert urls[-1].endswith("/electro-335_B")
        assert learning.jds_days("Torino") == []

    def test_songkick_is_read_this_month_and_the_next_per_city(self):
        urls = learning.songkick_months("Marseille", date(2026, 12, 15))
        assert urls[0].endswith("/156979-france-marseille/december-2026")
        assert urls[1].endswith("/156979-france-marseille/january-2027")
        assert urls[2].endswith("/genre/electronic")
        assert learning.songkick_months("Torino") == []

    def test_the_sweep_fetches_the_pages_built_today(self):
        today = date.today()
        month = f"/{learning.ENGLISH_MONTHS[today.month - 1]}-{today.year}"
        marseille = learning.agenda_urls("Marseille", "advanced")
        assert any(
            f"-{today.day}-{today.month:02d}-{today.year}_JPJ" in u for u in marseille
        )
        assert any(u.endswith(month) and "marseille" in u for u in marseille)
        torino = learning.agenda_urls("Torino", "advanced")
        assert not any("jds.fr" in u or "songkick" in u for u in torino)


def test_a_vouched_sources_note_reaches_the_prompt(
    mock_learning_http, mock_openai, monkeypatch
):
    """Read without its note, guidatorino named every event after its headline
    ("Mr Rain a Torino nel 2026: data e biglietti del concerto...")."""
    monkeypatch.setitem(
        conftest.TAVILY_EXTRACT_PAYLOAD,
        "results",
        [
            {
                "url": "https://www.guidatorino.com/eventi/torino/concerti/",
                "raw_content": "Mr Rain a Torino 19 Ottobre 2026 Orario: 21:00",
            }
        ],
    )
    sweep.sweep_city("Torino")
    prompts = [p for p in _prompts(mock_openai) if "guidatorino.com" in p]
    assert len(prompts) == 1
    assert "Notes on this site" in prompts[0]
    assert "never after the headline" in prompts[0]
    assert learning.hint("drusobg.com") == ""


def test_groups_and_stages_label_the_drafts_and_a_failed_call_changes_nothing(
    monkeypatch,
):
    from unittest.mock import Mock

    from laiive_shared import EventDraft

    drafts = [
        EventDraft(name="Club to Club 2026 - Lingotto Night", venue="Lingotto Fiere"),
        EventDraft(name="Jazz Night", venue="Hiroshima Mon Amour"),
    ]
    reply = Mock()
    reply.choices = [Mock()]
    reply.choices[0].message.content = (
        '{"groups": [{"name": "Club to Club", "kind": "festival", '
        '"aliases": ["C2C", 7], "members": [0, 9]}, {"name": " ", "members": [1]}], '
        '"stages": [{"i": 0, "stage": "Sala Gialla"}, {"i": 1, "stage": "hiroshima mon amour"}]}'
    )
    client = Mock()
    client.chat.completions.create.return_value = reply
    monkeypatch.setattr(page_reader, "_client", client)
    page_reader.add_groups(drafts, "C2C Festival 2026", "https://clubtoclub.it/")
    assert drafts[0].group.model_dump() == {
        "name": "Club to Club",
        "kind": "festival",
        "aliases": ["C2C"],
    }
    assert drafts[0].stage == "Sala Gialla"
    # A blank name is no group, and a stage named like the venue is the venue.
    assert (drafts[1].group, drafts[1].stage) == (None, None)

    client.chat.completions.create.side_effect = RuntimeError("down")
    assert page_reader.add_groups([EventDraft(name="x")], "", "u")[0].group is None


def test_formats_label_the_drafts_and_a_failed_call_changes_nothing(monkeypatch):
    from unittest.mock import Mock

    from laiive_shared import EventDraft

    drafts = [EventDraft(name="Tributo a Vasco"), EventDraft(name="UBOA")]
    reply = Mock()
    reply.choices = [Mock()]
    reply.choices[
        0
    ].message.content = (
        '{"formats": [{"i": 0, "format": "tribute", "words": "Tributo a"}, {"i": 9}]}'
    )
    client = Mock()
    client.chat.completions.create.return_value = reply
    monkeypatch.setattr(page_reader, "_client", client)
    page_reader.add_formats(drafts)
    assert (drafts[0].format, drafts[0].format_words) == ("tribute", "Tributo a")
    assert drafts[1].format is None

    client.chat.completions.create.side_effect = RuntimeError("down")
    assert page_reader.add_formats([EventDraft(name="x")])[0].format is None


def test_a_draft_without_a_genre_gets_the_sure_guess(monkeypatch):
    """Only drafts the page left without a genre are asked about, and a
    stated genre is never replaced (plans/genres.md, step 7)."""
    from unittest.mock import Mock

    from laiive_shared import EventDraft

    drafts = [EventDraft(name="Jazz trio", genre="jazz"), EventDraft(name="Goldie")]
    reply = Mock()
    reply.choices = [Mock()]
    reply.choices[0].message.content = (
        '{"genres": [{"i": 0, "genre": "drum and bass", "confidence": "high",'
        ' "why": "known act: drum and bass"}]}'
    )
    client = Mock()
    client.chat.completions.create.return_value = reply
    monkeypatch.setattr(page_reader, "_client", client)
    page_reader.add_genres(drafts, "https://example.com/")
    assert [d.genre for d in drafts] == ["jazz", "drum and bass"]


def test_each_city_reads_its_own_songkick_metro_page():
    from agent import learning

    assert learning.agenda_urls("Girona", "schema") == [
        "https://www.songkick.com/metro-areas/56332-spain-girona"
    ]
    bergamo = learning.agenda_urls("Bergamo", "schema")
    assert "https://www.songkick.com/metro-areas/30282-italy-bergamo" in bergamo
    assert not any("girona" in url for url in bergamo)
    assert learning.agenda_urls("Torino", "schema") == []


def test_madrid_reads_a_month_of_its_songkick_metro():
    from agent import learning

    base = "https://www.songkick.com/metro-areas/28755-spain-madrid"
    assert learning.agenda_urls("Madrid", "schema") == [
        base,
        f"{base}?page=2",
        f"{base}/genre/electronic",
        f"{base}/genre/electronic?page=2",
    ]


@pytest.mark.parametrize(
    ("city", "metro", "pages"),
    [
        ("Barcelona", "28714-spain-barcelona", 4),
        ("Milano", "30338-italy-milan", 4),
        ("Lisboa", "31802-portugal-lisbon", 1),
        ("Porto", "31805-portugal-porto", 1),
    ],
)
def test_the_four_cities_of_december_read_their_songkick_metro(city, metro, pages):
    """Barcelona and Milano two pages of the listing and of its electronic
    one, as Madrid; Lisboa and Porto the first page, which holds two months."""
    from agent import learning

    urls = learning.agenda_urls(city, "schema")
    assert len(urls) == pages
    assert urls[0] == f"https://www.songkick.com/metro-areas/{metro}"


def test_a_big_metro_reads_more_pages_and_its_electronic_listing():
    from agent import learning

    base = "https://www.songkick.com/metro-areas/24426-uk-london"
    london = learning.agenda_urls("London", "schema")
    assert london == [
        base,
        f"{base}?page=2",
        f"{base}?page=3",
        f"{base}/genre/electronic",
        f"{base}/genre/electronic?page=2",
        f"{base}/genre/electronic?page=3",
    ]
