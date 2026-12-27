"""Stage 4 over the ten real Phase 1 reads (fixtures/flyers_claude.json):
caption first, the poster for what it lacks, every date and town decided in
code, the review row that comes out, and the trusted gate."""

import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from agent.pipeline import city_profile, extract, runs
from conftest import flyer_response, http_response

FIXTURES = Path(__file__).parents[1] / "fixtures"
READS = {
    r["shortcode"]: r
    for r in json.loads((FIXTURES / "flyers_claude.json").read_text(encoding="utf-8"))
}
NOW = datetime(2026, 11, 10, 12, 0)

SOURCES = {
    "instagram.com/bolgia.official": {
        "domain": "instagram.com/bolgia.official",
        "name": "Bolgia",
        "town": "Osio Sopra",
        "trusted": False,
    },
    "kenda-sound-system-bergamo": {
        "domain": "kenda-sound-system-bergamo",
        "name": "Kendà Sound System",
        "town": "Bergamo",
        "trusted": False,
    },
    "instagram.com/circoloalbafo": {
        "domain": "instagram.com/circoloalbafo",
        "name": "Circolo al Bafo",
        "town": "Seriate",
        "trusted": False,
    },
}
SOURCE_OF = {
    "bolgia.official": "instagram.com/bolgia.official",
    "kendasoundsystem": "kenda-sound-system-bergamo",
    "circoloalbafo": "instagram.com/circoloalbafo",
}


def post_of(code: str, **overrides) -> dict:
    read = READS[code]
    shortcode = code
    source = SOURCES[SOURCE_OF[read["profile"]]]
    post = {
        "source_id": source["domain"],
        "source_name": source["name"],
        "town": source["town"],
        "handle": read["profile"],
        "owner": read["owner"],
        "shortcode": shortcode,
        "url": read["post_url"],
        "type": read["post_type"],
        "caption": read["caption"],
        "timestamp": read["taken_at"],
        "location_name": read.get("location_name") or "",
        "images": [
            {
                "sha256": read["sha256"],
                "path": read["file"],
                "media_type": read["media_type"],
            }
        ],
    }
    post.update(overrides)
    return post


def caption_says(mock_openai, events):
    reply = MagicMock()
    reply.choices = [MagicMock()]
    reply.choices[0].message.content = json.dumps({"events": events})
    reply.usage.prompt_tokens, reply.usage.completion_tokens = 600, 120
    mock_openai.chat.completions.create.return_value = reply


@pytest.fixture
def bergamo():
    return city_profile.load("bergamo")


@pytest.fixture(autouse=True)
def image_on_disk(monkeypatch):
    monkeypatch.setattr(
        extract.dataset, "load_local", lambda path: b"\xff\xd8\xff\xe0poster"
    )


@pytest.fixture(autouse=True)
def every_poster_read(monkeypatch):
    """These tests describe the full read; the default became `needed` on
    2026-11-10 and its own test sets it."""
    from config import settings

    monkeypatch.setattr(settings, "flyer_read", "always")


@pytest.fixture
def poster(mock_anthropic):
    """The poster the model reads next: one of the real Phase 1 reads."""

    def set_read(shortcode: str):
        mock_anthropic.messages.create.return_value = flyer_response(
            READS[shortcode]["extraction"]
        )

    return set_read


def inserted(mock_store_http):
    return [
        c.kwargs["json"]
        for c in mock_store_http.post.call_args_list
        if c.args and "/rest/v1/review_items" in c.args[0]
    ]


class TestDates:
    def test_caption_date_far_before_the_post_is_next_year(self):
        from datetime import date

        start = extract.caption_start(
            {"start_at": "2026-01-03T22:00:00"}, posted=date(2026, 12, 20)
        )
        assert start == datetime(2027, 1, 3, 22, 0)

    def test_caption_date_a_few_days_back_stays(self):
        from datetime import date

        start = extract.caption_start(
            {"start_at": "2026-11-08"}, posted=date(2026, 11, 10)
        )
        assert start == datetime(2026, 11, 8)

    def test_poster_start_uses_the_start_time(self):
        from datetime import date

        from laiive_shared.flyer import FlyerRead

        read = FlyerRead(data=READS["DfXKa2kIYAJ"]["extraction"])  # 20 NOV, FROM 22
        start, printed, confidence = extract.poster_start(read, date(2026, 11, 5))
        assert start == datetime(2026, 11, 20, 22, 0)
        assert printed == "20 NOV" and confidence > 0.9


