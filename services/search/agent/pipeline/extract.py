"""Stage 4: a collected post into review items. Code decides, models read.

The caption is read first (gpt-4o-mini, the extraction model the sweeps use),
because it carries the date, the time and the price in words; the poster is
read by the shared flyer agent (Claude Sonnet 5.5) for what the caption
lacks: the lineup, the venue, the address. Then code merges: the caption
wins on price, time and ticket link, the poster on names and places the
caption never gave, the day and month must agree where both have them, the
year comes from the post date, the town is checked against the comuni, the
weekday against the date, the past is dropped, and the existing dedup rings
(the run's own key, the graph probe, the vector neighbour) give the verdict.
Every item lands in review_items as `pending`; nothing is written to the
graph unless the source is trusted and the item clears the confidence bar.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import UTC, date, datetime
from typing import Any

from anthropic import Anthropic
from laiive_shared import EventDraft, check_draft, missing_required
from laiive_shared.checks import claimed_weekday
from laiive_shared import flyer as flyer_agent
from laiive_shared.drafts import entries_from_json, entry_to_draft, strip_fences
from laiive_shared.neo4j_writer import parse_start_at
from laiive_shared.normalize import norm
from loguru import logger

from agent import graph, page_reader
from agent.pipeline import dataset, providers, registry, store
from agent.pipeline.city_profile import CityProfile, handle_of
from agent.pipeline.city_profile import load as load_profile
from agent.pipeline.runs import Run
from config import settings

# Built once; the key may be empty on a box without one, and the read then
# fails at call time and is logged, never at import. Patched in tests.
_anthropic = Anthropic(api_key=settings.anthropic_api_key or None)

TABLE = "review_items"
# v2 (2026-11-13): the same words, the caption read in plain letters (NFKC).
# A rewrite asking for a fuller description and for ticket sites lost
# descriptions and links on the queue's 179 captions (A/B, the plan's
# Decisions), so the words stayed.
CAPTION_PROMPT_VERSION = "caption-v2"
# gpt-4o-mini list price per token, for the run registry.
MINI_IN, MINI_OUT = 0.15 / 1e6, 0.60 / 1e6
# What the guard is charged before a call; the call's own usage replaces it.
FLYER_USD_ESTIMATE = 0.015
CAPTION_USD_ESTIMATE = 0.001
REQUIRED = ("name", "start_at", "venue", "city")
# A field the caption states, in words: at the trusted bar on its own, so a
# trusted source's plain-text announcement can be written without review.
CAPTION_CONFIDENCE = 0.9
# Reviewed items a source needs before its approval rate weighs on confidence.
RATE_MIN_REVIEWED = 5

CAPTION_PROMPT = """This is the caption of an Instagram post by {source} ({town}), published on {posted}.
Extract the upcoming events it ANNOUNCES, and say of each whether it is live music.
A recap of a night that already happened, a thank-you, a photo dump, a menu or an
opening-hours post announces nothing: return an empty list.

Live music means a concert or band night, a DJ set, a club night, a jam session, a
festival, or a singer, choir or ensemble performing for an audience. It does NOT
include, even at a music venue: courses, workshops and laboratories, talks,
readings, book launches and conferences, film screenings and cinema programmes,
theatre, comedy and stand-up, magic shows, opera, exhibitions, markets and swap
parties, car or bike meets, tournaments and games, tastings, festive lights, and
parties with no music act named. An event that mixes the two (a swap party with a
DJ set, a talk followed by a concert) is live music: name the act.

Return JSON {{"events": [ ... ]}} where each entry carries ONLY the fields the caption
states:
{{
  "kind": "live-music" | "not-music",
  "kind_words": string,      // the one to three words of the caption that say what
                             // the event is ("corso", "proiezione", "dj set"), verbatim
  "name": string,            // the night's title as written (do NOT invent one)
  "artists": [string, ...],  // the acts, DJs, bands or collectives performing
  "start_at": "YYYY-MM-DDTHH:MM:SS", // the date the caption names, resolved from the
                             // publish date: a weekday or a day without a year is the
                             // NEXT such date on or after {posted}; "YYYY-MM-DD" when
                             // no time is stated
  "start_at_claim": string,  // the date EXACTLY as the caption words it ("Sabato 21
                             // Novembre"), verbatim, when it names one; omit otherwise
  "venue": string,           // the place as named; an @handle when only a handle names it
  "address": string,
  "city": string,
  "price_min": number,       // OMIT unless a price is stated; 0 only when it says free,
                             // gratis or ingresso libero
  "price_max": number,
  "price_currency": string,  // ISO code; EUR for the euro sign
  "description": string,     // one short line in the caption's own words
  "genre": string,           // lowercase-hyphenated slug when the caption names a style
  "ticket_url": string       // only a URL that is in the caption
}}

Rules:
- One entry per event; a weekly series ("ogni martedì") is ONE entry, for the next date.
- NEVER invent data. Omit any field the caption does not state. A hashtag is not a venue.
- A "lista" price (the guest list) is price_min with its amount.
- JSON only. No explanation, no markdown fences.

Caption:
{text}"""


# ── the two reads ─────────────────────────────────────────────────────────────


# What makes a caption's price 0. The model wrote 0 on 16 of 73 priced
# captions that say nothing of the kind (A/B of 2026-11-13).
_FREE = re.compile(r"\bgratis\b|\bgratuit[oa]\b|\bfree\b|\bliber[oa]\b", re.I)
_BARE_LINK = re.compile(r"^(www\.)?[\w-]+(\.[\w-]+)+(/\S*)?$")


def ticket_link(value: Any) -> str | None:
    """A ticket link a card can open. A caption writes a ticket site as a bare
    address ("mailticket.it", "dice.fm/event/x"): it gets https://. Words, an
    @handle or a phone number are no link."""
    text = str(value or "").strip()
    if text.startswith(("http://", "https://")):
        return text
    return f"https://{text}" if _BARE_LINK.match(text) else None


_IN_BIO = re.compile(r"\bin (the )?bio\b|\bnella bio\b", re.I)
# The profile's link is the weakest ticket link: often a page of links for
# every night, not this one's.
BIO_CONFIDENCE = 0.6


def link_in_bio(text: str) -> bool:
    """The caption sends to the profile's link ("Tickets Link in bio", "link
    nella bio"): 11 of the queue's 123 music nights (2026-11-13)."""
    return bool(_IN_BIO.search(unicodedata.normalize("NFKC", text or "")))


