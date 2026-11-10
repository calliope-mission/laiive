"""The flyer agent's request shape, its read, and the date rule code owns."""

import base64
import json
from datetime import date
from unittest.mock import MagicMock

from laiive_shared import flyer

POSTER = {
    "is_event_poster": True,
    "event_name": {"value": "UBOA", "confidence": 0.9},
    "artists": [
        {"value": "KOMATSU SAN", "confidence": 0.9},
        {"value": " ", "confidence": 0},
    ],
    "venue": {"value": "Lab Room | Discoteca Bolgia", "confidence": 0.9},
    "address": {"value": "Via Vaccarezza 8", "confidence": 0.8},
    "city": {"value": None, "confidence": 0},
    "dates": [
        {
            "printed": "SABATO 21 NOVEMBRE 2026",
            "day": 21,
            "month": 11,
            "year": 2026,
            "confidence": 0.97,
        }
    ],
    "times": [],
    "price": {
        "printed": None,
        "min": None,
        "max": None,
        "currency": None,
        "confidence": 0,
    },
    "ticket_url": {"value": None, "confidence": 0},
    "organizer": {"value": None, "confidence": 0},
    "lineup_by_day": [],
    "genre_words": ["hard dance"],
    "other_text": "",
}


def fake_client(payload=POSTER, *, stop_reason="end_turn", tokens=(4000, 400)):
    client = MagicMock()
    block = MagicMock()
    block.type = "text"
    block.text = json.dumps(payload)
    response = MagicMock()
    response.content = [block]
    response.stop_reason = stop_reason
    response.stop_details = "unsafe"
    response.usage.input_tokens, response.usage.output_tokens = tokens
    client.messages.create.return_value = response
    return client


class TestReadFlyer:
    def test_request_is_image_then_prompt_with_the_schema(self):
        client = fake_client()
        image = b"\xff\xd8\xff\xe0flyer"
        read = flyer.read_flyer(client, image)
        kwargs = client.messages.create.call_args.kwargs
        assert kwargs["model"] == flyer.MODEL
        assert kwargs["output_config"]["format"]["schema"] is flyer.SCHEMA
        assert kwargs["output_config"]["effort"] == "low"
        assert "temperature" not in kwargs and "thinking" not in kwargs
        content = kwargs["messages"][0]["content"]
        assert content[0]["source"]["media_type"] == "image/jpeg"
        assert base64.standard_b64decode(content[0]["source"]["data"]) == image
        assert content[1]["text"] == flyer.PROMPT
        assert read.is_poster
        assert read.value("venue") == "Lab Room | Discoteca Bolgia"
        assert read.value("city") is None and read.confidence("city") == 0
        assert read.artists() == ["KOMATSU SAN"], "a blank artist is no artist"
        assert read.usd == round(4000 * 2 / 1e6 + 400 * 10 / 1e6, 5)
        assert read.reader() == {
            "model": flyer.MODEL,
            "prompt": "flyer-v1",
            "effort": "low",
        }

    def test_a_refusal_is_not_a_poster(self):
        read = flyer.read_flyer(fake_client(stop_reason="refusal"), b"x", "image/png")
        assert read.refused and not read.is_poster
        assert read.input_tokens == 4000

    def test_unparseable_text_is_an_empty_read(self):
        client = fake_client()
        client.messages.create.return_value.content[0].text = "not json"
        read = flyer.read_flyer(client, b"x", "image/png")
        assert read.data == {} and not read.is_poster


class TestResolveDate:
    def test_a_printed_year_is_taken(self):
        assert flyer.resolve_date(21, 11, 2026, date(2026, 11, 5)) == date(2026, 11, 21)

    def test_without_a_year_the_next_occurrence_after_the_post(self):
        assert flyer.resolve_date(20, 11, None, date(2026, 11, 5)) == date(2026, 11, 20)
        assert flyer.resolve_date(3, 1, None, date(2026, 12, 20)) == date(2027, 1, 3)

    def test_the_post_day_itself_counts(self):
        assert flyer.resolve_date(10, 11, None, date(2026, 11, 10)) == date(
            2026, 11, 10
        )

    def test_an_impossible_or_missing_date_is_none(self):
        assert flyer.resolve_date(31, 2, None, date(2026, 11, 5)) is None
        assert flyer.resolve_date(None, 11, None, date(2026, 11, 5)) is None


def test_media_type():
    assert flyer.media_type(b"\x89PNG\r\n\x1a\n") == "image/png"
    assert flyer.media_type(b"RIFF\x00\x00\x00\x00WEBPVP8 ") == "image/webp"
    assert flyer.media_type(b"GIF89a") == "image/gif"