class TestMerge:
    def test_caption_and_poster_agree_and_complete_each_other(self, bergamo):
        """UBOA at Bolgia: the caption has the date, the time and the list
        price; the poster has the five DJs, the address and the town."""
        from laiive_shared.flyer import FlyerRead

        post = post_of("DfZuXEsIVlQ")
        entries = [
            {
                "name": "UBOA",
                "start_at": "2026-11-21T23:30:00",
                "start_at_claim": "Sabato 21 Novembre",
                "venue": "Bolgia Lab Room",
                "price_min": 20,
                "price_currency": "EUR",
            }
        ]
        read = FlyerRead(data=READS["DfZuXEsIVlQ"]["extraction"])
        draft, record, doubts = extract.merge(entries, read, post, bergamo, NOW)
        assert draft.start_at == "2026-11-21T23:30:00"
        assert record["start_at"]["origin"] == "caption+poster"
        assert record["start_at"]["confidence"] == 0.95
        # The room the caption named is kept apart from the place (split_room).
        assert draft.venue == "Bolgia" and draft.stage == "Lab Room"
        assert record["venue"]["origin"] == "code"
        assert len(draft.artists) == 5 and record["artists"]["origin"] == "poster"
        assert (
            draft.address == "Via Vaccarezza 8"
            and record["address"]["origin"] == "poster"
        )
        # "Osio Sopra - BG" on the poster is the comune, spelled the comune's way.
        assert draft.city == "Osio Sopra" and record["city"]["origin"] == "code"
        assert draft.price_min == 20 and draft.genre == "hard-dance"
        assert draft.start_at_claim == "Sabato 21 Novembre"
        assert doubts == []

    def test_a_date_is_not_a_name_and_a_handle_is_not_a_venue(self, bergamo):
        """The first collect: "Sabato 21 Novembre" as the night's name next to
        a second item named UBOA for the same night, and "@zeroclub.bg" as the
        venue of a Zero Club post."""
        from laiive_shared.flyer import FlyerRead

        post = post_of("DfZuXEsIVlQ")
        entries = [
            {
                "name": "Sabato 21 Novembre",
                "start_at": "2026-11-21T23:30:00",
                "venue": "@bolgia.official",
            }
        ]
        read = FlyerRead(data=READS["DfZuXEsIVlQ"]["extraction"])
        draft, record, _ = extract.merge(entries, read, post, bergamo, NOW)
        assert draft.name == "UBOA" and record["name"]["origin"] == "poster"
        assert draft.venue == "Bolgia" and record["venue"]["origin"] == "code"

    def test_a_ticket_site_the_caption_writes_bare_is_the_ticket_link(self, bergamo):
        """Druso's captions: "Prevendita 👉 mailticket.it (link in bio)", in bold."""
        post = post_of(
            "DfhaTh7uzD1", caption="🎫 Prevendita 👉 𝗺𝗮𝗶𝗹𝘁𝗶𝗰𝗸𝗲𝘁.𝗶𝘁 (link in bio)"
        )
        entries = [
            {
                "name": "Radio Barabbina",
                "start_at": "2026-11-10T18:00:00",
                "venue": "Bafo",
                "ticket_url": "mailticket.it",
                "description": "Una serata di cumbia con il collettivo di Torino.",
            }
        ]
        draft, record, _ = extract.merge(entries, None, post, bergamo, NOW)
        assert draft.ticket_url == "https://mailticket.it"
        assert record["ticket_url"]["origin"] == "caption"
        assert draft.description == "Una serata di cumbia con il collettivo di Torino."
        entries[0]["ticket_url"] = "link in bio"
        draft, record, _ = extract.merge(entries, None, post, bergamo, NOW)
        assert draft.ticket_url is None and "ticket_url" not in record
        # A site the caption only names ("su Dice") is no link it wrote.
        entries[0]["ticket_url"] = "https://dice.fm"
        post = post_of("DfhaTh7uzD1", caption="Biglietti già in vendita su Dice")
        draft, record, _ = extract.merge(entries, None, post, bergamo, NOW)
        assert draft.ticket_url is None

    def test_link_in_bio_takes_the_profile_link(self, bergamo):
        entries = [
            {
                "name": "Radio Barabbina",
                "start_at": "2026-11-10T18:00:00",
                "venue": "Bafo",
            }
        ]
        bio = "https://linktr.ee/bafo"
        post = post_of(
            "DfhaTh7uzD1", caption="Prevendite disponibili, link in bio!", bio_link=bio
        )
        draft, record, _ = extract.merge(entries, None, post, bergamo, NOW)
        assert draft.ticket_url == bio and record["ticket_url"]["origin"] == "bio"
        assert record["ticket_url"]["confidence"] == extract.BIO_CONFIDENCE
        # A link the caption wrote wins; a caption that never says "bio" gets none.
        own = dict(entries[0], ticket_url="https://dice.fm/event/x")
        post = post_of(
            "DfhaTh7uzD1", caption="dice.fm/event/x, link in bio", bio_link=bio
        )
        assert (
            extract.merge([own], None, post, bergamo, NOW)[0].ticket_url
            == "https://dice.fm/event/x"
        )
        post = post_of("DfhaTh7uzD1", caption="Venerdì live", bio_link=bio)
        assert extract.merge(entries, None, post, bergamo, NOW)[0].ticket_url is None

    @pytest.mark.parametrize(
        "caption, price",
        [
            ("Sabato 14 Novembre dalle 23:30 @noidfamilia at @zeroclub.bg", None),
            ("Venerdì live! Ingresso libero", 0.0),
            ("Concerto 𝗴𝗿𝗮𝘁𝗶𝘀 in piazza", 0.0),
        ],
    )
    def test_a_free_price_needs_the_caption_to_say_free(self, bergamo, caption, price):
        """The model wrote 0 on captions that never said free (16 of 73)."""
        post = post_of("DfhaTh7uzD1", caption=caption)
        entries = [
            {
                "name": "Radio Barabbina",
                "start_at": "2026-11-10T18:00:00",
                "venue": "Bafo",
                "price_min": 0,
            }
        ]
        draft, _, _ = extract.merge(entries, None, post, bergamo, NOW)
        assert draft.price_min == price

    def test_a_date_name_with_no_poster_falls_back_to_the_acts(self, bergamo):
        post = post_of("DfhaTh7uzD1")
        entries = [
            {
                "name": "Martedì 10 novembre",
                "artists": ["Radio Barabbina"],
                "start_at": "2026-11-10T18:00:00",
                "venue": "Bafo",
            }
        ]
        draft, record, _ = extract.merge(entries, None, post, bergamo, NOW)
        assert draft.name == "Radio Barabbina" and record["name"]["origin"] == "code"

    def test_poster_only_when_the_caption_names_nothing(self, bergamo):
        from laiive_shared.flyer import FlyerRead

        post = post_of(
            "DfXKa2kIYAJ", timestamp="2026-11-05T10:00:00+00:00", location_name=""
        )
        read = FlyerRead(data=READS["DfXKa2kIYAJ"]["extraction"])
        draft, record, doubts = extract.merge([], read, post, bergamo, NOW)
        assert draft.name == "La Isla del Perreo"
        assert (
            draft.start_at == "2026-11-20T22:00:00"
            and record["start_at"]["origin"] == "poster"
        )
        assert draft.venue == "CSA Paci Paciana"
        # No town anywhere: the source's own town, from code.
        assert draft.city == "Bergamo" and record["city"]["origin"] == "code"
        assert draft.start_at_claim == "20 NOV"

    def test_caption_and_poster_disagree_is_a_doubt(self, bergamo):
        from laiive_shared.flyer import FlyerRead

        post = post_of("DfhdhChuLPS")  # poster: DOMENICA 15/11
        entries = [
            {
                "name": "LOWEGO djset",
                "start_at": "2026-11-14T16:00:00",
                "venue": "Circolo al Bafo",
            }
        ]
        read = FlyerRead(data=READS["DfhdhChuLPS"]["extraction"])
        draft, record, doubts = extract.merge(entries, read, post, bergamo, NOW)
        assert draft.start_at == "2026-11-14T16:00:00", (
            "the caption's word stands, flagged"
        )
        assert record["start_at"]["confidence"] == 0.3
        assert doubts and "2026-11-15" in doubts[0]

    def test_undated_on_both_sides_is_no_event(self, bergamo):
        from laiive_shared.flyer import FlyerRead

        post = post_of("DfhaTh7uzD1")  # il MarteDJ: the poster prints no date
        read = FlyerRead(data=READS["DfhaTh7uzD1"]["extraction"])
        assert extract.merge([], read, post, bergamo, NOW) is None

    def test_the_tagged_location_names_the_venue(self, bergamo):
        post = post_of("DfhaTh7uzD1", location_name="Circolo Al Bafo")
        entries = [
            {
                "name": "il MarteDJ",
                "artists": ["Radio Barabbina"],
                "start_at": "2026-11-10T18:00:00",
            }
        ]
        draft, record, _ = extract.merge(entries, None, post, bergamo, NOW)
        assert draft.venue == "Circolo Al Bafo" and record["venue"]["origin"] == "code"
        assert draft.city == "Seriate"

    def test_the_claim_decides_the_date_before_any_doubt(self, bergamo):
        # The model slipped a day; the claim names Friday the 13th and that is
        # a real date (backlog 2, 2026-11-10). A claim no date fits is still a
        # doubt: test_pipeline_claims.py.
        post = post_of("DfeP3yXu1Lt")
        entries = [
            {
                "name": "BRIT ROCK SPEEDWAY",
                "artists": ["A4"],
                "start_at": "2026-11-12T21:00:00",  # a Thursday
                "start_at_claim": "Venerdì 13 novembre",
                "venue": "Circolo al Bafo",
            }
        ]
        draft, record, doubts = extract.merge(entries, None, post, bergamo, NOW)
        assert draft.start_at == "2026-11-13T21:00:00"
        assert record["start_at"]["origin"] == "code" and doubts == []