def written_in(link: str, text: str) -> bool:
    """The link's site is written in the text. "Biglietti su Dice" came back as
    https://dice.fm, a home page the caption never wrote (2 of 15 links)."""
    host = re.sub(r"^https?://(www\.)?", "", link).split("/")[0].lower()
    return bool(host) and host in text.lower()


def _usage_usd(response: Any, price_in: float, price_out: float) -> float:
    usage = getattr(response, "usage", None)
    try:
        return round(
            int(getattr(usage, "prompt_tokens", 0) or 0) * price_in
            + int(getattr(usage, "completion_tokens", 0) or 0) * price_out,
            6,
        )
    except (TypeError, ValueError):
        return 0.0


def read_caption(post: dict, run: Run) -> list[dict]:
    """The events a caption announces, as the model's raw entries."""
    # Plain letters: Instagram's bold and italic "fonts" are other code points
    # (𝗺𝗮𝗶𝗹𝘁𝗶𝗰𝗸𝗲𝘁.𝗶𝘁, 𝟐𝟏 𝐍𝐨𝐯𝐞𝐦𝐛𝐫𝐞), which NFKC folds back to mailticket.it, 21 Novembre.
    text = unicodedata.normalize("NFKC", post.get("caption") or "").strip()
    if not text or not run.try_charge(1, CAPTION_USD_ESTIMATE):
        return []
    posted = _posted_date(post)
    prompt = CAPTION_PROMPT.format(
        source=post.get("source_name") or post.get("handle") or "a source",
        town=post.get("town") or "",
        posted=f"{posted.isoformat()} ({posted.strftime('%A')})",
        text=text[:6000],
    )
    response = page_reader._client.chat.completions.create(
        model=settings.extraction_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
    )
    run.spend(usd=_usage_usd(response, MINI_IN, MINI_OUT) - CAPTION_USD_ESTIMATE)
    content = strip_fences((response.choices[0].message.content or "").strip())
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        logger.warning(f"{post.get('url')}: unparseable caption reply: {content[:120]}")
        return []
    return entries_from_json(data)


def read_poster(post: dict, run: Run) -> flyer_agent.FlyerRead | None:
    """The first image of the post through the shared flyer agent; the read
    is recorded on the dataset row. None when there is no image, no budget
    or no key."""
    images = post.get("images") or []
    if not images:
        return None
    image = images[0]
    data = dataset.load_local(image["path"]) if image.get("path") else None
    if data is None:
        logger.warning(
            f"{post.get('url')}: image {image.get('path')} not on disk, not read"
        )
        return None
    if not run.try_charge(1, FLYER_USD_ESTIMATE):
        return None
    try:
        read = flyer_agent.read_flyer(
            _anthropic, data, image.get("media_type") or "", model=settings.flyer_model
        )
    except Exception as e:  # noqa: BLE001 - one unread poster is not a lost post
        logger.warning(f"{post.get('url')}: flyer read failed: {e}")
        run.spend(usd=-FLYER_USD_ESTIMATE)
        return None
    run.spend(usd=read.usd - FLYER_USD_ESTIMATE)
    if image.get("sha256"):
        dataset.record_read(image["sha256"], read.reader(), read.data, read.usd)
    return read


def needs_poster(entries: list[dict]) -> bool:
    """Whether the caption left out what a poster usually prints."""
    if not entries:
        return True
    first = entries[0]
    return not (first.get("start_at") and first.get("venue") and first.get("artists"))


# ── dates and places, in code ─────────────────────────────────────────────────


def _posted_date(post: dict) -> date:
    stamp = post.get("timestamp") or ""
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).date()
    except ValueError:
        return datetime.now(UTC).date()


def caption_start(entry: dict, posted: date) -> datetime | None:
    """The caption's start, with the year checked: an announcement is never
    for weeks before its post, so a date that far back is next year's."""
    start = parse_start_at(str(entry.get("start_at") or ""))
    if start is None:
        return None
    start = start.replace(tzinfo=None)
    if (posted - start.date()).days > 7:
        try:
            start = start.replace(year=start.year + 1)
        except ValueError:  # 29 February
            start = start.replace(year=start.year + 1, day=28)
    return start


_MONTH_NAMES = {
    "gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4, "maggio": 5, "giugno": 6,
    "luglio": 7, "agosto": 8, "settembre": 9, "ottobre": 10, "novembre": 11, "dicembre": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "gen": 1, "feb": 2, "mar": 3, "apr": 4, "mag": 5, "giu": 6, "lug": 7, "ago": 8,
    "set": 9, "sett": 9, "ott": 10, "nov": 11, "dic": 12,
    "jan": 1, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "dec": 12,
}  # fmt: skip
_DAY_NUMBER = re.compile(r"(\d{1,2})(?:°|º|st|nd|rd|th)?")


