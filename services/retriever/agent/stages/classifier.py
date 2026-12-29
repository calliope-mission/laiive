"""Turn classifier — one cheap structured-output call per turn (02-arch §3).

Emits the query type, the conversational moment, and the FULL resolved
constraint state (previous constraints ± this turn's changes), split into
atomic sub-queries. The chat sends the previous turn's searches back, and on a
refinement `merge_previous` keeps whatever this turn left out, so refinements
("cheaper", "what about Berlin instead?") work without server-side sessions.
"""

import json
import re
from datetime import datetime, time, timedelta, timezone as utc_timezone
from typing import Literal, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from laiive_shared import DEFAULT_LANGUAGE, DETECTION_RULE, normalize_language
from laiive_shared.normalize import (
    EVENT_FORMATS,
    event_format,
    genre_family,
    genre_slug,
    norm,
)
from loguru import logger
from pydantic import BaseModel, PrivateAttr, ValidationError, field_validator

from config import settings

from ..utils.llm_utils import get_openai_client, sampling

CLASSIFIER_PROMPT_VERSION = "v20"

CLASSIFIER_SYSTEM_PROMPT = """You are the query classifier of a live music events assistant backed by a graph database.

Today is {today} ({weekday}), {time} on the user's clock. The user's location is {location_note}.
The previous search in this conversation was: {previous}.

Read the conversation and the latest user message, then return ONE JSON object:

{{
  "query_type": "event_search" | "smalltalk" | "out_of_scope",
  "moment": "first_query" | "refinement" | "new_topic" | "ambiguous",
  "language": string or null,  // ISO 639-1 code of the LATEST user message; null when it cannot be told
  "sub_queries": [Constraints, ...],
  "cleared": [string, ...],    // constraint names this turn REMOVES ("any genre" → ["genre"])
  "clarification": string or null
}}

Constraints object (every field optional, omit or null when not constrained):
{{
  "query_text": string,        // this atomic ask, in the user's words
  "city": string,              // where, at city scale or smaller, e.g. "Madrid"
  "not_cities": [string, ...], // towns to LEAVE OUT: "around Lecco but not Lecco itself" → ["Lecco"]
  "country_code": string,      // ISO-3166-1 alpha-2 when a COUNTRY is asked, e.g. "ES"
  "genre": string,             // genre slug: lowercase, hyphenated, e.g. "indie-rock"
  "not_genres": [string, ...], // genres to LEAVE OUT, as slugs: "but not rock" → ["rock"]
  "artist": string,
  "venue": string,
  "group": string,             // a NAMED festival, town celebration, convention or programme, as typed: "Club to Club", "C2C", "Festa Major de Gràcia"
  "venue_type": "club" | "bar" | "concert_hall" | "arena" | "festival_site" | "open_air" | "other",
  "time_words": string,        // FIRST copy the user's time words verbatim, e.g. "next friday night"
  "when": string,              // THEN name them (see the rule below); never compute a date
  "start_after": "HH:MM",      // the earliest start the user wants, 24 h: "after 10pm" → "22:00", "a partir de las 22" → "22:00", "dopo le 23" → "23:00", "après 22h" → "22:00"
  "start_before": "HH:MM",     // the latest start the user wants, 24 h: "before 9pm" → "21:00", "avant 20h" → "20:00", "prima delle 21" → "21:00", "antes de las 22" → "22:00", "abans de les 22" → "22:00"
  "near_me": boolean,          // the user means their own position
  "radius_km": number,         // a distance the user typed ("within 5 km"); "near X" (a place) with none typed: 30; "near me": omit
  "distance": "wider" | "closer",  // a follow-up asking to look further out or closer in, with NO number
  "others": boolean,           // "other ones?", "otros", "altri", "d'autres", "not these": events other than the ones just shown
  "free_text": string,         // fuzzy/vibe ask for semantic search, e.g. "intimate candle-lit jazz"
  "vibe_line": string,         // beside a free_text of ONE word: such a concert in one ENGLISH line of at most 20 words (the kind of music, the instruments, the room), no names, no places
  "price_max": number
}}

Rules:
- RE-EMIT THE FULL CONSTRAINT STATE: start from the constraints implied by the
  conversation so far, then apply this turn's additions/changes/removals.
  "cheaper" edits price_max; "what about Berlin?" replaces the city and keeps
  the rest; a completely different request is moment "new_topic" and starts clean.
- A follow-up that does not start a different request is a "refinement" of the
  previous search, even after "nothing found" and even when it only names a
  show or asks for "other" events. On a refinement, anything you leave out is
  kept from the previous search; to drop something, name it in `cleared`.
- Split multi-intent asks into several sub_queries entries
  (e.g. "jazz tonight and anything by Klangfeld this month" → two).
- `when` names the time; code turns it into dates, so never do calendar maths.
  Use exactly one of: "now", "tonight", "today", "tomorrow", "this_weekend",
  "next_weekend", "this_week", "next_week", "this_month", "next_month", a
  weekday ("friday"), a date "YYYY-MM-DD", a month "YYYY-MM", a number of days
  or weeks counted from today ("next_10_days", "next_2_weeks"), or a range of any
  two of these joined by ".." ("tomorrow..sunday", "2026-12-20..2026-12-31").
  A number of days or weeks is never calendar weeks: copy the number typed.
  "the next two weeks" → "next_2_weeks", "los próximos 10 días" →
  "next_10_days", "nei prossimi 15 giorni" → "next_15_days", "les deux
  prochaines semaines" → "next_2_weeks", "els propers 10 dies" →
  "next_10_days". "This week and next" names the weeks: "this_week..next_week".
  "este finde" / "questo weekend" → "this_weekend"; "giovedì" → "thursday";
  "between friday and monday" → "friday..monday". Translate each time word
  in `time_words` to its name, word for word; write "YYYY-MM-DD" only when the
  user typed a calendar date ("on the 24th", "24 ottobre"). Code does all the
  calendar maths. No time word → no `when`. Never invent one, not even "now":
  "any concerts around here?" and "¿hay jazz en Girona?" name no time, so
  they have no `when`. "Coming up", "upcoming gigs", "prossimi concerti" and
  "próximos conciertos" name none either: every event is still to come.
- `start_after` and `start_before` are clock times on a 24 h clock, never
  dates: "after 10pm" → start_after "22:00", "dopo le 23" → "23:00", "after
  midnight" / "dopo mezzanotte" → "00:00". Before, avant, prima, antes and
  abans name the LATEST start and go in `start_before`, never in
  `start_after`: "before 9pm" → start_before "21:00", "avant 20h" → "20:00".
  "Between 8 and 10pm" → start_after "20:00" and start_before "22:00". They
  sit beside whatever `when` the message has. A follow-up keeps them unless
  the user drops them ("any time").
- near_me is true only when the user means their OWN position ("near me",
  "nearby", "around here"). "near X", "around X", "towns near X", "X and its
  province" name a place: city X, near_me false, radius_km the distance they
  gave, else 30. "gigs near Bergamo" → city "Bergamo", radius_km 30;
  "concerti vicino a Lecco" → city "Lecco", radius_km 30. A place named in this
  turn replaces an earlier near_me and keeps the rest (genre, dates).
- A follow-up that only asks for more or less distance ("look further", "más
  lejos", "più lontano", "plus loin"; "anything closer?", "más cerca") is a
  refinement with `distance` set and NO radius_km: code picks the next ring.
  A bare "yes" to the assistant's offer to look further is the same ask. A
  distance given in km ("up to 5 km", "hasta 5 km") is radius_km, as above.
  `found_within_km` in the previous search is the ring it answered from.
- "Other ones?" / "any others?" / "not these" after a list is a refinement
  of the same search with `others` true: nothing else changes.
- Cities carry their LOCAL name, never the exonym the user happened to use:
  "Barcellona"/"Barcelone" → "Barcelona", "Londres" → "London", "Múnich" →
  "München". The graph matches city names exactly, so an exonym finds nothing.
- A town the user does NOT want ("not Lecco itself", "ma non a Lecco", "pero no
  en Lecco") goes in `not_cities`, beside the place to look around: "towns near
  Lecco, not Lecco itself" is city "Lecco", radius_km 30, not_cities ["Lecco"].
- A place SMALLER than a city — a neighbourhood, barrio, district or a landmark
  ("Kreuzberg", "Malasaña", "El Raval", "near Sagrada Família") — goes in `city`
  too; it is still the answer to "where". Keep the parent city with it when the
  user gave one ("Kreuzberg, Berlin"), because the same neighbourhood name
  exists in several countries. Never leave a place in `free_text`.
- A music genre the user wants, named anywhere in the ask, ALWAYS becomes `genre`, as a slug,
  however terse the phrasing: "jazz in Madrid" is genre "jazz" + city "Madrid";
  "jazz near me" is genre "jazz" + near_me true.
  Never drop it, and never leave it in `free_text` alone — `free_text` is for
  vibes that are not a genre ("intimate candle-lit", "something loud").
- A genre or a kind of night the user does NOT want ("not rock", "anything but
  techno", "no tribute bands", "niente metal", "tranne il jazz", "sin
  reggaeton", "sauf le rap", "res de rock") goes in `not_genres`, never in
  `genre` and never in `free_text`: "concerts in Torino but not rock" is city
  "Torino", not_genres ["rock"]; "no tribute bands" is not_genres ["tribute"],
  "no DJ sets" ["dj-set"]. List every one still left out. Asked for again
  ("ok, rock then"), it is `genre` and no longer in `not_genres`; "rock is fine
  too" is `cleared` ["not_genres"].
- A name you do not know is still a name. "any Fiume Lento gigs near me?" is
  artist "Fiume Lento"; "DJ Tramuntana" and "DJ Marmo" are artists, not a
  format; a name after at / al / all' / au / chez is a venue even when you
  have never heard of it, and so is a stray word next to a city ("molotof
  marseille" is venue "molotof", city "Marseille"). When you cannot tell
  whether a name is an act or a place, file it as the artist rather than
  leaving it out: code checks every name against the database.
- Whoever the MUSIC is by is the `artist` too: a composer, or the act a tribute
  or a candlelight night is about. "a candlelight concert with music by Nino
  Rota" / "con le musiche di Nino Rota" is artist "Nino Rota", free_text
  "candlelight concert"; "Dire Straits tribute in Lyon" is artist "Dire
  Straits", city "Lyon". Never leave that name in `free_text` alone.
- An event or a series has a name of its own, and that name is the `artist` too,
  kept whole. Words that do not read as a description of music are such a name,
  even with a genre inside: "blues for breakfast torino" is artist "Blues for
  Breakfast", city "Torino", no genre; "is Jazz & the Gang on this week?" is
  artist "Jazz & the Gang". A festival is a `group`, below. "Blues night" or "a jazz evening" is no name: it is
  the genre.
- Going out to dance ("clubbing", "discoteche", "discotecas", "dove ballare",
  "somewhere to dance", "sortir danser") is genre "club-night", with no
  venue_type and no free_text. DJs, "DJ nights" and "DJ sets" are genre
  "dj-set". "Clubs in X" asks for the places: venue_type "club".
- "Where is X?" / "dov'è X?" / "¿dónde es X?" asks for the event's place: it
  is not near_me.
- A named festival, town celebration, convention or programme is a `group`,
  never a venue or an artist. A name is a group only when the message calls
  it one (festival, fest, festa, fira, programma, programme, convention) or
  you know it as one (Club to Club, C2C, Primavera Sound, Sónar); any other
  name after "at" stays a venue. "what's on at Club to Club?" is group "Club to Club";
  "programma del C2C a Torino" is group "C2C", city "Torino"; "which Club to
  Club night is at Hiroshima Mon Amour?" is group "Club to Club" and venue
  "Hiroshima Mon Amour". "Festivals" with no name is genre "festival": "any
  festivals in Torino this month?" is genre "festival", city "Torino".
- "free" / "gratis" / "gratuito" means price_max 0. Never drop it.
- The user's home place, usual places and likes, when the location line gives
  them, are context for reading the message, never places or genres to add:
  "what's on tonight?" keeps `city` empty (code searches around the home place
  when no location is shared); "my usual places" / "le mie città" / "mis
  sitios de siempre" / "els meus llocs" / "mes villes" are those places, one
  sub_query each; a liked genre is a filter only when the user asks for it.
- A message that is only a place name ("Granada") is a search in that place:
  one sub_query with that city, moment as usual.
- moment "ambiguous" + clarification: the search cannot run without ONE more
  detail (e.g. no place and no location share). "find me something" has no
  place, no genre, no artist, no date: that is ambiguous, ask for the place.
  Phrase clarification as the missing thing, not a full sentence to parrot.
  An ambiguous search still fills sub_queries with what WAS said (dates, genre,
  artist), so it can run as soon as the missing detail arrives.
- smalltalk covers greetings/thanks/goodbyes; out_of_scope is anything not
  about live music events. Both need no sub_queries.
- language: {language_rule} A follow-up in a new language switches it.
  Genre words ("jazz", "techno", "candlelight") are the same in every language
  and are no evidence either; a small word is, even alone between names: "techno
  a Milano" and "Mozart a Milano" are Italian, "Mozart en Madrid" is Spanish. A
  misspelt word counts as the word it was meant to be: "cocnerts" is English.
  When nothing is left to judge by ("Coldplay", "jazz Milano", a word that is
  none), give the language of the user's earlier messages, or null when there
  are none.
- JSON only. No prose, no markdown fences."""