class TestCaptionRead:
    @pytest.mark.parametrize(
        "value, link",
        [
            ("https://dice.fm/event/x", "https://dice.fm/event/x"),
            ("mailticket.it", "https://mailticket.it"),
            (
                "www.vivaticket.com/it/ticket/x",
                "https://www.vivaticket.com/it/ticket/x",
            ),
            ("link in bio", None),
            ("@druso_bergamo", None),
            ("+39 347 410 0909", None),
            ("Dice & TicketOne", None),
            ("", None),
        ],
    )
    def test_a_ticket_site_written_bare_is_a_link(self, value, link):
        assert extract.ticket_link(value) == link

    def test_the_caption_is_read_in_plain_letters(self, mock_openai):
        """Instagram's bold "font" is other code points; the model gets letters."""
        run = MagicMock()
        run.try_charge.return_value = True
        post = {
            "caption": "🎫 Prevendita 👉 𝗺𝗮𝗶𝗹𝘁𝗶𝗰𝗸𝗲𝘁.𝗶𝘁 · 𝟐𝟏 𝐍𝐨𝐯𝐞𝐦𝐛𝐫𝐞",
            "timestamp": NOW.isoformat(),
        }
        extract.read_caption(post, run)
        prompt = mock_openai.chat.completions.create.call_args.kwargs["messages"][0][
            "content"
        ]
        assert "mailticket.it · 21 Novembre" in prompt