def resolve_claim(claim: str, start: datetime, posted: date) -> datetime | None:
    """The date a claim like "Sabato 21 Novembre" names, decided in code: the
    day, the month and the weekday must agree on one date in a year near the
    post. None when the claim names no weekday or no day, or when no year
    makes them agree (then the doubt stands: the day or the date is wrong).
    The time is the one already read."""
    weekday = claimed_weekday(claim)
    if weekday is None:
        return None
    tokens = norm(claim).replace(",", " ").replace(".", " ").split()
    day = next(
        (
            int(m.group(1))
            for t in tokens
            if (m := _DAY_NUMBER.fullmatch(t)) and 1 <= int(m.group(1)) <= 31
        ),
        None,
    )
    if day is None:
        return None
    month = next((_MONTH_NAMES[t] for t in tokens if t in _MONTH_NAMES), start.month)
    for year in (posted.year, posted.year + 1, posted.year - 1):
        try:
            found = date(year, month, day)
        except ValueError:
            continue
        if found.weekday() == weekday and (found - posted).days >= -7:
            return datetime.combine(found, start.time())
    return None


def poster_start(
    read: flyer_agent.FlyerRead, posted: date
) -> tuple[datetime | None, str | None, float]:
    """The poster's first date resolved in code, its printed form and how
    clearly it was printed; the time is the one labelled start, else the
    first with an hour."""
    dates = [d for d in read.data.get("dates") or [] if isinstance(d, dict)]
    if not dates:
        return None, None, 0.0
    first = dates[0]
    day = flyer_agent.resolve_date(
        first.get("day"), first.get("month"), first.get("year"), posted
    )
    if day is None:
        return None, first.get("printed"), 0.0
    times = [
        t
        for t in read.data.get("times") or []
        if isinstance(t, dict) and t.get("hour") is not None
    ]
    chosen = next(
        (t for t in times if (t.get("label") or "").lower() == "start"),
        times[0] if times else None,
    )
    if chosen:
        start = datetime(
            day.year,
            day.month,
            day.day,
            int(chosen["hour"]) % 24,
            int(chosen.get("minute") or 0),
        )
    else:
        start = datetime(day.year, day.month, day.day)
    return start, first.get("printed"), float(first.get("confidence") or 0.0)


# Words that name a room inside a place, never a place: "SALA 1", "Lab Room",
# "main stage". A bare "club" is a room label on a venue's own page (Ink Club
# calls its hall "club"); "Ink Club" itself carries a proper word and stays.
ROOM_WORDS = frozenset(
    "sala room lab stage palco main hall floor club arena garden giardino cantina "
    "terrazza tent area piano upstairs downstairs cortile loft studio salone "
    "auditorium teatro the la il lo le gli di del della dei degli".split()
)
_SEPARATORS = re.compile(r"^[\s\-–—:|,/•·]+|[\s\-–—:|,/•·]+$")


def split_room(
    venue: str, source_name: str, source_kind: str = "venue"
) -> tuple[str, str | None]:
    """The place and the room inside it, when the text names a room.

    Owner (2026-11-10): a room is neither the venue nor the source; it is shown
    as "Venue - Room" and written as a stage inside the venue. Three readings,
    in code: the venue text starts with the source's own name and goes on
    ("BOLGIA LAB ROOM" -> Bolgia, Lab Room); the text is only room words and
    the source is a place ("SALA 1" -> the source, Sala 1); the text is a
    piece of the source's name ("club" under Ink Club -> Ink Club, no room).
    Anything else is left as read.
    """
    text = venue.strip()
    source = source_name.strip()
    if not text or not source:
        return text, None
    text_norm, source_norm = norm(text), norm(source)
    if not text_norm or not source_norm:
        return text, None
    if text_norm == source_norm:
        return text, None
    if text_norm.startswith(source_norm + " "):
        room = (
            _SEPARATORS.sub("", text[len(source) :])
            if norm(text[: len(source)]) == source_norm
            else None
        )
        if room is None:
            # The source's name spelt differently in the text: cut by words.
            words = text.split()
            room = _SEPARATORS.sub("", " ".join(words[len(source.split()) :]))
        return source, (room.title() if room.isupper() else room) or None
    tokens = re.findall(r"[^\W_]+", text_norm)
    if (
        tokens
        and source_kind == "venue"
        and all(t in ROOM_WORDS or t.isdigit() for t in tokens)
    ):
        if text_norm in source_norm:
            return source, None
        return source, text.title() if text.isupper() else text
    return text, None


# The English core of "music or not"; a city profile adds its languages.
NOT_MUSIC_WORDS = (
    "course workshop lab laboratory seminar talk lecture conference reading "
    "book launch screening film cinema documentary theatre theater comedy "
    "stand-up stand up magic show opera exhibition market swap party meet "
    "tournament tasting christmas lights dinner quiz".split(" ")
)
MUSIC_WORDS = (
    "live concert concerts dj djset jam session band tribute tour music "
    "orchestra choir singer sing lineup line-up techno house jazz rock punk "
    "metal reggae hip-hop rap trap electronic disco".split(" ")
)
# A word that is never live music whatever else the text says (owner,
# 2026-11-10: opera does not count for now; a screening is a screening).
HARD_NOT_MUSIC = frozenset({"opera", "screening", "proiezione", "cinema"})
NOT_MUSIC_GENRES = frozenset(
    "workshop comedy theatre theater opera cinema film magia magic vintage talk course "
    "corso conferenza".split()
)
_WORD = re.compile(r"[^\W_]+")


def _phrases(words: list[str]) -> list[str]:
    return [" ".join(_WORD.findall(norm(w))) for w in words if w.strip()]


def _has(hay: str, phrase: str) -> bool:
    return bool(phrase) and f" {phrase} " in hay