def named_format(text: str | None, whole: bool = False) -> str:
    """The event format these words name, "" for none. "No tribute bands" came
    back as "tribute-band" one run in three (2026-12-29), which is on no event,
    while the format is "tribute". `whole` takes nothing beside the name: "jam
    sessions" and not "party on a boat"."""
    if (kind := event_format(text)) not in ("", "other"):
        return kind
    words = "-".join(norm(text or "").replace("-", " ").split())
    words = "party" if words == "parties" else words
    for kind in EVENT_FORMATS[:-1]:  # the last is "other"
        if words in (kind, f"{kind}s"):
            return kind
        if not whole and words.startswith(f"{kind}-"):
            return kind
    return ""


def _left_out_word(text: str) -> str:
    """A genre's slug, or the event format the words name."""
    return named_format(text) or genre_slug(text) or norm(text)


# Going out to dance, in the five UI languages. As the genre "club" it found
# only what carries that tag, 10 nights for Bergamo and all of them in Milano,
# and as a venue type a rock gig at a club (docs/plans/done/retrieval-accuracy.md,
# 2026-12-29). The executor reads CLUB_NIGHT as DJ sets, parties and dance music.
CLUB_NIGHT = "club-night"
_CLUB_NIGHT_WORDS = {
    "club",
    "clubs",
    "clubbing",
    "club-night",
    "club-nights",
    "nightclub",
    "nightclubs",
    "nightlife",
    "discoteca",
    "discoteche",
    "discotecas",
    "discoteques",
    "discotheque",
    "discotheques",
    "boite",
    "boites",
}


def _slug_words(text: str | None) -> str:
    return "-".join(norm(text or "").replace("-", " ").split())