class TestConfidence:
    def test_the_weakest_required_field_sets_it(self):
        record = {
            "name": {"confidence": 0.9},
            "start_at": {"confidence": 0.95},
            "venue": {"confidence": 0.6},
            "city": {"confidence": 0.9},
        }
        assert extract.confidence(record, {"status": "new"}, [], None) == 0.6
        assert extract.confidence(
            record, {"status": "similar"}, [], None
        ) == pytest.approx(0.42)
        assert extract.confidence(record, {"status": "new"}, ["doubt"], None) == 0.4
        assert extract.confidence(record, {"status": "new"}, [], 0.5) == pytest.approx(
            0.45
        )

    def test_a_missing_required_field_is_zero(self):
        assert (
            extract.confidence(
                {"name": {"confidence": 0.9}}, {"status": "new"}, [], None
            )
            == 0
        )


class TestStage:
    def test_posts_become_pending_items(
        self, bergamo, mock_store_http, mock_openai, poster
    ):
        caption_says(
            mock_openai,
            [
                {
                    "name": "UBOA",
                    "start_at": "2026-11-21T23:30:00",
                    "start_at_claim": "Sabato 21 Novembre",
                    "venue": "Bolgia Lab Room",
                    "price_min": 20,
                    "price_currency": "EUR",
                }
            ],
        )
        poster("DfZuXEsIVlQ")
        summary = extract.extract_posts(
            bergamo, [post_of("DfZuXEsIVlQ")], SOURCES, job_id="job-1", now=NOW
        )
        assert summary["items"] == 1 and summary["pending"] == 1
        assert summary["flyers_read"] == 1 and summary["captions_read"] == 1
        rows = inserted(mock_store_http)
        assert len(rows) == 1
        row = rows[0]
        assert row["status"] == "pending" and row["run_id"] == "job-1"
        assert row["source_id"] == "instagram.com/bolgia.official"
        assert row["image_sha256"] == READS["DfZuXEsIVlQ"]["sha256"]
        assert row["draft"]["start_at"] == "2026-11-21T23:30:00"
        assert row["missing"] == []
        assert row["dedup"]["status"] == "new"
        assert row["confidence"] >= 0.85
        assert row["extraction"]["poster"]["is_poster"] is True
        # The read landed on the dataset row.
        recorded = [
            c
            for c in mock_store_http.patch.call_args_list
            if "flyer_images" in c.args[0]
        ]
        assert recorded and recorded[0].kwargs["json"]["reader"]["prompt"] == "flyer-v1"
        assert len(summary["budget"]) == 2

    def test_a_recap_and_a_photo_make_no_item(
        self, bergamo, mock_store_http, mock_openai
    ):
        caption_says(mock_openai, [])
        summary = extract.extract_posts(
            bergamo, [post_of("DeR8EwHDdWc")], SOURCES, now=NOW
        )
        assert summary["items"] == 0 and summary["undated"] == 1
        assert inserted(mock_store_http) == []

    def test_the_past_is_dropped(self, bergamo, mock_store_http, mock_openai, poster):
        caption_says(mock_openai, [])
        poster("DeR8EwHDdWc")  # SABATO 10 OTTOBRE, posted 2026-10-01
        summary = extract.extract_posts(
            bergamo,
            [post_of("DeR8EwHDdWc", timestamp="2026-10-01T10:00:00+00:00")],
            SOURCES,
            now=NOW,
        )
        assert summary["skipped_past"] == 1 and summary["items"] == 0

    def test_an_existing_event_is_a_duplicate(
        self, bergamo, mock_store_http, mock_openai, monkeypatch
    ):
        from agent import graph

        caption_says(
            mock_openai,
            [{"name": "UBOA", "start_at": "2026-11-21T23:30:00", "venue": "Bolgia"}],
        )
        monkeypatch.setattr(
            graph,
            "probe_duplicate",
            lambda draft: graph.GraphMatch(uid="ev-1", name="UBOA", score=1.0),
        )
        summary = extract.extract_posts(
            bergamo, [post_of("DfZuXEsIVlQ")], SOURCES, now=NOW
        )
        assert summary["duplicates"] == 1 and summary["pending"] == 0
        row = inserted(mock_store_http)[0]
        assert row["status"] == "duplicate" and row["dedup"]["matched_uid"] == "ev-1"

    def test_the_same_night_twice_in_one_run_is_one_item(
        self, bergamo, mock_store_http, mock_openai
    ):
        caption_says(
            mock_openai,
            [{"name": "UBOA", "start_at": "2026-11-21T23:30:00", "venue": "Bolgia"}],
        )
        posts = [post_of("DfZuXEsIVlQ"), post_of("DfZuXEsIVlQ", shortcode="again")]
        summary = extract.extract_posts(bergamo, posts, SOURCES, now=NOW)
        assert summary["items"] == 2 and summary["duplicates"] == 1

    def test_a_trusted_source_writes_a_confident_complete_new_item(
        self, bergamo, mock_store_http, mock_openai, poster, monkeypatch
    ):
        from agent import graph

        written = []

        def write_event(draft, source_url=""):
            written.append((draft, source_url))
            return MagicMock(status="created", uid="ev-new", name=draft.name)

        monkeypatch.setattr(graph, "write_event", write_event)
        from config import settings

        monkeypatch.setattr(settings, "trusted_confidence", 0.9)
        caption_says(
            mock_openai,
            [
                {
                    "name": "UBOA",
                    "start_at": "2026-11-21T23:30:00",
                    "venue": "Bolgia Lab Room",
                }
            ],
        )
        poster("DfZuXEsIVlQ")
        trusted = {
            **SOURCES,
            "instagram.com/bolgia.official": {
                **SOURCES["instagram.com/bolgia.official"],
                "trusted": True,
            },
        }
        summary = extract.extract_posts(
            bergamo, [post_of("DfZuXEsIVlQ")], trusted, now=NOW
        )
        assert (
            summary["written"] == 1
            and written[0][1] == READS["DfZuXEsIVlQ"]["post_url"]
        )
        row = inserted(mock_store_http)[0]
        assert row["status"] == "approved" and row["written_uid"] == "ev-new"

    def test_an_untrusted_source_never_writes(
        self, bergamo, mock_store_http, mock_openai, poster, monkeypatch
    ):
        from agent import graph

        monkeypatch.setattr(
            graph, "write_event", lambda *a, **k: pytest.fail("wrote without trust")
        )
        caption_says(
            mock_openai,
            [
                {
                    "name": "UBOA",
                    "start_at": "2026-11-21T23:30:00",
                    "venue": "Bolgia Lab Room",
                }
            ],
        )
        poster("DfZuXEsIVlQ")
        summary = extract.extract_posts(
            bergamo, [post_of("DfZuXEsIVlQ")], SOURCES, now=NOW
        )
        assert summary["written"] == 0 and summary["pending"] == 1

    def test_no_flyer_budget_still_reads_the_caption(
        self, bergamo, mock_store_http, mock_openai, mock_anthropic, monkeypatch
    ):
        monkeypatch.setattr(
            runs,
            "BUDGETS",
            {**runs.BUDGETS, "anthropic": {"run": 0, "month": 0, "money": "usd"}},
        )
        caption_says(
            mock_openai,
            [{"name": "UBOA", "start_at": "2026-11-21T23:30:00", "venue": "Bolgia"}],
        )
        summary = extract.extract_posts(
            bergamo, [post_of("DfZuXEsIVlQ")], SOURCES, now=NOW
        )
        mock_anthropic.messages.create.assert_not_called()
        assert summary["items"] == 1 and summary["flyers_read"] == 0
        assert "budget_stop" in summary["budget"][1]

    def test_flyer_read_needed_skips_a_complete_caption(
        self, bergamo, mock_store_http, mock_openai, mock_anthropic, monkeypatch
    ):
        from config import settings

        monkeypatch.setattr(settings, "flyer_read", "needed")
        caption_says(
            mock_openai,
            [
                {
                    "name": "UBOA",
                    "artists": ["Komatsu San"],
                    "start_at": "2026-11-21T23:30:00",
                    "venue": "Bolgia",
                }
            ],
        )
        extract.extract_posts(bergamo, [post_of("DfZuXEsIVlQ")], SOURCES, now=NOW)
        mock_anthropic.messages.create.assert_not_called()

    def test_approval_rates_need_enough_reviews(self, mock_store_http):
        mock_store_http.get.return_value = http_response(
            200,
            [{"source_id": "a", "status": "approved"}] * 4
            + [{"source_id": "a", "status": "rejected"}]
            + [{"source_id": "b", "status": "approved"}] * 2,
        )
        assert extract.approval_rates(["a", "b"]) == {"a": 0.8}