def music_verdict(
    draft: EventDraft, profile: CityProfile, kind: dict[str, Any] | None = None
) -> str | None:
    """Why this is not live music, in a few words; None when it is.

    Code decides from the words the texts hold (the name, the description,
    the genre, the format words, the caption's own kind words): a word that
    says course, screening, talk or market, and no act and no word that says
    music, is not live music; the caption model's "not-music" counts as such
    a word. Opera and screenings are never music here, whatever else is said.
    An event that mixes the two (a swap party with a DJ set) is kept.
    """
    parts = [
        draft.name or "",
        draft.description or "",
        draft.genre or "",
        draft.format or "",
        draft.format_words or "",
        str((kind or {}).get("words") or ""),
    ]
    hay = " " + " ".join(_WORD.findall(norm(" ".join(parts)))) + " "
    hard = [w for w in _phrases(list(HARD_NOT_MUSIC)) if _has(hay, w)]
    if hard or (draft.genre or "").lower() in {"opera"}:
        return "not music: " + ", ".join(hard or ["opera"])
    nots = [
        w for w in _phrases(NOT_MUSIC_WORDS + profile.not_music_words) if _has(hay, w)
    ]
    if (draft.genre or "").lower() in NOT_MUSIC_GENRES:
        nots.append(f"genre {draft.genre}")
    if (draft.format or "") in ("workshop", "theatre"):
        nots.append(f"format {draft.format}")
    said_not = (kind or {}).get("value") == "not-music"
    if not nots and not said_not:
        return None
    music = bool(draft.artists) or any(
        _has(hay, w) for w in _phrases(MUSIC_WORDS + profile.music_words)
    )
    if music:
        return None
    if said_not:
        words = str((kind or {}).get("words") or "").strip()
        nots.append(f"caption: {words}" if words else "caption: not music")
    return "not music: " + ", ".join(dict.fromkeys(nots))


_SLUG = re.compile(r"[^a-z0-9]+")
_DATE_NAME = re.compile(
    r"^(?:(?:luned|marted|mercoled|gioved|venerd|sabat|domenic|lun|mar|mer|gio|ven|sab|dom)\w*\.?\s+)?"
    r"\d{1,2}(?:\s*/\s*\d{1,2})?(?:\s+(?:gennaio|febbraio|marzo|aprile|maggio|giugno|luglio|agosto|"
    r"settembre|ottobre|novembre|dicembre|gen|feb|mar|apr|mag|giu|lug|ago|set|ott|nov|dic)\w*)?"
    r"(?:\s+\d{4})?$",
    re.IGNORECASE,
)