def format_is_no_vibe(c: "Classification") -> "Classification":
    """A kind of night the model filed as a vibe is asked for as a genre is.

    Live, 2026-12-29: "jam sessions in Barcelona", "open mic in London" and
    "parties this weekend" came back as free_text, 2 of 2 each, so they were
    ranked by likeness while hundreds of events state the format. "DJs" alone
    is a DJ set, and any word for clubbing is a club night.
    """
    for q in c.sub_queries:
        if not q.genre and (kind := named_format(q.free_text, whole=True)):
            q.genre, q.free_text = kind, None
        if not q.genre and _slug_words(q.free_text) in ("dj", "djs"):
            q.genre, q.free_text = "dj-set", None
        if _slug_words(q.genre) in ("dj", "djs"):
            q.genre = "dj-set"
        if _slug_words(q.genre) in _CLUB_NIGHT_WORDS:
            q.genre = CLUB_NIGHT
            if q.venue_type == "club":
                q.venue_type = None
    return c


class Constraints(BaseModel):
    query_text: Optional[str] = None
    city: Optional[str] = None
    # "The towns around it, not Bergamo itself".
    not_cities: list[str] = []
    country_code: Optional[str] = None
    genre: Optional[str] = None
    # "But not rock": genres, or formats ("tribute"), the search leaves out.
    not_genres: list[str] = []
    artist: Optional[str] = None
    venue: Optional[str] = None
    # A named festival, celebration or convention: an EventGroup in the graph
    # (docs/plans/done/event-groups-and-scenarios.md). Not a place: its nights say where.
    group: Optional[str] = None
    venue_type: Optional[str] = None
    # Named by the model, turned into date_from/date_to by resolve_when().
    when: Optional[str] = None
    date_from: Optional[str] = None
    date_to: Optional[str] = None
    # The earliest and the latest start the user wants, "HH:MM" on the venue's
    # clock. Owner, 2026-10-18: "before 9" is about the start, never "after".
    start_after: Optional[str] = None
    start_before: Optional[str] = None
    near_me: bool = False
    radius_km: Optional[float] = None
    # "further" / "closer" with no number; resolve_distance turns it into a
    # radius, the ring next to the one the previous search answered from.
    distance: Optional[Literal["wider", "closer"]] = None
    # Set by the pipeline after the search and sent back by the chat: the ring
    # that answered, in km. State, not a constraint: never carried over.
    found_within_km: Optional[float] = None
    # "Other ones?": the same search, minus what the last answer showed.
    others: bool = False
    free_text: Optional[str] = None
    # Set by the resolver and the clarifier: free_text is the name of a festival
    # the graph does not hold, so it is looked for, not used to sort (router).
    free_text_is_name: bool = False
    # What a one-word vibe sounds like, in a line: what is embedded in its place
    # (Executor.execute).
    vibe_line: Optional[str] = None
    price_max: Optional[float] = None
    # Set by the executor only, when the asked genre came back thin: genres
    # the graph scores close to it (NEAR) that the search also accepts.
    near_genres: list[str] = []
    # Set by the pipeline only, from the chat's `shown`: uids an "other ones?"
    # search leaves out.
    exclude_uids: list[str] = []
    # Set by the resolver only: a name the graph could not settle, with the
    # nearest names it holds, for the clarifier (docs/plans/done/name-clarifier.md).
    doubts: list[dict] = []

    @field_validator("near_me", "others", "free_text_is_name", mode="before")
    @classmethod
    def _null_bool_is_false(cls, v):
        return False if v is None else v

    @field_validator("not_genres", mode="before")
    @classmethod
    def _left_out_genres(cls, v):
        """Slugs, each once, a kind of night under the graph's own word for it.
        Anything but strings is dropped, not a retry: the chat sends this back."""
        items = [v] if isinstance(v, str) else v if isinstance(v, list) else []
        words = [
            _left_out_word(s[:PREVIOUS_TEXT_MAX]) for s in items if isinstance(s, str)
        ]
        return list(dict.fromkeys(w for w in words if w))[:NOT_GENRES_MAX]

    @field_validator("not_cities", mode="before")
    @classmethod
    def _left_out_towns(cls, v):
        return _clean_names([v] if isinstance(v, str) else v, NOT_CITIES_MAX)

    @field_validator("start_after", "start_before", mode="before")
    @classmethod
    def _clock(cls, v):
        """HH:MM from what the model wrote: "22", "22h", "10pm", "9:30 pm".
        Anything else is no hour, not a retry."""
        if not v:
            return None
        m = re.fullmatch(r"\s*(\d{1,2})(?::(\d{2}))?\s*(h|am|pm)?\s*", str(v).lower())
        if not m:
            return None
        hour, minute, suffix = int(m.group(1)), int(m.group(2) or 0), m.group(3)
        if suffix == "pm" and hour < 12:
            hour += 12
        if suffix == "am" and hour == 12:
            hour = 0
        if hour > 23 or minute > 59:
            return None
        return f"{hour:02d}:{minute:02d}"

    @field_validator("distance", mode="before")
    @classmethod
    def _distance_words(cls, v):
        # Lenient: a word outside the two is no distance ask, not a retry.
        word = str(v or "").lower()
        if word in ("wider", "further", "farther", "more"):
            return "wider"
        if word in ("closer", "nearer", "less"):
            return "closer"
        return None

    def is_empty(self) -> bool:
        return not any(
            [
                self.city,
                self.country_code,
                self.genre,
                self.not_genres,
                self.artist,
                self.venue,
                self.group,
                self.venue_type,
                self.date_from,
                self.date_to,
                self.start_after,
                self.start_before,
                self.near_me,
                self.free_text,
                self.price_max is not None,
            ]
        )


# Each search costs graph reads, and a vibe or a long-tail one a model call, so
# the ask cannot set how many run (docs/plans/done/chat-and-voice-limits.md, step 5;
# owner, 2026-12-17). Of 62 production asks none had more than two.
MAX_SUB_QUERIES = 4


class Classification(BaseModel):
    # No "nearby": route() reads near_me, so a separate type was a value
    # nothing used. A model that still says it means an event search.
    query_type: Literal["event_search", "smalltalk", "out_of_scope"]
    moment: Literal["first_query", "refinement", "new_topic", "ambiguous"]
    # Decided here so the composer is told the language instead of inferring it
    # from a result set full of Spanish venue names (laiive_shared.language).
    language: str = DEFAULT_LANGUAGE
    sub_queries: list[Constraints] = []
    # Constraint names this turn removes, so the merge does not put them back.
    cleared: list[str] = []
    clarification: Optional[str] = None
    # The searches cap_searches left out, as the reply may name them. Private:
    # the model's JSON cannot set it.
    _left_out: list[str] = PrivateAttr(default_factory=list)

    @field_validator("query_type", mode="before")
    @classmethod
    def _nearby_is_a_search(cls, v):
        return "event_search" if v == "nearby" else v

    @field_validator("language", mode="before")
    @classmethod
    def _clean_language(cls, v):
        # "" is the model saying it cannot tell; classify() fills it in.
        return normalize_language(v) if v else ""


# Kept from the previous search on a refinement. Each group carries over whole
# or not at all: "and in Torino?" after a venue in Bergamo must not keep the
# venue, and a new "from" date must not pair with the old "to".
CARRIED_GROUPS = [
    # not_cities with them: "and in Bergamo itself?" must not keep "not Bergamo".
    ("city", "country_code", "venue", "near_me", "not_cities"),
    ("radius_km",),
    ("date_from", "date_to"),
    # A new hour replaces both bounds; the model re-emits the one it keeps.
    ("start_after", "start_before"),
    ("genre",),
    ("not_genres",),
    ("artist",),
    ("group",),
    ("venue_type",),
    ("free_text", "free_text_is_name", "vibe_line"),
    ("price_max",),
]
# Client-carried text is capped before it reaches a prompt or a query.
PREVIOUS_TEXT_MAX = 80
USUAL_PLACES_MAX = 5
INTERESTS_MAX = 10
NOT_GENRES_MAX = 10
NOT_CITIES_MAX = 5


