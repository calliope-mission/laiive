"""Music or not (backlog 3, owner 2026-11-10): a course, a screening, a talk, a
market, a magician, a car meet, opera: turned away by code with the reason,
kept as rejected rows the owner can see. A mixed night with an act stays."""

from datetime import datetime

import pytest
from laiive_shared import EventDraft

from agent.pipeline import agendas, city_profile, extract
from agent.tavily import SearchHit
from conftest import http_response

NOW = datetime(2026, 11, 10, 12, 0)


@pytest.fixture
def bergamo():
    return city_profile.load("bergamo")


def verdict(bergamo, kind=None, **fields):
    return extract.music_verdict(EventDraft(**fields), bergamo, kind)


class TestMusicVerdict:
    @pytest.mark.parametrize(
        "fields",
        [
            {"name": "Corso di ricamo di amuleti tessili", "genre": "workshop"},
            {
                "name": "LA CHIRURGIA ROBOTICA NELLA PROTESICA",
                "description": "medici e fisioterapisti",
            },
            {
                "name": "OMAGGIO A BÉLA TARR",
                "description": "rassegna cinematografica, proiezione",
            },
            {
                "name": "Film Program",
                "description": "Il Film Program di Pedagogia della Speranza",
            },
            {"name": "Vita terrena di Amleto Marco Belelli", "genre": "magia"},
            {
                "name": "Vintage Pitstop",
                "description": "il raduno dedicato alle auto e alle moto",
            },
            {
                "name": "Life is Christmas",
                "description": "luci, colori e la magia del Natale",
            },
            {"name": "BERGHEM GIN FEST", "description": "degustazione di gin"},
            {
                "name": "LA REGOLA N. 6",
                "genre": "comedy",
                "description": "Maite risate, comico",
            },
            {"name": "Alahor in Granata", "genre": "opera"},
            {
                "name": "Donizetti Opera 2026",
                "artists": ["Lidia Fridman"],
                "description": "opera",
            },
        ],
    )
    def test_not_music(self, bergamo, fields):
        assert verdict(bergamo, **fields) is not None

    @pytest.mark.parametrize(
        "fields",
        [
            {"name": "UBOA", "artists": ["UBOA"]},
            {"name": "THE HOUSE OF WAX live!"},
            {"name": "LOWEGO djset!"},
            {"name": "SWAP PARTY + Marlon dj set", "artists": ["Marlon"]},
            {"name": "Tributo a Vasco Rossi", "format": "tribute"},
            {"name": "JAZZ NIGHT"},
            {"name": "KARAOKE CON DJ PINO E giro pizza"},
            {"name": "Mai dire 90", "description": "la festa anni 90 con i dj di NXT"},
            # Nothing says either way: not ours to turn away.
            {"name": "Serata speciale"},
        ],
    )
    def test_music_or_unknown_stays(self, bergamo, fields):
        assert verdict(bergamo, **fields) is None

    def test_the_caption_model_can_say_not_music(self, bergamo):
        kind = {
            "value": "not-music",
            "words": "presentazione del libro",
            "origin": "caption",
        }
        reason = verdict(bergamo, kind, name="Una sera con l'autore")
        assert (
            reason
            == "not music: presentazione del libro, caption: presentazione del libro"
        )
        # but not against an act it names itself
        assert verdict(bergamo, kind, name="Una sera", artists=["Verdena"]) is None

    def test_the_reason_names_the_words(self, bergamo):
        assert verdict(bergamo, name="Corso di ricamo") == "not music: corso"


def inserted(mock_store_http):
    return [
        c.kwargs["json"]
        for c in mock_store_http.post.call_args_list
        if c.args and "/rest/v1/review_items" in c.args[0]
    ]


class TestInTheQueue:
    def test_a_course_is_a_rejected_row_by_code(self, bergamo, mock_store_http):
        counts = {
            "undated": 0,
            "skipped_past": 0,
            "items": 0,
            "pending": 0,
            "duplicates": 0,
            "written": 0,
        }
        status = extract.enqueue(
            bergamo,
            EventDraft(
                name="Corso di ricamo",
                start_at="2026-11-18T19:30:00",
                venue="Maite",
                city="Bergamo",
            ),
            {
                "name": {
                    "value": "Corso di ricamo",
                    "confidence": 0.9,
                    "origin": "caption",
                }
            },
            [],
            meta={
                "source_id": "instagram.com/maite",
                "platform": "instagram",
                "post_id": "p",
                "source_url": "u",
                "image_sha256": None,
                "raw_text": "x",
            },
            source={"trusted": True},
            rate=None,
            seen=set(),
            counts=counts,
            job_id="job-3",
            now=NOW,
        )
        assert (
            status == "rejected" and counts["not_music"] == 1 and counts["items"] == 0
        )
        row = inserted(mock_store_http)[0]
        assert row["status"] == "rejected" and row["reject_reason"] == "not_music"
        assert row["extraction"]["not_music"]["reason"] == "not music: corso"
        assert "reviewed_by" not in row  # code, not the owner

    def test_the_web_path_turns_a_gin_fest_away(self, mock_store_http, monkeypatch):
        rows = [
            {
                "domain": "dastebergamo.com",
                "name": "Daste",
                "kind": "venue",
                "town": "Bergamo",
                "registry_status": "active",
                "channels": [
                    {
                        "type": "website",
                        "url": "https://www.dastebergamo.com/eventi/",
                        "method": "tavily_extract",
                        "chosen": True,
                    }
                ],
            }
        ]
        mock_store_http.get.side_effect = lambda url, *a, **k: http_response(
            200, rows if "search_sources" in url else []
        )
        monkeypatch.setattr(
            agendas.tavily,
            "extract",
            lambda urls, depth="basic": [
                SearchHit(url="https://dastebergamo.com/eventi/", raw_content="x")
            ],
        )
        monkeypatch.setattr(
            agendas.page_reader,
            "extract_events_from_page",
            lambda text, **kw: [
                EventDraft(
                    name="BERGHEM GIN FEST",
                    start_at="2026-11-20",
                    venue="Daste",
                    city="Bergamo",
                    description="degustazione",
                ),
                EventDraft(
                    name="NOSEDIVE + SAIRA",
                    start_at="2026-12-01T21:00:00",
                    venue="Daste",
                    city="Bergamo",
                    artists=["Nosedive", "Saira"],
                ),
            ],
        )
        summary = agendas.read_agendas("bergamo", now=NOW)
        assert summary["not_music"] == 1 and summary["pending"] == 1
        by_name = {r["draft"]["name"]: r for r in inserted(mock_store_http)}
        assert by_name["BERGHEM GIN FEST"]["status"] == "rejected"
        assert by_name["NOSEDIVE + SAIRA"]["status"] == "pending"