def merge(
    entries: list[dict],
    read: flyer_agent.FlyerRead | None,
    post: dict,
    profile: CityProfile,
    now: datetime,
) -> tuple[EventDraft, dict[str, Any], list[str]] | None:
    """One draft from what the caption and the poster say.

    Returns the draft, the per-field record ({value, confidence, origin}
    plus the doubts and what the poster was) and the doubts; None when
    neither names a date, because an undated post is not an event.
    """
    posted = _posted_date(post)
    fields: dict[str, dict[str, Any]] = {}
    doubts: list[str] = []

    def put(name: str, value: Any, confidence: float, origin: str) -> None:
        if value in (None, "", []):
            return
        fields[name] = {
            "value": value,
            "confidence": round(confidence, 3),
            "origin": origin,
        }

    caption = entries[0] if entries else {}
    plain = unicodedata.normalize("NFKC", post.get("caption") or "")
    for name in (
        "name",
        "artists",
        "venue",
        "address",
        "city",
        "price_min",
        "price_max",
        "price_currency",
        "description",
        "genre",
        "ticket_url",
    ):
        value = (
            ticket_link(caption.get(name))
            if name == "ticket_url"
            else caption.get(name)
        )
        if name == "price_min" and value == 0 and not _FREE.search(plain):
            value = None
        if name == "ticket_url" and value and not written_in(value, plain):
            value = None
        if value not in (None, "", []):
            # Words in a caption are read reliably; the poster's own
            # confidences say how clearly its words are printed.
            put(name, value, CAPTION_CONFIDENCE, "caption")

    # The caption model files a date line as the name now and then ("Sabato 21
    # Novembre" came out as the night's name on the first collect): a date is
    # not a name, the poster's or the acts' will do.
    if "name" in fields and _DATE_NAME.match(str(fields["name"]["value"]).strip()):
        del fields["name"]
    # "@zeroclub.bg" as the venue, when the handle is the source's own, is the
    # source: its name is on the registry row.
    venue_value = str(fields.get("venue", {}).get("value") or "")
    if (
        venue_value.startswith("@")
        and handle_of(venue_value) == (post.get("handle") or "").lower()
        and post.get("source_name")
    ):
        put("venue", post["source_name"], 0.9, "code")

    poster = read if read is not None and read.is_poster else None
    if poster:
        if "name" not in fields and poster.value("event_name"):
            put(
                "name",
                poster.value("event_name"),
                poster.confidence("event_name"),
                "poster",
            )
        poster_artists = poster.artists()
        caption_artists = list(fields.get("artists", {}).get("value") or [])
        known = {norm(a) for a in caption_artists}
        added = [a for a in poster_artists if norm(a) not in known]
        if added:
            confidences = [
                float(a.get("confidence") or 0)
                for a in poster.data.get("artists") or []
                if isinstance(a, dict)
            ]
            put(
                "artists",
                caption_artists + added,
                min([CAPTION_CONFIDENCE, *confidences])
                if caption_artists
                else min(confidences or [0.0]),
                "caption+poster" if caption_artists else "poster",
            )
        for name in ("venue", "address", "city", "ticket_url"):
            value = poster.value(name)
            if name == "ticket_url":
                value = ticket_link(value)
            if name not in fields and value:
                put(name, value, poster.confidence(name), "poster")
        price = poster.data.get("price") or {}
        if (
            "price_min" not in fields
            and isinstance(price, dict)
            and price.get("min") is not None
        ):
            put(
                "price_min", price["min"], float(price.get("confidence") or 0), "poster"
            )
            if price.get("max") is not None:
                put(
                    "price_max",
                    price["max"],
                    float(price.get("confidence") or 0),
                    "poster",
                )
            if price.get("currency"):
                put(
                    "price_currency",
                    price["currency"],
                    float(price.get("confidence") or 0),
                    "poster",
                )
        if "genre" not in fields and poster.data.get("genre_words"):
            word = str(poster.data["genre_words"][0]).lower().strip()
            put("genre", _SLUG.sub("-", word).strip("-"), 0.6, "poster")

    # "Link in bio": the profile's link, fetched by the collect (owner,
    # 2026-11-13), when neither the caption nor the poster wrote one.
    if "ticket_url" not in fields and post.get("bio_link") and link_in_bio(plain):
        put("ticket_url", post["bio_link"], BIO_CONFIDENCE, "bio")

    # The tagged location is structured data, the strongest venue signal a
    # post carries when neither text names one.
    if "venue" not in fields and post.get("location_name"):
        put("venue", post["location_name"], 0.9, "code")
    # A room named as the venue ("BOLGIA LAB ROOM", "SALA 1") becomes the
    # place plus its room (split_room).
    if "venue" in fields and post.get("source_name"):
        place, room = split_room(
            str(fields["venue"]["value"]),
            post["source_name"],
            post.get("source_kind") or "venue",
        )
        if place != fields["venue"]["value"]:
            put("venue", place, max(fields["venue"]["confidence"], 0.9), "code")
        if room and "stage" not in fields:
            put("stage", room, fields["venue"]["confidence"], "code")
    # Towns pass through the comuni list: "Osio Sopra - BG" and "SERIATE (BG)"
    # are the comune, spelled the comune's way.
    city_value = str(fields.get("city", {}).get("value") or "")
    comune = profile.comune_of(city_value) or profile.comune_of(
        str(fields.get("address", {}).get("value") or "")
    )
    if comune:
        put(
            "city",
            comune,
            max(fields.get("city", {}).get("confidence", 0.0), 0.9),
            "code",
        )
    elif "city" not in fields:
        put("city", post.get("town") or profile.name, 0.7, "code")
    if "name" not in fields and fields.get("artists"):
        put("name", ", ".join(fields["artists"]["value"][:3]), 0.7, "code")

    caption_dt = caption_start(caption, posted) if caption else None
    poster_dt, printed, poster_conf = (
        poster_start(poster, posted) if poster else (None, None, 0.0)
    )
    if caption_dt and poster_dt:
        if caption_dt.date() == poster_dt.date():
            has_time = caption_dt.time() != datetime.min.time()
            start = (
                caption_dt
                if has_time or poster_dt.time() == datetime.min.time()
                else poster_dt
            )
            put("start_at", start.isoformat(), 0.95, "caption+poster")
        else:
            put("start_at", caption_dt.isoformat(), 0.3, "caption")
            doubts.append(
                f"the caption says {caption_dt.date().isoformat()}, "
                f"the poster says {poster_dt.date().isoformat()}"
            )
    elif caption_dt:
        put("start_at", caption_dt.isoformat(), CAPTION_CONFIDENCE, "caption")
    elif poster_dt:
        put("start_at", poster_dt.isoformat(), poster_conf, "poster")
    else:
        return None
    claim = caption.get("start_at_claim") or printed
    if claim:
        put("start_at_claim", str(claim), 0.9, fields["start_at"]["origin"])
        # The claim's own weekday, day and month decide the date before any
        # doubt is raised: "Sabato 21 Novembre" is the 21st whatever the model
        # resolved (two of the first queue's three doubts were its slips).
        read_start = parse_start_at(str(fields["start_at"]["value"]))
        if read_start is not None:
            fixed = resolve_claim(str(claim), read_start.replace(tzinfo=None), posted)
            if fixed is not None and fixed.date() != read_start.date():
                put("start_at", fixed.isoformat(), 0.9, "code")

    draft = entry_to_draft({k: v["value"] for k, v in fields.items()})
    if draft is None:
        return None
    _, checks = check_draft(draft, today=now.date())
    for doubt in checks:
        doubts.append(doubt.question if hasattr(doubt, "question") else str(doubt))
        if fields.get("start_at"):
            fields["start_at"]["confidence"] = min(
                fields["start_at"]["confidence"], 0.4
            )
    record = {
        **fields,
        "doubts": doubts,
        "kind": {
            "value": caption.get("kind"),
            "words": caption.get("kind_words"),
            "origin": "caption",
        }
        if caption.get("kind")
        else None,
        "poster": {
            "read": read is not None,
            "is_poster": bool(poster),
            "refused": bool(read and read.refused),
        },
        "versions": {
            "caption": CAPTION_PROMPT_VERSION,
            "flyer": flyer_agent.PROMPT_VERSION if read else None,
        },
    }
    return draft, record, doubts


def confidence(
    record: dict[str, Any], dedup: dict, doubts: list[str], source_rate: float | None
) -> float:
    """One number for the owner and the trusted gate: the weakest required
    field, cut by a doubt, a near match, and the source's record so far."""
    value = min(float((record.get(f) or {}).get("confidence") or 0.0) for f in REQUIRED)
    if doubts:
        value = min(value, 0.4)
    if dedup.get("status") == "similar":
        value *= 0.7
    if source_rate is not None:
        value *= 0.5 + 0.5 * source_rate
    return round(value, 3)


# ── the stage ─────────────────────────────────────────────────────────────────


def approval_rates(source_ids: list[str]) -> dict[str, float]:
    """approved / (approved + rejected) per source, once it has enough reviews."""
    if not source_ids:
        return {}
    rows = store.get(
        TABLE,
        {
            "source_id": f"in.({','.join(source_ids)})",
            "status": "in.(approved,rejected)",
            # The owner's decisions only: a reject by code (not music) is not
            # a verdict on the source's reliability.
            "reviewed_by": "not.is.null",
            "select": "source_id,status",
            "limit": "5000",
        },
    )
    counts: dict[str, list[int]] = {}
    for row in rows:
        pair = counts.setdefault(row["source_id"], [0, 0])
        pair[0 if row["status"] == "approved" else 1] += 1
    return {
        s: a / (a + r) for s, (a, r) in counts.items() if a + r >= RATE_MIN_REVIEWED
    }