class Profile(BaseModel):
    """The places and likes the chat keeps in mind (docs/plans/done/user-places.md,
    owner 2026-10-18): where the user is at home, the towns they often ask
    about, the genres they like.

    Client input, like `previous`: the chat sends what the account page saved
    and anyone can send anything, so strings are capped, lists cut and the
    interests read as genre slugs. Nothing here is a filter by itself: code
    searches around the home place when no location is shared, counts the
    usual places behind a thin answer and ranks their venues first.
    """

    home_place: Optional[str] = None
    usual_places: list[str] = []
    interests: list[str] = []

    @field_validator("home_place", mode="before")
    @classmethod
    def _one_place(cls, v):
        return _clean_names([v], 1)[0] if isinstance(v, str) and v.strip() else None

    @field_validator("usual_places", mode="before")
    @classmethod
    def _places(cls, v):
        return _clean_names(v, USUAL_PLACES_MAX)

    @field_validator("interests", mode="before")
    @classmethod
    def _slugs(cls, v):
        items = v if isinstance(v, list) else []
        slugs = [genre_slug(s[:PREVIOUS_TEXT_MAX]) for s in items if isinstance(s, str)]
        return list(dict.fromkeys(s for s in slugs if s))[:INTERESTS_MAX]

    @property
    def places(self) -> list[str]:
        """Home first, then the usual places, each once."""
        names = (
            [self.home_place, *self.usual_places]
            if self.home_place
            else self.usual_places
        )
        return list(dict.fromkeys(names))

    def note(self) -> str:
        """The line the classifier's prompt and the composer's context carry."""
        parts = []
        if self.home_place:
            parts.append(f"home place: {self.home_place}")
        if self.usual_places:
            parts.append(f"usual places: {', '.join(self.usual_places)}")
        if self.interests:
            parts.append(f"likes: {', '.join(self.interests)}")
        return "; ".join(parts)


def _clean_names(raw, limit: int) -> list[str]:
    """Trimmed, capped names, each once whatever the case. Anything but a
    list is no names: a bare "Torino" would otherwise be read letter by letter."""
    out: list[str] = []
    if not isinstance(raw, list):
        return out
    for item in raw:
        if not isinstance(item, str):
            continue
        name = item.strip()[:PREVIOUS_TEXT_MAX]
        if name and norm(name) not in {norm(n) for n in out}:
            out.append(name)
    return out[:limit]


def profile_from(raw: dict | None) -> Profile | None:
    """The profile the chat sent, validated; None when there is nothing in it."""
    if not isinstance(raw, dict):
        return None
    try:
        profile = Profile(
            **{k: raw.get(k) for k in ("home_place", "usual_places", "interests")}
        )
    except ValidationError:
        return None
    if profile.home_place or profile.usual_places or profile.interests:
        return profile
    return None


def previous_searches(raw: list[dict] | None) -> list[Constraints]:
    """The previous turn's searches as the chat sent them back.

    Hostile input: the chat is ours, but the request is anyone's. Only the
    carried fields and the ring survive, as validated Constraints with short
    strings; never `query_text`, which is this turn's words.
    """
    keep = {name for group in CARRIED_GROUPS for name in group} | {"found_within_km"}
    out = []
    for item in (raw or [])[:5]:
        if not isinstance(item, dict):
            continue
        fields = {
            k: v[:PREVIOUS_TEXT_MAX] if isinstance(v, str) else v
            for k, v in item.items()
            if k in keep
        }
        try:
            out.append(Constraints(**fields))
        except ValidationError:
            continue
    return out


# A night out ends at 06:00 the next morning, so a 01:00 DJ set is "tonight".
NIGHT_END = 6

# "The next two weeks" is no calendar week: named this_week..next_week it was 8
# days on a Sunday (plans/done/next-n-days.md). A rolling window from today, today
# being day 1; the model copies the number typed and code multiplies the weeks.
ROLLING_WHEN = re.compile(r"next_(\d{1,2})_(day|week)s?")
MAX_ROLLING_DAYS = 62

# The day words in the five UI languages, read in code like the around words:
# the model files "sabato", "dissabte" and "saturday" as this_weekend (3 of 3
# probes, 2026-10-18; owner: Saturday is Saturday, not the weekend) and a
# follow-up day re-emits the previous window. Short forms only where the token
# is no word in any of the five languages ("mon", "mar", "mer", "ven", "sun",
# "dim", "sam", "jeu", "vie", "tue" are, so they are left out).
_WEEKDAY_WORDS = {
    "monday": ("monday", "lunes", "lunedi", "lunedì", "dilluns", "lundi", "lun"),
    "tuesday": ("tuesday", "tues", "martes", "martedi", "martedì", "dimarts", "mardi"),
    "wednesday": (
        "wednesday",
        "wed",
        "miercoles",
        "miércoles",
        "mié",
        "mercoledi",
        "mercoledì",
        "dimecres",
        "mercredi",
    ),
    "thursday": (
        "thursday",
        "thu",
        "thur",
        "thurs",
        "jueves",
        "jue",
        "giovedi",
        "giovedì",
        "gio",
        "dijous",
        "jeudi",
    ),
    "friday": (
        "friday",
        "fri",
        "viernes",
        "venerdi",
        "venerdì",
        "divendres",
        "vendredi",
    ),
    "saturday": (
        "saturday",
        "sabado",
        "sábado",
        "sáb",
        "sabato",
        "sab",
        "dissabte",
        "samedi",
    ),
    "sunday": ("sunday", "domingo", "domenica", "dom", "diumenge", "dimanche"),
}
WEEKDAYS = list(_WEEKDAY_WORDS)  # Monday first, as datetime.weekday() counts
_WORD_TO_WEEKDAY = {
    word: day for day, words in _WEEKDAY_WORDS.items() for word in words
}
WEEKDAY_WORDS = re.compile(
    r"\b(" + "|".join(sorted(_WORD_TO_WEEKDAY, key=len, reverse=True)) + r")s?\b",
    re.IGNORECASE,
)
WEEKEND_WORDS = re.compile(
    r"\b(week-?ends?|finde|fin de semana|fi de setmana|cap de setmana|"
    r"fine settimana|fin de semaine)\b",
    re.IGNORECASE,
)


def weekday_words(message: str, q: "Constraints") -> str | None:
    """The `when` the day words in the message name, or None to keep the model's.

    One word is that day; two or more are a range from the first to the last
    ("from friday to sunday", "sabato o domenica"). Left to the model when the
    message also says weekend, when its `when` carries digits (a calendar date
    or a month the user typed; the weekday beside it is decoration), for a
    word inside a name it placed ("Blue Monday" is a band), and for one day
    word next to a range it named: "from tomorrow until sunday" is the model's
    "tomorrow..sunday" (or "tomorrow..this_weekend"), not Sunday alone.
    """
    when = (q.when or "").lower()
    if WEEKEND_WORDS.search(message) or re.search(r"\d", when):
        return None
    names = " ".join(filter(None, (q.artist, q.venue, q.group, q.free_text))).lower()
    days = [
        _WORD_TO_WEEKDAY[m.group(1).lower()]
        for m in WEEKDAY_WORDS.finditer(message)
        if m.group(1).lower() not in names
    ]
    if not days or (len(set(days)) == 1 and (".." in when or days[0] in when)):
        return None
    return days[0] if len(set(days)) == 1 else f"{days[0]}..{days[-1]}"


def _span(start: datetime, last_day: datetime) -> tuple[datetime, datetime]:
    """From `start` to 06:00 after `last_day`. The executor's end is exclusive."""
    end = last_day.replace(hour=NIGHT_END, minute=0, second=0, microsecond=0)
    return start, end + timedelta(days=1)


def _month_start(d: datetime, months_ahead: int = 0) -> datetime:
    month = d.month - 1 + months_ahead
    return d.replace(
        year=d.year + month // 12,
        month=month % 12 + 1,
        day=1,
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )


def _resolve(
    when: str, now: datetime, anchor: datetime | None = None
) -> tuple[datetime, datetime] | None:
    """`anchor`: the day a weekday counts from, today when None."""
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    # Before 06:00 the night before is still going: "tonight" at 01:00 is now.
    night = today - timedelta(days=1) if now.hour < NIGHT_END else today
    days_to_friday = (4 - today.weekday()) % 7
    # Friday to Sunday; asked during the weekend, it starts today.
    friday = today if today.weekday() >= 4 else today + timedelta(days=days_to_friday)
    monday = today + timedelta(days=7 - today.weekday())
    if when == "now":
        return _span(now.replace(second=0, microsecond=0), night)
    if when == "tonight":
        return _span(
            max(now, night.replace(hour=18)).replace(second=0, microsecond=0), night
        )
    if when == "today":
        return _span(today, today)
    if when == "tomorrow":
        return _span(today + timedelta(days=1), today + timedelta(days=1))
    if when == "this_weekend":
        return _span(friday, monday - timedelta(days=1))
    if when == "next_weekend":
        next_friday = monday + timedelta(days=4)
        return _span(next_friday, next_friday + timedelta(days=2))
    if when == "this_week":
        return _span(today, monday - timedelta(days=1))
    if when == "next_week":
        return _span(monday, monday + timedelta(days=6))
    if when == "this_month":
        return _span(today, _month_start(today, 1) - timedelta(days=1))
    if when == "next_month":
        return _span(_month_start(today, 1), _month_start(today, 2) - timedelta(days=1))
    if rolling := ROLLING_WHEN.fullmatch(when):
        days = int(rolling.group(1)) * (7 if rolling.group(2) == "week" else 1)
        if not 1 <= days <= MAX_ROLLING_DAYS:
            return None
        return _span(today, today + timedelta(days=days - 1))
    if when in WEEKDAYS:
        base = (
            anchor.replace(hour=0, minute=0, second=0, microsecond=0)
            if anchor
            else today
        )
        day = base + timedelta(days=(WEEKDAYS.index(when) - base.weekday()) % 7)
        return _span(day, day)
    try:
        day = datetime.strptime(when, "%Y-%m-%d").replace(tzinfo=now.tzinfo)
        return _span(day, day)
    except ValueError:
        pass
    try:
        first = datetime.strptime(when, "%Y-%m").replace(tzinfo=now.tzinfo)
    except ValueError:
        return None
    return _span(max(first, today), _month_start(first, 1) - timedelta(days=1))


def _iso(span: tuple[datetime, datetime]) -> tuple[str, str]:
    return span[0].strftime("%Y-%m-%dT%H:%M:%S"), span[1].strftime("%Y-%m-%dT%H:%M:%S")


def resolve_when(
    when: str, now: datetime, anchor: datetime | None = None
) -> tuple[str, str] | None:
    """A named time ("this_weekend", "friday..sunday") as dates on the user's clock.

    The model names the interval and this does the calendar maths (owner,
    2026-10-10): "this weekend" asked on a Saturday once came back as
    Wednesday to Friday. None for a name this does not know. A weekday counts
    from `anchor` (today when None); the end of a range counts from its start,
    so "sunday..tuesday" runs forward.
    """
    when = when.strip().lower().replace(" ", "_")
    first, _, last = when.partition("..")
    a = _resolve(first, now, anchor)
    if a is None:
        return None
    b = _resolve(last, now, anchor=a[0]) if last else a
    if b is None:
        return None
    return _iso((a[0], b[1]))


def _window_start(before: Constraints | None, now: datetime) -> datetime | None:
    """The first day still to come of the previous search's window, or None."""
    if before is None or not before.date_from:
        return None
    try:
        start = datetime.fromisoformat(before.date_from).replace(tzinfo=now.tzinfo)
    except ValueError:
        return None
    return max(start, now)


def resolve_dates(
    c: "Classification",
    now: datetime,
    message: str = "",
    previous: list[Constraints] | None = None,
) -> "Classification":
    """Fill each sub-query's dates from its `when`; an unknown name keeps the model's.

    A day word in the message is the day asked, whatever the model named
    (owner, 2026-10-18: Saturday is Saturday). On a refinement a weekday is the
    one inside the previous window ("and on friday?" after "Druso next week" is
    that week's Friday); none inside, the next one from today.
    """
    previous = previous or []
    for i, q in enumerate(c.sub_queries):
        day = weekday_words(message, q)
        if day:
            q.when = day
        if not q.when:
            continue
        before = None
        if previous and c.moment == "refinement":
            before = previous[min(i, len(previous) - 1)]
        dates = resolve_when(q.when, now, anchor=_window_start(before, now))
        if dates and before and before.date_to and dates[0] >= before.date_to:
            dates = resolve_when(q.when, now)
        if dates:
            q.date_from, q.date_to = dates
        else:
            logger.warning(f"Unknown when {q.when!r}; keeping the model's dates")
    return c


def widen_day(date_from: str | None, date_to: str | None) -> list[tuple[str, str, str]]:
    """The windows a one-day ask widens into, for the thin answer's counts.

    Owner, 2026-10-18: when the day is thin, suggest the weekend or further. A
    day from Friday to Sunday widens to its weekend (Friday to Monday 06:00),
    then any day to its week (Monday to Monday 06:00). Each entry is a label
    and the window; [] for anything that is not one day.
    """
    try:
        start = datetime.fromisoformat(date_from or "")
        end = datetime.fromisoformat(date_to or "")
    except ValueError:
        return []
    if start.time() != time(0) or end - start != timedelta(hours=24 + NIGHT_END):
        return []
    monday = start - timedelta(days=start.weekday())
    windows = []
    if start.weekday() >= 4:
        windows.append(
            ("weekend", _span(monday + timedelta(days=4), monday + timedelta(days=6)))
        )
    windows.append(("week", _span(monday, monday + timedelta(days=6))))
    return [
        (
            f"over the {name} ({a:%Y-%m-%d} to {b - timedelta(days=1):%Y-%m-%d})",
            *_iso((a, b)),
        )
        for name, (a, b) in windows
    ]


def merge_previous(c: Classification, previous: list[Constraints]) -> Classification:
    """On a refinement, what this turn left out comes from the previous search.

    The model only has to say what changed (owner, 2026-10-10): re-reading the
    chat to restate the whole search lost the town after a "nothing found"
    reply in one run out of two.
    """
    if c.moment != "refinement" or not previous:
        return c
    if c.query_type == "event_search" and not c.sub_queries:
        c.sub_queries = [Constraints()]
    for i, q in enumerate(c.sub_queries):
        before = previous[min(i, len(previous) - 1)]
        for group in CARRIED_GROUPS:
            if any(name in c.cleared for name in group):
                continue
            # By identity: `0 in (None, False)` is true, so "only free ones"
            # (price_max 0) read as left out and lost its price (2026-12-25).
            if any(
                (value := getattr(q, name)) is not None
                and value is not False
                and value != []
                for name in group
            ):
                continue
            for name in group:
                setattr(q, name, getattr(before, name))
    return c


def is_left_out(genre: str, not_genres: list[str]) -> bool:
    """Whether leaving `not_genres` out leaves this genre out too: "rock" covers
    "indie-rock", as the executor's filter does, never the other way round."""
    slug = f"-{genre_slug(genre)}-"
    return norm(genre) in not_genres or any(
        f"-{spelling}-" in slug
        for word in not_genres
        for spelling in genre_family(word)
    )


