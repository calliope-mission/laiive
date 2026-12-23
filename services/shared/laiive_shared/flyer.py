"""The shared flyer agent: a poster read into fields with confidences.

Claude Sonnet 5.5 (owner, 2026-11-10) reads only what is printed: it never
guesses, completes or translates, and every field carries how clearly its
words are printed. Dates come back split into digits as printed, so that
code, not the model, resolves the year and the weekday (resolve_date). The
caption is deliberately not shown to it: the two are compared afterwards.

Measured in Phase 1 on ten Instagram posters: 10 of 10 recognised, 9 of 10
dates agreeing with the caption, the tenth undated on the poster and left
null; $0.013 a flyer. The pusher's one-call prose read mangled two names
in three and filled a midnight nobody printed.

The client is the caller's: the search service builds one from its
settings, tests pass a fake. Nothing here reads a key.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

MODEL = "claude-sonnet-5-5"
PROMPT_VERSION = "flyer-v1"
EFFORT = "low"
MAX_TOKENS = 4000
# Sonnet 5.5 list price per token (dollars), for the run registry.
USD_PER_INPUT_TOKEN = 2.0 / 1e6
USD_PER_OUTPUT_TOKEN = 10.0 / 1e6

PROMPT = """You read a poster or flyer for a concert, a club night or a festival.
Return ONLY what is printed on the image, in the language it is printed in. Never
guess, never complete a name from your own knowledge, never translate. A field you
cannot read stays null (or an empty list) with confidence 0. Confidence is 0 to 1
and says how clearly the words are printed, not how likely they are.
Dates: copy them as printed and split day, month and year as digits only when the
poster prints them; a missing year stays null. Times: the hour as printed, with a
label when the poster says what it is (doors, start, end). A festival with a lineup
per day: fill lineup_by_day. The caption is NOT given to you on purpose."""

_FIELD = {
    "type": "object",
    "properties": {
        "value": {"type": ["string", "null"]},
        "confidence": {"type": "number"},
    },
    "required": ["value", "confidence"],
    "additionalProperties": False,
}

SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "is_event_poster": {"type": "boolean"},
        "event_name": _FIELD,
        "artists": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "value": {"type": "string"},
                    "confidence": {"type": "number"},
                },
                "required": ["value", "confidence"],
                "additionalProperties": False,
            },
        },
        "venue": _FIELD,
        "address": _FIELD,
        "city": _FIELD,
        "dates": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "printed": {"type": "string"},
                    "day": {"type": ["integer", "null"]},
                    "month": {"type": ["integer", "null"]},
                    "year": {"type": ["integer", "null"]},
                    "confidence": {"type": "number"},
                },
                "required": ["printed", "day", "month", "year", "confidence"],
                "additionalProperties": False,
            },
        },
        "times": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "printed": {"type": "string"},
                    "hour": {"type": ["integer", "null"]},
                    "minute": {"type": ["integer", "null"]},
                    "label": {"type": ["string", "null"]},
                    "confidence": {"type": "number"},
                },
                "required": ["printed", "hour", "minute", "label", "confidence"],
                "additionalProperties": False,
            },
        },
        "price": {
            "type": "object",
            "properties": {
                "printed": {"type": ["string", "null"]},
                "min": {"type": ["number", "null"]},
                "max": {"type": ["number", "null"]},
                "currency": {"type": ["string", "null"]},
                "confidence": {"type": "number"},
            },
            "required": ["printed", "min", "max", "currency", "confidence"],
            "additionalProperties": False,
        },
        "ticket_url": _FIELD,
        "organizer": _FIELD,
        "lineup_by_day": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "date_printed": {"type": "string"},
                    "artists": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["date_printed", "artists"],
                "additionalProperties": False,
            },
        },
        "genre_words": {"type": "array", "items": {"type": "string"}},
        "other_text": {"type": "string"},
    },
    "required": [
        "is_event_poster",
        "event_name",
        "artists",
        "venue",
        "address",
        "city",
        "dates",
        "times",
        "price",
        "ticket_url",
        "organizer",
        "lineup_by_day",
        "genre_words",
        "other_text",
    ],
    "additionalProperties": False,
}


@dataclass
class FlyerRead:
    """What the model read, and what the read cost."""

    data: dict[str, Any] = field(default_factory=dict)
    input_tokens: int = 0
    output_tokens: int = 0
    refused: bool = False
    model: str = MODEL

    @property
    def usd(self) -> float:
        return round(
            self.input_tokens * USD_PER_INPUT_TOKEN
            + self.output_tokens * USD_PER_OUTPUT_TOKEN,
            5,
        )

    @property
    def is_poster(self) -> bool:
        return bool(self.data.get("is_event_poster")) and not self.refused

    def value(self, name: str) -> str | None:
        """A text field's value, None when unread or empty."""
        node = self.data.get(name) or {}
        value = node.get("value") if isinstance(node, dict) else None
        return value.strip() if isinstance(value, str) and value.strip() else None

    def confidence(self, name: str) -> float:
        node = self.data.get(name) or {}
        return float(node.get("confidence") or 0.0) if isinstance(node, dict) else 0.0

    def artists(self) -> list[str]:
        return [
            a["value"].strip()
            for a in self.data.get("artists") or []
            if isinstance(a, dict)
            and isinstance(a.get("value"), str)
            and a["value"].strip()
        ]

    def reader(self) -> dict[str, str]:
        return {"model": self.model, "prompt": PROMPT_VERSION, "effort": EFFORT}


def media_type(image: bytes) -> str:
    if image[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if image[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if image[:4] == b"RIFF" and image[8:12] == b"WEBP":
        return "image/webp"
    if image[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    return "image/jpeg"


def read_flyer(
    client: Any, image: bytes, media: str = "", *, model: str = MODEL
) -> FlyerRead:
    """One structured read of one image.

    `client` is an anthropic.Anthropic (or a fake). JSON schema output and
    low effort, no temperature, no thinking parameter: adaptive thinking is
    the model's default and `disabled` is a 400 on this family.
    """
    response = client.messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        output_config={
            "effort": EFFORT,
            "format": {"type": "json_schema", "schema": SCHEMA},
        },
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media or media_type(image),
                            "data": base64.standard_b64encode(image).decode(),
                        },
                    },
                    {"type": "text", "text": PROMPT},
                ],
            }
        ],
    )
    usage = getattr(response, "usage", None)
    read = FlyerRead(
        input_tokens=int(getattr(usage, "input_tokens", 0) or 0),
        output_tokens=int(getattr(usage, "output_tokens", 0) or 0),
        model=model,
    )
    if getattr(response, "stop_reason", None) == "refusal":
        read.refused = True
        read.data = {"refusal": str(getattr(response, "stop_details", ""))}
        return read
    text = next(
        (b.text for b in response.content if getattr(b, "type", "") == "text"), ""
    )
    try:
        read.data = json.loads(text) if text else {}
    except json.JSONDecodeError:
        read.data = {}
    return read


def resolve_date(
    day: int | None, month: int | None, year: int | None, posted: date
) -> date | None:
    """The date a poster prints, resolved in code.

    With a year, that date. Without one, the next time that day and month
    come round on or after the day the post went up (a flyer announces what
    is ahead): "20 NOV" posted on 5 November is this year's; "3 GEN" posted
    in December is next year's. An impossible day (31 February) is None.
    """
    if not day or not month:
        return None
    for candidate_year in [year] if year else [posted.year, posted.year + 1]:
        try:
            resolved = date(candidate_year, month, day)
        except ValueError:
            continue
        if year or resolved >= posted - timedelta(days=1):
            return resolved
    return None