def _key(draft: EventDraft, start: datetime) -> tuple[str, str, str]:
    """The sweep's intra-run key: the night by name, day and city."""
    return (
        norm(draft.name or (draft.artists[0] if draft.artists else "")),
        start.date().isoformat(),
        norm(draft.city or ""),
    )


def pending_keys(city_profile: str) -> set[tuple[str, str, str]]:
    """The nights already waiting in the queue, so a flyer and a web agenda
    that announce the same one make one item, not two (the graph probe only
    knows what was approved)."""
    rows = store.get(
        TABLE,
        {
            "city_profile": f"eq.{city_profile}",
            "status": "eq.pending",
            "select": "draft",
            "limit": "2000",
        },
    )
    keys = set()
    for row in rows:
        try:
            draft = EventDraft.model_validate(row.get("draft") or {})
            start = parse_start_at(draft.start_at or "")
        except Exception:  # noqa: BLE001 - one odd row is not a lost run
            continue
        if start is not None:
            keys.add(_key(draft, start))
    return keys


def _dedup(draft: EventDraft, seen: set[tuple[str, str, str]], start: datetime) -> dict:
    key = _key(draft, start)
    if key in seen:
        return {
            "status": "exists",
            "matched_uid": None,
            "matched_name": "already queued",
            "similarity": None,
        }
    seen.add(key)
    verdict: dict[str, Any] = {
        "status": "new",
        "matched_uid": None,
        "matched_name": None,
        "similarity": None,
    }
    try:
        if exact := graph.probe_duplicate(draft):
            verdict.update(
                status="exists", matched_uid=exact.uid, matched_name=exact.name
            )
        elif near := graph.similar_event(draft):
            verdict.update(
                status="similar",
                matched_uid=near.uid,
                matched_name=near.name,
                similarity=near.score,
            )
    except Exception as e:  # noqa: BLE001 - dedup is advisory in a dry run
        logger.warning(f"dedup probe failed for {key}: {e}")
    return verdict


def enqueue(
    profile: CityProfile,
    draft: EventDraft,
    record: dict[str, Any],
    doubts: list[str],
    *,
    meta: dict[str, Any],
    source: dict,
    rate: float | None,
    seen: set[tuple[str, str, str]],
    counts: dict[str, int],
    job_id: str | None,
    now: datetime,
) -> str | None:
    """One resolved draft into the queue: the past dropped, the dedup rings,
    the confidence, the trusted gate; the row's status, None for no row.
    Shared by the flyer stage and the web agendas (`meta` is what differs:
    platform, post id, url, image, text)."""
    start = parse_start_at(draft.start_at or "")
    if start is None:
        counts["undated"] += 1
        return None
    if start.replace(tzinfo=None) < now.replace(tzinfo=None):
        counts["skipped_past"] += 1
        return None
    # Not live music: kept as a rejected row with the reason, by code, so the
    # owner sees what was turned away and the evaluation counts it.
    reason = music_verdict(draft, profile, record.get("kind"))
    if reason:
        store.insert(
            TABLE,
            {
                "city_profile": profile.id,
                "run_id": job_id,
                **meta,
                "extraction": {
                    **record,
                    "not_music": {"reason": reason, "origin": "code"},
                },
                "draft": draft.model_dump(exclude_none=True),
                "missing": missing_required(draft, "admin_search"),
                "dedup": {
                    "status": "new",
                    "matched_uid": None,
                    "matched_name": None,
                    "similarity": None,
                },
                "confidence": 0.0,
                "status": "rejected",
                "reject_reason": "not_music",
                "reviewed_at": now.isoformat(),
            },
        )
        counts["not_music"] = counts.get("not_music", 0) + 1
        return "rejected"
    dedup = _dedup(draft, seen, start.replace(tzinfo=None))
    missing = missing_required(draft, "admin_search")
    score = confidence(record, dedup, doubts, rate)
    status = "duplicate" if dedup["status"] == "exists" else "pending"
    row: dict[str, Any] = {
        "city_profile": profile.id,
        "run_id": job_id,
        **meta,
        "extraction": record,
        "draft": draft.model_dump(exclude_none=True),
        "missing": missing,
        "dedup": dedup,
        "confidence": score,
        "status": status,
    }
    if (
        status == "pending"
        and source.get("trusted")
        and not missing
        and dedup["status"] == "new"
        and score >= settings.trusted_confidence
    ):
        outcome = graph.write_event(draft, meta.get("source_url") or "")
        if outcome.status == "created":
            row.update(
                status="approved", written_uid=outcome.uid, reviewed_at=now.isoformat()
            )
            counts["written"] += 1
            logger.info(
                f"trusted {source.get('name')}: wrote {draft.name} ({outcome.uid})"
            )
        elif outcome.status == "duplicate":
            row["status"] = "duplicate"
            row["dedup"] = {**dedup, "status": "exists", "matched_uid": outcome.uid}
    store.insert(TABLE, row)
    counts["items"] += 1
    if row["status"] == "pending":
        counts["pending"] += 1
    elif row["status"] == "duplicate":
        counts["duplicates"] += 1
    return str(row["status"])


# One post that cannot be read is left for the next run; this many in a row is
# an outage (an expired key, Supabase down), and the job fails.
MAX_FAILED_IN_A_ROW = 3
SEEN_TABLE = "seen_posts"  # collect.TABLE; collect imports this module


def mark_seen(post: dict, job_id: str | None) -> None:
    """The next collect skips this post: called once it has been read."""
    store.upsert(
        SEEN_TABLE,
        [
            {
                "source_id": post.get("source_id"),
                "platform": "instagram",
                "post_id": post.get("shortcode"),
                "posted_at": post.get("timestamp"),
                "run_id": job_id,
            }
        ],
    )