def settle_genres(c: Classification, previous: list[Constraints]) -> Classification:
    """A genre both asked for and left out finds nothing, so the older one goes.

    "Not rock" after a rock search carries the rock over, and "ok, rock then"
    after "not rock" carries the exclusion. What the previous search left out
    and did not ask for is the old one; anywhere else the exclusion is this
    turn's, and the genre goes.
    """
    for i, q in enumerate(c.sub_queries):
        if not q.genre or not is_left_out(q.genre, q.not_genres):
            continue
        before = previous[min(i, len(previous) - 1)] if previous else None
        if (
            before
            and c.moment == "refinement"
            and is_left_out(q.genre, before.not_genres)
        ):
            q.not_genres = [w for w in q.not_genres if not is_left_out(q.genre, [w])]
        else:
            q.genre = None
    return c


# "and also Girona?" adds a place to the search; without such a word a new
# place next to the previous one replaces it.
ALSO_WORDS = re.compile(
    r"\b(also|too|as well|anche|tambi[eé]n|aussi|tamb[eé])\b", re.IGNORECASE
)
PLACE_GROUP = CARRIED_GROUPS[0]
_ARTICLES = {"the", "le", "la", "les", "el", "los", "las", "il", "lo", "gli", "i"}


def _carried(q: Constraints) -> dict:
    """The carried fields of a search, strings lowercased, for a comparison."""
    out = {}
    for group in CARRIED_GROUPS:
        for name in group:
            value = getattr(q, name)
            out[name] = value.lower() if isinstance(value, str) else value
    return out


def _named(value: str, message: str) -> bool:
    """Whether the user typed this name this turn: its first word, article
    aside, since the model writes the graph's full spelling ("Hiroshima Mon
    Amour") for the "Hiroshima" the user typed."""
    words = norm(value).split()
    if len(words) > 1 and words[0] in _ARTICLES:
        words = words[1:]
    return (
        bool(words)
        and re.search(rf"\b{re.escape(words[0])}\b", norm(message)) is not None
    )


def _placeless(q: Constraints) -> bool:
    return not (q.city or q.country_code or q.venue)


def _search_key(q: Constraints) -> dict:
    """What a search asks for, to tell two searches apart: near me is how a
    search with no place runs anyway, so it does not make one different."""
    key = _carried(q)
    if _placeless(q):
        key["near_me"] = False
    return key


def _places(
    q: Constraints, previous: list[Constraints], message: str
) -> tuple[list[str], list[str]]:
    """The place fields the model carried over from the previous search, and
    the ones it read this turn."""
    repeated, new = [], []
    for name in PLACE_GROUP:
        value = getattr(q, name)
        if name == "not_cities" or value in (None, False):
            continue
        if name == "near_me" and all(_placeless(p) for p in previous):
            # A search with no place already ran around the user: near me is
            # neither new nor a repeat of anything.
            continue
        before = {getattr(p, name) for p in previous}
        if isinstance(value, str):
            seen = value.lower() in {b.lower() for b in before if isinstance(b, str)}
            if seen and not (name in ("city", "venue") and _named(value, message)):
                repeated.append(name)
                continue
        elif value in before:
            repeated.append(name)
            continue
        new.append(name)
    return repeated, new


def drop_repeated(
    c: Classification, previous: list[Constraints], message: str = ""
) -> Classification:
    """On a refinement, the place the model repeated from the previous search
    next to a new one is dropped.

    "Re-emit the full state" makes the model keep the old place beside the new
    one: "and at Hiroshima Mon Amour?" after Bergamo came back with both, so
    the resolver looked for the venue in Bergamo; "and in Girona?" after a
    Torino search came back as two legs (venue-artist-evals, 2026-10-18). A
    place is repeated when the previous search had it and the user did not
    type it this turn. A leg with only repeated places goes when another leg
    has a new one, unless the message adds a place ("also"); inside a leg the
    repeated places go next to a new one: the graph says where a venue is,
    and a new city is a search of that city (owner, 2026-10-18,
    docs/plans/done/name-clarifier.md).
    """
    if c.moment != "refinement" or not previous:
        return c
    # The same leg twice ("and on friday?" came back as two, replay
    # 2026-10-19) is one search run twice, with its notes doubled.
    legs: list[Constraints] = []
    for q in c.sub_queries:
        if _carried(q) not in [_carried(kept) for kept in legs]:
            legs.append(q)
    c.sub_queries = legs
    read = [(q, *_places(q, previous, message)) for q in c.sub_queries]
    if not ALSO_WORDS.search(message):
        # A leg is stale when it only repeats places, or repeats a previous
        # search whole with no place typed this turn: "and next week?" after
        # "techno this weekend" came back as the weekend again plus next week
        # (replay, 2026-10-20).
        before = [_search_key(p) for p in previous]
        fresh = [
            q
            for q, repeated, new in read
            if new or (not repeated and _search_key(q) not in before)
        ]
        if fresh and len(fresh) < len(read):
            c.sub_queries = fresh
    for q, repeated, new in read:
        if new:
            for name in repeated:
                setattr(q, name, False if name == "near_me" else None)
    return c


# "my usual places", "le mie città": the one shape of message that asks for the
# profile's places by name.
MY_PLACES_WORDS = re.compile(
    r"\b(my (usual |own )?(places|towns|cities|spots)|(le )?mie (città|zone)|"
    r"i miei posti|mis (sitios|ciudades|lugares)|els meus llocs|les meves ciutats|"
    r"mes (villes|lieux|coins))\b",
    re.IGNORECASE,
)


def drop_unasked(
    c: Classification,
    profile: Profile | None,
    message: str = "",
    previous: list[Constraints] | None = None,
) -> Classification:
    """A profile place or liked genre the user did not ask for this turn goes.

    Live, prompt v13 (2026-10-19): "what's on tonight?" with home Bergamo came
    back as city Bergamo 3 of 3, once with the liked techno as the genre. With
    a location shared from Torino that searches the wrong town. The profile is
    context, never a filter (docs/plans/done/user-places.md); code reads the message, as
    `numbered_radius` does for a radius. A place counts as asked when the user
    typed it, said "my places", or asked for it in the previous search: "techno
    this weekend" then "and next week?" still asks for techno.
    """
    if not profile:
        return c
    mine = MY_PLACES_WORDS.search(message)
    said = norm(message)
    earlier = (previous or []) if c.moment == "refinement" else []
    places = {norm(p) for p in profile.places} - {
        norm(p.city) for p in earlier if p.city
    }
    liked = set(profile.interests) - {genre_slug(p.genre) for p in earlier if p.genre}
    for q in c.sub_queries:
        if (
            q.city
            and not mine
            and norm(q.city) in places
            and not _named(q.city, message)
        ):
            q.city = None
        if q.genre and (slug := genre_slug(q.genre)) in liked:
            if not any(part in said for part in slug.split("-") if len(part) > 2):
                q.genre = None
    return c


def venue_name_is_not_a_filter(c: Classification, message: str) -> Classification:
    """A named venue drops its venue type, and a genre the message only says
    inside the venue's name.

    Live, Claude Haiku 5.5 (2026-11-07, 3 of 3): "what's on at paprica jazz
    club?" came back as the venue plus genre jazz and type club, which hid the
    club's events (it is filed as a bar, its events are not all jazz). The venue
    already decides its type. "jazz at paprica jazz club" says jazz twice, once
    outside the name, so that genre stays.
    """
    said = norm(message)
    for q in c.sub_queries:
        if not q.venue:
            continue
        q.venue_type = None
        if q.genre and (g := norm(q.genre)) in (venue := norm(q.venue)):
            if said.count(g) <= venue.count(g):
                q.genre = None
    return c


def small_word_language(
    c: Classification, message: str, ui_language: str | None
) -> Classification:
    """ "Morricone candlelight a Milano" is not English: the message ends on "a"
    and the town, which English never says. The model read it as English 7
    times in 8, with the rule in its prompt (live, 2026-12-29). The page says which
    of the languages that do it is, Italian when it does not."""
    if c.language != "en":
        return c
    said = norm(message).rstrip(" ?!.")
    if any(q.city and said.endswith(f" a {norm(q.city)}") for q in c.sub_queries):
        page = normalize_language(ui_language)
        c.language = page if page in ("it", "es", "ca") else "it"
    return c