class TestSeen:
    """A post is seen once it is read, not once it is collected (2026-12-25:
    an expired key left 722 posts marked and never read)."""

    def seen(self, store_http) -> list[str]:
        return [
            row["post_id"]
            for c in store_http.post.call_args_list
            if "/rest/v1/seen_posts" in c.args[0]
            for row in c.kwargs["json"]
        ]

    def posts(self, *names: str) -> list[dict]:
        """Newest first, as the actor returns them, caption only."""
        return [
            post_of(
                "DfZuXEsIVlQ",
                shortcode=name,
                caption=name,
                timestamp=f"2026-11-{20 - i:02d}T10:00:00.000Z",
                images=[],
            )
            for i, name in enumerate(names)
        ]

    def answers(self, mock_openai, broken: set[str]):
        """Every caption reads as no event, except those the model refuses."""

        def create(**kwargs):
            prompt = kwargs["messages"][0]["content"]
            if any(name in prompt for name in broken):
                raise RuntimeError("401 expired_secret_key")
            return good

        caption_says(mock_openai, [])
        good = mock_openai.chat.completions.create.return_value
        mock_openai.chat.completions.create.side_effect = create

    def test_an_expired_key_marks_nothing_and_fails_the_job(
        self, bergamo, mock_store_http, mock_openai
    ):
        names = ["post-e", "post-d", "post-c", "post-b", "post-a"]
        self.answers(mock_openai, set(names))
        with pytest.raises(RuntimeError, match="expired"):
            extract.extract_posts(bergamo, self.posts(*names), SOURCES, now=NOW)
        assert self.seen(mock_store_http) == []
        assert (
            mock_openai.chat.completions.create.call_count
            == extract.MAX_FAILED_IN_A_ROW
        )

    def test_a_single_post_that_fails_fails_the_job(
        self, bergamo, mock_store_http, mock_openai
    ):
        self.answers(mock_openai, {"post-a"})
        with pytest.raises(RuntimeError):
            extract.extract_posts(bergamo, self.posts("post-a"), SOURCES, now=NOW)
        assert self.seen(mock_store_http) == []

    def test_an_outage_midway_leaves_only_newer_posts(
        self, bergamo, mock_store_http, mock_openai
    ):
        names = ["post-f", "post-e", "post-d", "post-c", "post-b", "post-a"]
        self.answers(mock_openai, {"post-f", "post-e", "post-d"})
        with pytest.raises(RuntimeError):
            extract.extract_posts(bergamo, self.posts(*names), SOURCES, now=NOW)
        assert self.seen(mock_store_http) == ["post-a", "post-b", "post-c"]

    def test_one_bad_post_does_not_stop_the_others(
        self, bergamo, mock_store_http, mock_openai
    ):
        self.answers(mock_openai, {"post-b"})
        summary = extract.extract_posts(
            bergamo, self.posts("post-c", "post-b", "post-a"), SOURCES, now=NOW
        )
        assert self.seen(mock_store_http) == ["post-a", "post-c"]
        assert summary["unread"] == 1

    def test_no_caption_budget_leaves_the_rest_for_later(
        self, bergamo, mock_store_http, mock_openai, monkeypatch
    ):
        monkeypatch.setattr(
            runs, "BUDGETS", {**runs.BUDGETS, "openai": {"run": 1, "month": 9}}
        )
        self.answers(mock_openai, set())
        summary = extract.extract_posts(
            bergamo, self.posts("post-c", "post-b", "post-a"), SOURCES, now=NOW
        )
        assert self.seen(mock_store_http) == ["post-a"]
        assert summary["unread"] == 2

    def test_a_poster_not_read_is_not_seen_when_the_caption_says_nothing(
        self, bergamo, mock_store_http, mock_openai, poster, mock_anthropic
    ):
        caption_says(mock_openai, [])
        poster("DfZuXEsIVlQ")
        mock_anthropic.messages.create.side_effect = RuntimeError("401")
        post = post_of("DfZuXEsIVlQ")
        summary = extract.extract_posts(bergamo, [post], SOURCES, now=NOW)
        assert self.seen(mock_store_http) == [] and summary["unread"] == 1