def extract_posts(
    profile: CityProfile,
    posts: list[dict],
    sources: dict[str, dict],
    *,
    job_id: str | None = None,
    now: datetime | None = None,
) -> dict:
    """Every collected post into review items; the stage's summary.

    A post is seen once it has been read, not once it is collected: on
    2026-12-25 a key had expired, and 722 posts marked by the collector were
    never read. Oldest first, because the next collect asks only for posts
    newer than the last one seen: what a stopped run leaves is then newer.
    """
    now = now or datetime.now()
    counts = {
        "posts": len(posts),
        "items": 0,
        "pending": 0,
        "duplicates": 0,
        "written": 0,
        "undated": 0,
        "skipped_past": 0,
        "not_music": 0,
        "flyers_read": 0,
        "captions_read": 0,
        "unread": 0,
    }
    posts = sorted(posts, key=lambda p: p.get("timestamp") or "")
    rates = approval_rates(
        sorted({p["source_id"] for p in posts if p.get("source_id")})
    )
    seen = pending_keys(profile.id)
    request = {"posts": len(posts), "job_id": job_id, "flyer_read": settings.flyer_read}
    with (
        Run(profile.id, "extract", "caption_read", "openai", request) as caption_run,
        Run(profile.id, "extract", "flyer_read", "anthropic", request) as flyer_run,
    ):
        caption_run.result = flyer_run.result = counts

        def read_post(post: dict) -> bool:
            """One post into the queue; False when it could not be read."""
            entries = read_caption(post, caption_run)
            if caption_run.stopped:
                return False
            if post.get("caption"):
                counts["captions_read"] += 1
            read = None
            if settings.flyer_read == "always" or needs_poster(entries):
                read = read_poster(post, flyer_run)
                if read is not None:
                    counts["flyers_read"] += 1
                elif not entries and post.get("images"):
                    # The caption says nothing and the poster was not read.
                    return False
            merged = merge(entries, read, post, profile, now)
            if merged is None:
                counts["undated"] += 1
                return True
            draft, record, doubts = merged
            enqueue(
                profile,
                draft,
                record,
                doubts,
                meta={
                    "source_id": post.get("source_id"),
                    "platform": "instagram",
                    "post_id": post.get("shortcode"),
                    "source_url": post.get("url"),
                    "image_sha256": (post.get("images") or [{}])[0].get("sha256"),
                    "raw_text": post.get("caption"),
                },
                source=sources.get(post.get("source_id") or "") or {},
                rate=rates.get(post.get("source_id") or ""),
                seen=seen,
                counts=counts,
                job_id=job_id,
                now=now,
            )
            return True

        failed_in_a_row = 0
        for index, post in enumerate(posts):
            try:
                if read_post(post):
                    mark_seen(post, job_id)
                else:
                    counts["unread"] += 1
                failed_in_a_row = 0
            except Exception as e:  # noqa: BLE001 - one bad post is not a lost run
                counts["unread"] += 1
                failed_in_a_row += 1
                if failed_in_a_row in (MAX_FAILED_IN_A_ROW, len(posts)):
                    raise
                logger.warning(f"{post.get('url')}: not read, left for later: {e}")
            if caption_run.stopped:  # no budget: the rest waits for the next run
                counts["unread"] += len(posts) - index - 1
                break
        caption_run.found(
            results=counts["captions_read"],
            candidates=counts["items"],
            duplicates=counts["duplicates"],
        )
        flyer_run.found(results=counts["flyers_read"])
    return {**counts, "budget": [caption_run.line(), flyer_run.line()]}


# ── reading the queue again ──────────────────────────────────────────────────

PRICE_FIELDS = ("price_min", "price_max", "price_currency")
# Instagram's bold and italic "fonts": the Mathematical Alphanumeric Symbols
# block. NFKC also folds "…" into "...", which changes nothing a model reads.
_FANCY = re.compile("[\U0001d400-\U0001d7ff]")


def _rules_only(
    old: dict, old_record: dict, new: dict, new_record: dict, caption: str
) -> tuple[dict, dict]:
    """The first read with only the rules of 2026-11-13 applied: no "free" the
    caption never said, no caption link to a site it never wrote, and the new
    read's description, price and ticket link where the first had none."""
    draft, record = dict(old), dict(old_record)
    # Bold letters the first read copied ("SABATO SUPER 𝗔𝗙𝗥𝗢 𝗡𝗜𝗚𝗛𝗧") in plain ones.
    for name, value in old.items():
        if isinstance(value, str) and _FANCY.search(value):
            draft[name] = unicodedata.normalize("NFKC", value)
        elif isinstance(value, list):
            draft[name] = [
                unicodedata.normalize("NFKC", v)
                if isinstance(v, str) and _FANCY.search(v)
                else v
                for v in value
            ]

    def drop(*names: str) -> None:
        for name in names:
            draft.pop(name, None)
            record.pop(name, None)

    def take(*names: str) -> None:
        for name in names:
            if name in new:
                draft[name] = new[name]
            if name in new_record:
                record[name] = new_record[name]

    if draft.get("price_min") == 0 and not _FREE.search(caption):
        drop(*PRICE_FIELDS)
    link = draft.get("ticket_url")
    origin = (record.get("ticket_url") or {}).get("origin")
    if link and origin == "caption" and not written_in(link, caption):
        drop("ticket_url")
    if draft.get("price_min") is None and new.get("price_min") is not None:
        take(*PRICE_FIELDS)
    for name in ("description", "ticket_url"):
        if not draft.get(name) and new.get(name):
            take(name)
    return draft, record


def _any_of(ids: list[str]) -> str:
    return "in.(" + ",".join(f'"{i}"' for i in ids) + ")"