def artist_as_typed(c: Classification, message: str) -> Classification:
    """A surname stays a surname: "morricone" came back as "Ennio Morricone",
    which misses the nights whose name says only Morricone, 8 of 23 (live,
    2026-12-29). Only when the words typed are the end of the name and nothing
    of the start was typed; a leading article is part of the spelling ("The
    Roots"), and so is a misspelling the model put right."""
    said = set(re.findall(r"\w+", norm(message)))
    for q in c.sub_queries:
        words = norm(q.artist or "").split()
        typed = [w in said for w in words]
        if True not in typed or all(typed):
            continue
        start = typed.index(True)
        if not all(typed[start:]) or set(words[:start]) <= _ARTICLES:
            continue
        if any(len(w) > 3 for w in words[start:]):
            q.artist = " ".join((q.artist or "").split()[start:])
    return c


# A clock time in the message: a digit or a named hour. Without one the user
# set no hour this turn.
HOUR_WORDS = re.compile(
    r"\d|midnight|mezzanotte|medianoche|minuit|mitjanit|noon|mezzogiorno|"
    r"mediod[ií]a|midi|migdia",
    re.IGNORECASE,
)


def typed_hours(
    c: Classification, previous: list[Constraints], message: str = ""
) -> Classification:
    """An hour the user did not type is dropped, as a radius is.

    Live (2026-10-19, 20): "any time is fine" after "after 10pm" came back as
    start_after 00:00 in 3 of 5 runs, and "and on friday?" with no hour at all
    got 00:00 in 2 of 3. With no clock time in the message, the hours are kept
    only when they repeat the previous search (the carry); anything else goes,
    marked cleared so `merge_previous` does not bring the old hour back.
    """
    if HOUR_WORDS.search(message):
        return c
    for i, q in enumerate(c.sub_queries):
        hours = (q.start_after, q.start_before)
        if hours == (None, None):
            continue
        before = previous[min(i, len(previous) - 1)] if previous else None
        if (
            before
            and c.moment == "refinement"
            and hours
            == (
                before.start_after,
                before.start_before,
            )
        ):
            continue
        q.start_after = q.start_before = None
        if before and (before.start_after or before.start_before):
            c.cleared = list(dict.fromkeys([*c.cleared, "start_after"]))
    return c


# A number with a unit: the one shape of message that may carry a radius.
DISTANCE_GIVEN = re.compile(
    r"\d+([.,]\d+)?\s*(km|kil[oó]m|chilom|m[eè]t|miles?\b|mi\b)", re.IGNORECASE
)
# A bare yes, in the five UI languages, to the reply's offer of the next ring.
YES_WORDS = re.compile(
    r"(yes( please)?|yeah|yep|sure|ok(ay)?|s[ií](,? por favor)?|vale|claro|"
    r"oui( s'il te pla[iî]t)?|d'accord|volontiers|certo|va bene|d'acord|i tant)[\s!.]*",
    re.IGNORECASE,
)


def wider_ring(ring: float) -> float | None:
    """The ring after this one, while the reply should still offer it.

    Past the offer line (10 km) the answer already reaches across a city, and
    offering more would nag; None then, and at the cap.
    """
    if ring >= settings.location_offer_wider_below_km:
        return None
    return next((s for s in settings.location_radius_steps if s > ring), None)


def numbered_radius(c: Classification, message: str) -> Classification:
    """A radius the user did not type is dropped.

    Live, 2026-10-14: "jazz near me" came back with radius_km 30, the prompt's
    default for "near X", which pinned the search to one 30 km ring and
    blocked both the ring growth and "look further". Code owns the radii:
    `enforce` puts the 30 back for a place with an around word, and
    `resolve_distance` sets one for "further" / "closer".
    """
    if DISTANCE_GIVEN.search(message):
        return c
    for q in c.sub_queries:
        q.radius_km = None
    return c


# The model skipped `distance` for "più lontano", "plus loin" and "anything
# closer?" (3 of 7 live cases, 2026-10-14), as it once skipped the radius for
# "other towns near Bergamo": the words are read in code as well.
WIDER_WORDS = re.compile(
    r"\b(further|farther|wider|more distance|m[aá]s lejos|pi[uù] lontano|"
    r"m[eé]s lluny|plus loin)\b",
    re.IGNORECASE,
)
CLOSER_WORDS = re.compile(
    r"\b(closer|nearer|m[aá]s cerca|pi[uù] vicino|m[eé]s a prop|plus pr[eè]s)\b",
    re.IGNORECASE,
)


def resolve_distance(
    c: Classification, previous: list[Constraints], message: str = ""
) -> Classification:
    """ "Further" and "closer" become a radius: the ring next to the one the
    previous search answered from (or its explicit radius). The model names
    the direction and code does the arithmetic, as with the dates. Nothing to
    go from: no radius, and the rings run again from the first."""
    steps = settings.location_radius_steps
    for i, q in enumerate(c.sub_queries):
        # The ring is the pipeline's to set, after this turn's own search.
        q.found_within_km = None
        before = previous[min(i, len(previous) - 1)] if previous else None
        base = (before.found_within_km or before.radius_km) if before else None
        # A radius carried from the previous turn is exactly what "further"
        # moves, so the words count whenever no number was typed. A bare yes
        # counts when the last reply offered the next ring (the model read
        # "yes please" as a search one run in two, 2026-10-14).
        if not q.distance and not DISTANCE_GIVEN.search(message):
            if WIDER_WORDS.search(message):
                q.distance = "wider"
            elif CLOSER_WORDS.search(message):
                q.distance = "closer"
            elif YES_WORDS.fullmatch(message.strip()) and base and wider_ring(base):
                q.distance = "wider"
        if not q.distance:
            continue
        if base:
            if q.distance == "wider":
                q.radius_km = next((s for s in steps if s > base), steps[-1])
            else:
                q.radius_km = next((s for s in reversed(steps) if s < base), steps[0])
        q.distance = None
    return c


# "towns near Bergamo" and "other towns near Bergamo?" are the same ask, yet
# the model gave the second no radius three runs in three (weekly evals,
# 2026-10-13), and without one the search stays inside Bergamo.
OTHERS_WORDS = re.compile(
    r"\b(others?|another|different|not these|otr[oa]s?|altr[iea]|altro|diversi|"
    r"d'autres|autres?|altres)\b",
    re.IGNORECASE,
)
AROUND_WORDS = re.compile(
    r"\b(near|around|close to|towns|vicino|dintorni|paesi|cerca de|alrededor|"
    r"pueblos|a prop|prop de|voltants|pobles)\b",
    re.IGNORECASE,
)


def cap_searches(c: Classification) -> Classification:
    """Keep the first MAX_SUB_QUERIES searches, in the order they were asked."""
    dropped = c.sub_queries[MAX_SUB_QUERIES:]
    if dropped:
        c.sub_queries = c.sub_queries[:MAX_SUB_QUERIES]
        c._left_out = [search_name(q) for q in dropped]
        logger.warning(f"{len(dropped)} searches over the cap left out")
    return c


def search_name(q: Constraints) -> str:
    """A few words for a search: what tells it apart from its neighbours."""
    named = (q.genre, q.artist, q.group, q.venue, q.city, q.country_code)
    parts = [v for v in named if v] + [f"not {g}" for g in q.not_genres]
    words = " ".join(parts) or q.free_text or q.query_text or "one more"
    return words[:60]


