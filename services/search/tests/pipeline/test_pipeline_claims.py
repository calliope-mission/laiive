"""Backlog 2 (owner, 2026-11-10): an Italian weekday-day-month claim is
resolved in code before it is doubted. "Sabato 21 Novembre" names the 21st,
whatever date the model resolved; only a claim no year can satisfy is left
to the owner as a doubt."""

from datetime import date, datetime

import pytest

from agent.pipeline import city_profile, extract

POSTED = date(2026, 11, 10)
NOW = datetime(2026, 11, 10, 12, 0)


class TestResolveClaim:
    @pytest.mark.parametrize(
        ("claim", "read", "expected"),
        [
            # The model said the 12th (a Thursday); the claim is Saturday the 21st.
            ("Sabato 21 Novembre", "2026-11-12T23:30:00", "2026-11-21T23:30:00"),
            ("sabato 21 novembre 2026", "2026-11-12T23:30:00", "2026-11-21T23:30:00"),
            ("Sab. 21 Nov", "2026-11-12T23:30:00", "2026-11-21T23:30:00"),
            ("Saturday 21st November", "2026-11-12T23:30:00", "2026-11-21T23:30:00"),
            # Already right: the same date back.
            ("Giovedì 12 novembre", "2026-11-12T21:00:00", "2026-11-12T21:00:00"),
            # No month in the claim: the month already read.
            ("Venerdì 13", "2026-11-12T22:00:00", "2026-11-13T22:00:00"),
            # Across the new year: 2 January 2027 is a Saturday.
            ("Sabato 2 Gennaio", "2026-01-02T22:00:00", "2027-01-02T22:00:00"),
        ],
    )
    def test_the_claim_names_the_date(self, claim, read, expected):
        fixed = extract.resolve_claim(claim, datetime.fromisoformat(read), POSTED)
        assert fixed is not None and fixed.isoformat() == expected

    @pytest.mark.parametrize(
        "claim",
        [
            "Sabato 12 Novembre",  # no nearby year has a Saturday 12 November
            "ogni martedì",  # a weekday alone
            "21 Novembre",  # no weekday: nothing to check against
            "",
        ],
    )
    def test_what_code_cannot_settle_is_none(self, claim):
        assert extract.resolve_claim(claim, datetime(2026, 11, 12, 21), POSTED) is None


class TestInTheMerge:
    def test_the_claim_corrects_the_model_and_no_doubt_is_raised(self):
        bergamo = city_profile.load("bergamo")
        post = {
            "source_id": "capogiro-joy-club-curno",
            "source_name": "CaPoGiRo",
            "source_kind": "venue",
            "town": "Curno",
            "handle": "capogiro",
            "shortcode": "x",
            "url": "https://www.instagram.com/p/x/",
            "caption": "Sabato 14 Novembre TOCAME",
            "timestamp": "2026-11-10T10:00:00+00:00",
            "images": [],
        }
        entries = [
            {
                "name": "TOCAME",
                "start_at": "2026-11-12T00:00:00",
                "start_at_claim": "Sabato 14 Novembre",
                "venue": "CaPoGiRo",
            }
        ]
        draft, record, doubts = extract.merge(entries, None, post, bergamo, NOW)
        assert draft.start_at == "2026-11-14T00:00:00"
        assert record["start_at"]["origin"] == "code"
        assert doubts == []

    def test_a_claim_no_date_fits_stays_a_doubt(self):
        bergamo = city_profile.load("bergamo")
        post = {
            "source_id": "x",
            "source_name": "X",
            "town": "Bergamo",
            "handle": "x",
            "shortcode": "y",
            "url": "u",
            "caption": "Sabato 12 Novembre",
            "timestamp": "2026-11-10T10:00:00+00:00",
            "images": [],
        }
        entries = [
            {
                "name": "Night",
                "start_at": "2026-11-12T21:00:00",
                "start_at_claim": "Sabato 12 Novembre",
                "venue": "X",
            }
        ]
        draft, record, doubts = extract.merge(entries, None, post, bergamo, NOW)
        assert draft.start_at == "2026-11-12T21:00:00"
        assert len(doubts) == 1 and "Saturday" in doubts[0]
        assert record["start_at"]["confidence"] <= 0.4