def reread_queue(
    city_id: str, *, write: bool = False, now: datetime | None = None
) -> dict:
    """The open Instagram items read again with today's rules (owner,
    2026-11-13): the caption by the model, the poster from the read stored on
    its image row (no new Claude call), the bio link for "link in bio".

    Only the rules change the first read (`_rules_only`): read again, the same
    caption drifts. Status, dedup and confidence stay: an item's own key is in
    the queue, so a fresh dedup would match itself, approving probes the graph
    again anyway, and the required fields do not move. With
    `write`, each changed item is patched and keeps the draft it replaces under
    extraction.previous; without, nothing is written. Either way the summary
    lists every change, field by field.
    """
    profile = load_profile(city_id)
    now = now or datetime.now()
    items = store.get(
        TABLE,
        {
            "city_profile": f"eq.{profile.id}",
            "platform": "eq.instagram",
            "status": "in.(pending,duplicate)",
            "select": "id,source_id,post_id,source_url,raw_text,draft,extraction,dedup,created_at",
            "limit": "1000",
        },
    )
    post_ids = sorted({i["post_id"] for i in items if i.get("post_id")})
    images: dict[str, list[dict]] = {}
    posted: dict[str, str] = {}
    for k in range(0, len(post_ids), 100):
        chunk = _any_of(post_ids[k : k + 100])
        for row in store.get(
            dataset.TABLE,
            {
                "post_id": chunk,
                "select": "post_id,sha256,path,media_type,posted_at,location_name,extraction",
                "order": "path.asc",
            },
        ):
            images.setdefault(row["post_id"], []).append(row)
        for row in store.get(
            SEEN_TABLE, {"post_id": chunk, "select": "post_id,posted_at"}
        ):
            posted[row["post_id"]] = row.get("posted_at") or ""

    sources = {r["domain"]: r for r in registry.rows(profile.id)}
    posts: list[tuple[dict, dict]] = []
    for item in items:
        source = sources.get(item.get("source_id") or "") or {}
        rows = images.get(item.get("post_id") or "", [])
        first = rows[0] if rows else {}
        posts.append(
            (
                item,
                {
                    "source_id": item.get("source_id"),
                    "source_name": source.get("name") or "",
                    "source_kind": source.get("kind") or "venue",
                    "town": source.get("town") or "",
                    "handle": registry.instagram_handle(source) if source else "",
                    "shortcode": item.get("post_id"),
                    "url": item.get("source_url"),
                    "caption": item.get("raw_text") or "",
                    "timestamp": first.get("posted_at")
                    or posted.get(item.get("post_id") or "")
                    or item.get("created_at")
                    or "",
                    "location_name": first.get("location_name") or "",
                    "images": [
                        {
                            "sha256": r["sha256"],
                            "path": r["path"],
                            "media_type": r["media_type"],
                        }
                        for r in rows
                    ],
                },
            )
        )

    counts = {
        "items": len(items),
        "changed": 0,
        "same": 0,
        "undated": 0,
        "bio_links": 0,
    }
    fields: dict[str, int] = {}
    changes: list[dict] = []
    request = {"items": len(items), "write": write}
    with (
        Run(profile.id, "extract", "caption_reread", "openai", request) as caption_run,
        Run(
            profile.id,
            "extract",
            "bio_links",
            "apify",
            request,
            counter_usd=providers.apify_usd_this_month(),
        ) as bio_run,
    ):
        handles = sorted(
            {p["handle"] for _, p in posts if p["handle"] and link_in_bio(p["caption"])}
        )
        links: dict[str, str] = {}
        estimate = round(len(handles) * providers.APIFY_USD_PER_PROFILE, 4)
        if handles and bio_run.try_charge(units=0, usd=estimate):
            try:
                links, accounting = providers.instagram_bio_links(handles)
                bio_run.spend(
                    units=accounting["profiles"], usd=accounting["usd"] - estimate
                )
            except providers.ProviderError as e:
                logger.warning(f"reread {profile.id}: bio links not read: {e}")
        counts["bio_links"] = len(links)
        for item, post in posts:
            post["bio_link"] = links.get(post["handle"])
            entries = read_caption(post, caption_run)
            stored = next(
                (
                    r["extraction"]
                    for r in images.get(post["shortcode"] or "", [])
                    if r.get("extraction")
                ),
                None,
            )
            read = flyer_agent.FlyerRead(data=stored) if stored else None
            merged = merge(entries, read, post, profile, now)
            if merged is None:
                counts["undated"] += 1
                continue
            draft, record, _ = merged
            old = item.get("draft") or {}
            # A caption read again drifts (names reworded, a time moved, an
            # act lost, in the dry runs of 2026-11-13), even one the first read
            # saw in bold letters: only the rules apply to the first read.
            new, kept = _rules_only(
                old,
                item.get("extraction") or {},
                draft.model_dump(exclude_none=True),
                record,
                post["caption"],
            )
            diff = [f for f in sorted(set(old) | set(new)) if old.get(f) != new.get(f)]
            if not diff:
                counts["same"] += 1
                continue
            counts["changed"] += 1
            for f in diff:
                fields[f] = fields.get(f, 0) + 1
                changes.append(
                    {"id": item["id"], "field": f, "old": old.get(f), "new": new.get(f)}
                )
            if write:
                store.patch(
                    TABLE,
                    {"id": f"eq.{item['id']}"},
                    {
                        "draft": new,
                        "extraction": {
                            **kept,
                            "previous": {
                                "draft": old,
                                "prompt": (item.get("extraction") or {}).get("prompt"),
                            },
                        },
                    },
                )
        caption_run.found(results=len(posts), candidates=counts["changed"])
        bio_run.found(results=counts["bio_links"])
    return {
        **counts,
        "fields": fields,
        "changes": changes,
        "budget": [caption_run.line(), bio_run.line()],
    }