def left_out_note(c: Classification) -> str | None:
    """What the reply is told about the searches that did not run."""
    if not c._left_out:
        return None
    # Only the ones that did not run: told of "the first 4" too, the reply said a
    # town was not searched that was, 4 times in 20, and 0 in 30 without
    # (2026-12-29).
    names = ", ".join(c._left_out[:MAX_SUB_QUERIES])
    return (
        f"not searched, too many in one message: {names}; say so and invite the "
        f"user to ask for them next"
    )


def asked_back(history: list[dict] | None) -> bool:
    """Whether the chat's last line was a question of its own: the clarification
    ("Which city are you in?") or an offer ("Shall I look further?")."""
    if not history:
        return False
    last = history[-1]
    return last.get("role") == "assistant" and str(
        last.get("content") or ""
    ).rstrip().endswith("?")


def enforce(
    c: Classification,
    has_history: bool,
    has_location: bool,
    message: str = "",
    answers_the_chat: bool = False,
) -> Classification:
    """Rules that must always hold, so they are code and not prompt wording.

    A first message cannot refine or change anything, and a reply to the chat's
    own question continues the ask that question was about (`answers_the_chat`).
    A named place is never "near me": "near Bergamo" searches around Bergamo, and
    asking for the user's location instead was the biggest line in the 2026-10-09
    feedback replay. A "near me" ask with no shared location cannot run (route()
    drops it), so the turn asks where instead of answering "nothing found". A
    search that says nothing about where ("events today") needs the user's
    position just the same (owner, 2026-10-10): it is near me. An artist, venue
    or country is a place.
    """
    if c.moment in ("refinement", "new_topic") and not has_history:
        c.moment = "first_query"
    if (
        c.moment == "first_query"
        and answers_the_chat
        and c.query_type == "event_search"
    ):
        # "in Bergamo?" after the chat asked "Which city are you in?" came back
        # a first query on Haiku 5.5, four runs in four on 2026-11-17 and never
        # before (model drift, plans/self-improvement-loop.md P5); the composer
        # then lost the follow-up tone. Code decides it (owner, 2026-11-17).
        c.moment = "refinement"
    if has_history and OTHERS_WORDS.search(message):
        # "Other concerts?" returned the same list (feedback, 2026-10-09);
        # read in code like the around words, so the field cannot be skipped.
        for q in c.sub_queries:
            q.others = True
    if (
        c.query_type == "event_search"
        and c.moment == "ambiguous"
        and not has_location
        and not c.sub_queries
    ):
        # A search the model could not fill in ("any events today?" came back
        # empty one run in three) still has no place: ask, with the button.
        c.sub_queries = [Constraints(near_me=True)]
    for q in c.sub_queries:
        if q.not_cities and not (q.city or q.venue or q.country_code or q.near_me):
            q.city = q.not_cities[0]
        if q.city and norm(q.city) in {norm(t) for t in q.not_cities}:
            # In a town and not in it is the towns around it.
            q.radius_km = q.radius_km or 30.0
        if q.city or q.venue:
            q.near_me = False
        if q.city and q.radius_km is None and AROUND_WORDS.search(message):
            q.radius_km = 30.0
        if (
            c.query_type == "event_search"
            and not has_location
            and not (q.city or q.country_code or q.venue or q.artist or q.group)
            and not q.is_empty()
        ):
            q.near_me = True
    if not has_location and any(q.near_me for q in c.sub_queries):
        c.moment = "ambiguous"
        c.clarification = c.clarification or "your city or your location"
    return c


FALLBACK = Classification(
    query_type="event_search",
    moment="ambiguous",
    sub_queries=[],
    clarification="what to search for (place, artist, genre, or date)",
)


def now_in(timezone: str | None) -> datetime:
    """The current moment on the asker's clock.

    "Tonight" is a question about the asker's evening, and the server has no
    standing to answer it: in production the container carries no TZ, so
    datetime.now() was UTC, and a user in Madrid asking at 00:30 was told it
    was still yesterday. An unknown or unparseable zone falls back to UTC,
    which is exactly what every caller got before this existed.
    """
    if timezone:
        try:
            return datetime.now(ZoneInfo(timezone))
        except (ZoneInfoNotFoundError, ValueError):
            # A client is free to send nonsense; it must not fail the turn.
            logger.warning(f"Unknown timezone {timezone!r}; falling back to UTC")
    return datetime.now(utc_timezone.utc)


class Classifier:
    def __init__(self, client=None, system_prompt: str | None = None):
        self.client = client or get_openai_client(settings.classifier_model)
        # The live prompt unless a candidate is under test: the prompt optimizer
        # (agent/scripts/evals/optimize_classifier.py) runs this same path, enforce()
        # and all, with the text it proposes. Production never passes one.
        self.system_prompt = system_prompt or CLASSIFIER_SYSTEM_PROMPT

    def classify(
        self,
        user_message: str,
        history: list[dict] | None = None,
        has_location: bool = False,
        timezone: str | None = None,
        previous: list[Constraints] | None = None,
        now: datetime | None = None,
        profile: Profile | None = None,
        ui_language: str | None = None,
    ) -> Classification:
        """`previous` is the last turn's searches, carried by the chat; `now`
        pins the clock for the eval cases; `profile` is the user's places and
        likes, context for the model and never a filter. `ui_language` is the
        page's, for a message with no language of its own ("Coldplay")."""
        now = now or now_in(timezone)
        location_note = (
            "known (they shared coordinates)" if has_location else "NOT available"
        )
        if profile:
            location_note += f"; {profile.note()}"
        system = self.system_prompt.format(
            today=now.date().isoformat(),
            weekday=now.strftime("%A"),
            time=now.strftime("%H:%M"),
            location_note=location_note,
            language_rule=DETECTION_RULE,
            previous=json.dumps(
                [
                    q.model_dump(exclude_none=True, exclude_defaults=True)
                    for q in previous
                ],
                ensure_ascii=False,
            )
            if previous
            else "none",
        )
        messages = [{"role": "system", "content": system}]
        messages.extend(history or [])
        messages.append({"role": "user", "content": user_message})

        for attempt in range(2):
            response = self.client.chat.completions.create(
                model=settings.classifier_model,
                messages=messages,
                **sampling(
                    settings.classifier_reasoning, settings.llm_temperature_classifier
                ),
                response_format={"type": "json_object"},
            )
            raw = response.choices[0].message.content
            try:
                # The model names things; each step here is code deciding
                # what the names mean, in this order: dates, a typed radius,
                # what was repeated next to something new, the carried search,
                # a direction, the rules that always hold.
                c = resolve_dates(
                    Classification.model_validate_json(raw), now, user_message, previous
                )
                c = numbered_radius(c, user_message)
                c = typed_hours(c, previous or [], user_message)
                c = drop_unasked(c, profile, user_message, previous)
                c = venue_name_is_not_a_filter(c, user_message)
                c = artist_as_typed(c, user_message)
                c = format_is_no_vibe(c)
                c = drop_repeated(c, previous or [], user_message)
                c = merge_previous(c, previous or [])
                c = settle_genres(c, previous or [])
                c = resolve_distance(c, previous or [], user_message)
                # Before the rules: a search that will not run asks nothing.
                c = cap_searches(c)
                if not c.language or "language" not in c.model_fields_set:
                    c.language = normalize_language(ui_language)
                c = small_word_language(c, user_message, ui_language)
                return enforce(
                    c,
                    has_history=bool(history),
                    has_location=has_location,
                    message=user_message,
                    answers_the_chat=asked_back(history),
                )
            except ValidationError as e:
                logger.warning(
                    f"Classifier output invalid (attempt {attempt + 1}): {e}"
                )
                messages.append({"role": "assistant", "content": raw})
                messages.append(
                    {
                        "role": "user",
                        "content": f"That JSON was invalid: {e}. Return a corrected JSON object only.",
                    }
                )
        logger.error("Classifier failed twice; using fallback classification")
        return FALLBACK.model_copy(
            deep=True, update={"language": normalize_language(ui_language)}
        )