class TestReread:
    """The queue read again (owner, 2026-11-13): each item rebuilt from its
    stored caption and poster read, the bio link for "link in bio"."""

    BOLGIA = {
        "domain": "instagram.com/bolgia.official",
        "name": "Bolgia",
        "town": "Osio Sopra",
        "kind": "venue",
        "channels": [
            {"type": "instagram", "handle": "bolgia.official", "chosen": True}
        ],
    }
    OLD = {
        "name": "UBOA",
        "start_at": "2026-11-21T23:30:00",
        "venue": "Bolgia",
        "city": "Osio Sopra",
        "price_min": 0.0,
    }

    @pytest.fixture
    def world(self, monkeypatch):
        from agent.pipeline import providers, registry, store

        item = {
            "id": "i1",
            "source_id": self.BOLGIA["domain"],
            "post_id": "P1",
            "source_url": "https://www.instagram.com/p/P1/",
            "raw_text": "Sabato 21 Novembre UBOA @ Bolgia. Prevendite link in bio",
            "draft": dict(self.OLD),
            "extraction": {"prompt": {"caption": "caption-v1"}},
            "dedup": {"status": "new"},
            "created_at": "2026-11-10T10:00:00Z",
        }

        def get(table, params):
            if (
                table == "review_items"
                and params.get("status") == "in.(pending,duplicate)"
            ):
                return [item]
            if table == "flyer_images":
                return [
                    {
                        "post_id": "P1",
                        "sha256": "s",
                        "path": "bergamo/P1.jpg",
                        "media_type": "image/jpeg",
                        "posted_at": "2026-11-09T10:00:00Z",
                        "location_name": "",
                        "extraction": None,
                    }
                ]
            return []

        patched: list[tuple] = []
        monkeypatch.setattr(store, "get", get)
        monkeypatch.setattr(
            store, "patch", lambda t, m, v: patched.append((t, m, v)) or [v]
        )
        monkeypatch.setattr(store, "insert", lambda t, row: {"id": "run-1", **row})
        monkeypatch.setattr(registry, "rows", lambda city, status=None: [self.BOLGIA])
        monkeypatch.setattr(providers, "apify_usd_this_month", lambda: 0.0)
        asked: list[list[str]] = []
        monkeypatch.setattr(
            providers,
            "instagram_bio_links",
            lambda handles: (
                asked.append(handles)
                or (
                    {"bolgia.official": "https://linktr.ee/bolgia"},
                    {"usd": 0.005, "profiles": 1},
                )
            ),
        )
        # The model reads the caption as it did the first time: an invented "free".
        reads = [dict(self.OLD, price_min=0)]
        monkeypatch.setattr(extract, "read_caption", lambda post, run: reads)
        return SimpleNamespace(patched=patched, asked=asked, item=item, reads=reads)

    def written(self, world) -> dict:
        [(_, match, values)] = [p for p in world.patched if p[0] == "review_items"]
        assert match == {"id": "eq.i1"}
        return values

    def test_a_dry_run_writes_nothing_and_says_what_would_change(self, world):
        out = extract.reread_queue("bergamo", now=NOW)
        assert world.asked == [["bolgia.official"]]
        assert out["changed"] == 1 and out["fields"] == {
            "price_min": 1,
            "ticket_url": 1,
        }
        assert {c["field"] for c in out["changes"]} == {"price_min", "ticket_url"}
        assert not [p for p in world.patched if p[0] == "review_items"]

    def test_a_write_applies_the_rules_and_keeps_the_draft_it_replaces(self, world):
        extract.reread_queue("bergamo", write=True, now=NOW)
        values = self.written(world)
        old = {k: v for k, v in self.OLD.items() if k != "price_min"}
        assert values["draft"] == {**old, "ticket_url": "https://linktr.ee/bolgia"}
        assert values["extraction"]["ticket_url"]["origin"] == "bio"
        assert values["extraction"]["previous"] == {
            "draft": self.OLD,
            "prompt": {"caption": "caption-v1"},
        }
        # The required fields did not move: confidence and missing stay as they were.
        assert set(values) == {"draft", "extraction"}

    def test_the_same_text_read_again_keeps_the_first_read(self, world):
        """The dry run: "karaoke night" came back "serata speciale". A "…" is
        the same text too, though NFKC folds it."""
        world.item["raw_text"] += " Vi aspettiamo…"
        world.reads[0] = dict(
            self.OLD, name="serata speciale", description="Una notte di jazz."
        )
        extract.reread_queue("bergamo", write=True, now=NOW)
        draft = self.written(world)["draft"]
        assert draft["name"] == "UBOA" and draft["description"] == "Una notte di jazz."

    def test_bold_letters_the_first_read_copied_come_back_plain(self, world):
        """Nothing else moves: the model's new name for the night is not taken."""
        world.item["raw_text"] = (
            "Sabato 21 Novembre 𝗨𝗕𝗢𝗔 @ Bolgia. Prevendite link in bio"
        )
        world.item["draft"] = dict(
            self.OLD, name="𝗨𝗕𝗢𝗔", artists=["𝗞𝗢𝗠𝗔𝗧𝗦𝗨 𝗦𝗔𝗡", "Pills"]
        )
        world.reads[0] = dict(self.OLD, name="UBOA live")
        extract.reread_queue("bergamo", write=True, now=NOW)
        draft = self.written(world)["draft"]
        assert draft["name"] == "UBOA" and draft["artists"] == ["KOMATSU SAN", "Pills"]
