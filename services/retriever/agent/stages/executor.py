"""Executor — hybrid retrieval per sub-query (02-arch §3).

Common shapes run as parameterized Cypher templates (no LLM, no injection
surface); "near me" runs point.distance with progressive radius; fuzzy/vibe
asks rank what the filters leave by event embedding. No model writes a query
(owner, 2026-12-17): a count ask gets the plain search.

Every path returns the same standard row shape and is mapped to EventCards
here — the frontend never parses prose.
"""

import math
import re
from dataclasses import dataclass, field

from laiive_shared import EventCard
from laiive_shared.geocode import CENTROID_COLLAPSE_M
from laiive_shared.normalize import genre_family, genre_slug, norm
from loguru import logger
from neo4j.exceptions import ServiceUnavailable, SessionExpired

from config import settings

from .classifier import (
    CLUB_NIGHT,
    NIGHT_END,
    Constraints,
    Profile,
    is_left_out,
    named_format,
    widen_day,
    wider_ring,
)
from .resolver import title_regex
from .router import ExecutionPlan, PlanKind

# From this hour an asked start is an evening one, and the small hours before
# NIGHT_END belong to the same night: "after 10pm" takes a 00:30 DJ set.
# The same line "tonight" starts at (classifier._resolve).
EVENING_HOUR = 18

STANDARD_RETURN = """
WITH DISTINCT e, v, c{extra_with}
OPTIONAL MATCH (art:Artist)-[:PERFORMS_AT]->(e)
OPTIONAL MATCH (e)-[:HAS_GENRE]->(eg:Genre)
OPTIONAL MATCH (art)-[:HAS_GENRE]->(ag:Genre)
OPTIONAL MATCH (e)-[:PART_OF]->(grp:EventGroup)
RETURN e.uid AS uid, e.name AS name, e.description AS description,
       toString(e.start_at) AS start_at, e.start_time_known AS start_time_known,
       e.timezone AS timezone, e.format AS format,
       e.price_min AS price_min,
       e.price_max AS price_max, e.price_currency AS price_currency,
       e.ticket_url AS ticket_url, e.source AS source,
       e.source_url AS source_url, e.source_domain AS source_domain,
       v.name AS venue, v.venue_type AS venue_type, c.name AS city,
       v.uid AS venue_uid, v.address AS venue_address,
       coalesce(e.claim_verified, false) AS claimed,
       v.location.latitude AS lat, v.location.longitude AS lng,
       v.geocode_precision AS geocode_precision,
       collect(DISTINCT art.name) AS artists,
       collect(DISTINCT eg.slug) AS event_genres,
       collect(DISTINCT ag.slug) AS artist_genres,
       head(collect(DISTINCT grp.name)) AS event_group{extra_return}
"""

# How close an event's text reads to the vibe asked for. It sorts and never
# drops: 0.70 kept 0 of 80 jazz nights in Barcelona for "intimate candle-lit",
# while the order was right (docs/plans/done/retrieval-accuracy.md, step 4a). An
# event with no vector goes last; a NULL would sort first.
VIBE_WITH = (
    ",\n     coalesce(vector.similarity.cosine(e.embedding, $embedding), -1) AS vibe"
)

# Three in four upcoming events are at a venue whose kind nobody recorded (734
# of 757 in Milano, 2026-12-29), so "clubs in Milano" found 9. For these kinds
# such a venue is let in after the known ones, the closest to these words first:
# 61 of 96 were that kind of venue, 32 by date. Not for an arena or an open-air
# stage, where the same sort found 1 of 36
# (docs/plans/done/retrieval-accuracy.md, step 4a2).
UNTYPED_LIKE = {
    "club": "a club night with DJs and dancing",
    "bar": "live music in a bar or a pub",
    "concert_hall": "a concert in a concert hall or a theatre",
}


# A DJ night is stated by its format or told by its music: a third of the
# upcoming electronic nights say "other" or nothing (232 of 678, 2026-12-29). By music only
# when the format does not say it is something else, so a band's concert stays out.
DANCE_GENRES = [
    "breaks",
    "club",
    "clubbing",
    "dance",
    "disco",
    "dj",
    "drum-and-bass",
    "dubstep",
    "edm",
    "electro",
    "electronic",
    "electronica",
    "house",
    "techno",
    "trance",
    "uk-garage",
]
DANCE_FORMATS = {"dj-set": ["dj-set"], CLUB_NIGHT: ["dj-set", "party"]}

PLAYS = (
    "EXISTS { MATCH (pa:Artist)-[:PERFORMS_AT]->(e) "
    "WHERE pa.name_norm CONTAINS $artist_norm }"
)


# The artist's own nights, then those that only name them, then the names it is
# a part of: "ABBA" is in "Shabba", who came first (live, 2026-12-29).
PLAYS_RANK = (
    "CASE WHEN EXISTS { MATCH (pa:Artist)-[:PERFORMS_AT]->(e) "
    "WHERE pa.name_norm =~ $artist_title } THEN 2 "
    "WHEN e.name_norm =~ $artist_title THEN 1 ELSE 0 END"
)


def _constraint_clauses(c: Constraints) -> tuple[list[str], dict]:
    """WHERE fragments + params shared by the template, nearby, and vector paths."""
    where = ["e.status = 'scheduled'"]
    params: dict = {}
    if c.city:
        where.append("c.name_norm = $city_norm")
        params["city_norm"] = norm(c.city)
    if c.not_cities:
        where.append("NOT c.name_norm IN $not_cities")
        params["not_cities"] = [norm(town) for town in c.not_cities]
    if c.country_code:
        where.append("c.country_code = $country_code")
        params["country_code"] = c.country_code.upper()
    if c.venue:
        # By its name or one of the names people use for it ("BAU" for a Bau
        # Bau Arena, v.aliases_norm; plans/name-aliases.md).
        where.append(
            "(v.name_norm CONTAINS $venue_norm"
            " OR $venue_norm IN coalesce(v.aliases_norm, []))"
        )
        params["venue_norm"] = norm(c.venue)
    if c.venue_type:
        same = "v.venue_type = $venue_type"
        where.append(
            f"({same} OR v.venue_type IS NULL)"
            if c.venue_type in UNTYPED_LIKE
            else same
        )
        params["venue_type"] = c.venue_type
    if c.group:
        # The resolver has already turned an alias ("C2C") into the name.
        where.append(
            "EXISTS { MATCH (e)-[:PART_OF]->(pg:EventGroup) "
            "WHERE pg.name_norm = $group_norm }"
        )
        params["group_norm"] = norm(c.group)
    if c.artist:
        # Or in the event's name: "Candlelight: Coldplay" is filed under its
        # quartet or nobody. 54 upcoming events said Coldplay and 5 were filed
        # under it; a description added 2 events over 24 names, so it is not
        # read, and a scan of every title costs 0.02 s, so there is no
        # full-text index (2026-12-29, step 4b).
        where.append(f"({PLAYS} OR e.name_norm =~ $artist_title)")
        params["artist_norm"] = norm(c.artist)
        params["artist_title"] = title_regex(c.artist)
    if c.genre and (clause := _genre_clause(c.genre, params, near=c.near_genres)):
        where.append(clause)
    for i, word in enumerate(c.not_genres):
        if clause := _genre_clause(word, params, prefix=f"not{i}_"):
            where.append(f"NOT {clause}")
    # A date window is a wall-clock question: "tonight in Bergamo" means the
    # hours the door is open there, whatever clock the asker is on. The
    # classifier emits a naive window, and datetime() would read it as UTC and
    # compare it against a zoned instant -- shifting every window by the
    # venue's offset, cutting a 19:00 Madrid gig out of "tonight" and pulling
    # the next local morning in. localdatetime() drops back to the wall clock
    # the offset was stored for, so both sides are read at the venue.
    #
    # A listing with no time sits at its day's midnight (start_time_known
    # false) and means "some time that day", so it is placed by its date. Read
    # as 00:00 it fell out of its own "tonight" (from 18:00) and into the
    # night before's, which runs to 06:00 (live, 2026-10-23: two Saturday
    # listings answered "stasera" on the Friday).
    if c.date_from:
        where.append(
            "CASE WHEN e.start_time_known = false"
            " THEN date(e.start_at) >= date(localdatetime($date_from))"
            " ELSE localdatetime(e.start_at) >= localdatetime($date_from) END"
        )
        params["date_from"] = c.date_from
    else:
        # Not a window but an instant -- "still to come" is the same moment
        # everywhere, so this one stays a zoned comparison. A listing with no
        # time stays to come all its day, not only until its midnight.
        where.append(
            "(e.start_at >= datetime()"
            " OR (e.start_time_known = false AND date(e.start_at) >= date()))"
        )
    if c.date_to:
        where.append(
            "CASE WHEN e.start_time_known = false"
            " THEN date(e.start_at) < date(localdatetime($date_to))"
            " ELSE localdatetime(e.start_at) < localdatetime($date_to) END"
        )
        params["date_to"] = c.date_to
    if c.start_after or c.start_before:
        # Wall-clock hours at the venue, read like the date window. A listing
        # stored with no time (midnight, start_time_known false) cannot say
        # when it starts, so it is left out; Executor.execute tells the reply.
        where.append("coalesce(e.start_time_known, true)")
        where.extend(_hour_clauses(c, params))
    if c.price_max is not None:
        where.append("e.price_min <= $price_max")
        params["price_max"] = c.price_max
    if c.exclude_uids:
        # "Other ones?": what the last answer showed stays out.
        where.append("NOT e.uid IN $exclude_uids")
        params["exclude_uids"] = c.exclude_uids
    return where, params


def _slug_match(genres: str) -> str:
    """g is one of these genres, or a composite slug that holds one whole."""
    return (
        f"ANY(asked IN {genres} WHERE g.slug = asked "
        "OR g.slug STARTS WITH asked + '-' "
        "OR g.slug ENDS WITH '-' + asked "
        "OR g.slug CONTAINS '-' + asked + '-')"
    )


def _genre_clause(
    genre: str, params: dict, near: list[str] | None = None, prefix: str = ""
) -> str | None:
    """The condition an event meets when it is of this genre, or this format.

    None when the word is neither ("various", "live"): a junk constraint should
    stop filtering, not empty the answer. The same condition, negated, leaves a
    genre out, so it must never be NULL: `NOT NULL` would drop the event too.
    `prefix` keeps the parameters of several conditions apart.
    """
    # A few words are both ("dj-set"), and then either will do: 1,227 upcoming
    # events stated that format and 15 carried it as a genre (2026-12-29).
    either = []
    genres = genre_family(genre) + (near or [])
    if not prefix and (formats := DANCE_FORMATS.get(genre)):
        # Not when it is left out: "no DJ sets" is no word against techno.
        params["dance_formats"], params["dance_genres"] = formats, DANCE_GENRES
        by_music = _slug_match("$dance_genres")
        either.append(
            "(e.format IN $dance_formats"
            " OR (coalesce(e.format, 'other') IN ['other', 'party', 'festival'] AND ("
            f"EXISTS {{ MATCH (e)-[:HAS_GENRE]->(g:Genre) WHERE {by_music} }} OR "
            "EXISTS { MATCH (g:Genre)<-[:HAS_GENRE]-(:Artist)-[:PERFORMS_AT]->(e) "
            f"WHERE {by_music} }})))"
        )
    if genres:
        # Extraction emits a composite slug whenever the page names more than
        # one style, and an exact match makes those invisible: 'pop-rock' is on
        # four artists and four events, and answers neither "rock" nor "pop".
        # A slug's hyphen-separated parts are genres in their own right, so the
        # asked genre matches a slug that is it or contains it as a whole part.
        # The family covers the spellings already in the graph: collapsing
        # aliases on write only ever helps rows written after it, and
        # 'electronica' is on two artists today.
        #
        # Matching on hyphen boundaries rather than on split() parts, because a
        # variant can itself be several parts: 'r-b' has to reach
        # 'r-b-pop-new-wave', which split() never offers as one element. The
        # boundaries are what keep it honest — "rap" must not match 'trap'.
        genre_match = _slug_match(f"${prefix}genres")
        params[f"{prefix}genres"] = genres
        either += [
            f"EXISTS {{ MATCH (e)-[:HAS_GENRE]->(g:Genre) WHERE {genre_match} }}",
            f"EXISTS {{ MATCH (g:Genre)<-[:HAS_GENRE]-(:Artist)-[:PERFORMS_AT]->(e) "
            f"WHERE {genre_match} }}",
        ]
    if (kind := named_format(genre)) not in ("", "concert"):
        # "tribute bands" names a format, not a genre (owner, 2026-10-13). The
        # tag is also matched as a genre: events swept before formats existed
        # carry it as one. A concert is not filtered on: most never say so.
        # A night of a festival group is a festival night, whatever its own
        # format says (docs/plans/done/event-groups-and-scenarios.md).
        params[f"{prefix}format"] = kind
        params[f"{prefix}group_kinds"] = (
            ["festival", "distributed_festival"] if kind == "festival" else []
        )
        either += [
            f"coalesce(e.format, '') = ${prefix}format",
            f"EXISTS {{ MATCH (e)-[:HAS_GENRE]->(:Genre {{slug: ${prefix}format}}) }}",
            "EXISTS { MATCH (e)-[:PART_OF]->(fg:EventGroup) "
            f"WHERE coalesce(fg.kind, '') IN ${prefix}group_kinds }}",
        ]
    return f"({' OR '.join(either)})" if either else None


def _left_out_genres_note(c: Constraints, cards: list[EventCard]) -> str | None:
    """What "but not rock" could and could not leave out, for the reply.

    Only what is filed as rock is known to be rock, and about half the upcoming
    events carry no genre (5,701 of 11,803 on 2026-12-29), so "40 non-rock
    nights" is more than the graph can say.
    """
    words = [w for w in c.not_genres if _genre_clause(w, {})]
    if not words:
        return None
    names = " or ".join(w.replace("-", " ") for w in words)
    note = f"events filed as {names} were left out"
    untold = sum(not card.genres for card in cards)
    # A kind of night ("tribute") is no genre, so a missing genre hides nothing.
    if untold and not all(named_format(w) for w in words):
        note += (
            f", but {untold} of these {len(cards)} list no genre: say {names} is left "
            f"out and that some nights list no genre, never 'non-{names}'"
        )
    return note


def _hour_clauses(c: Constraints, params: dict) -> list[str]:
    """The start-hour window on the venue's clock, one clause per bound.

    A night runs to NIGHT_END, so "after 10pm" takes the 00:30 set of the
    same night, unless an evening end hour bounds it ("between 8 and 11pm" is
    20:00 to 23:00 and no small hours); "after midnight" is the small hours
    only. "Before 9pm" is the latest start (owner, 2026-10-18: before means
    before the start, never after), from NIGHT_END to 21:00, so a 00:30 set
    is not before nine; "before 2am" is the small hours up to two plus the
    evening starts of the same night.
    """
    t = "localtime(e.start_at)"
    night_end = f"{NIGHT_END:02d}:00"
    before_hour = int(c.start_before[:2]) if c.start_before else None
    out = []
    if c.start_after:
        hour = int(c.start_after[:2])
        after = f"{t} >= localtime($start_after)"
        if hour < NIGHT_END:
            after = f"({after} AND {t} < localtime($night_end))"
            params["night_end"] = night_end
        elif hour >= EVENING_HOUR and (before_hour is None or before_hour < NIGHT_END):
            after = f"({after} OR {t} < localtime($night_end))"
            params["night_end"] = night_end
        out.append(after)
        params["start_after"] = c.start_after
    if c.start_before:
        before = f"{t} < localtime($start_before)"
        if before_hour < NIGHT_END:
            before = f"({before} OR {t} >= localtime($evening))"
            params["evening"] = f"{EVENING_HOUR:02d}:00"
        else:
            before = f"({t} >= localtime($night_end) AND {before})"
            params["night_end"] = night_end
        out.append(before)
        params["start_before"] = c.start_before
    return out


def _best_first(c: Constraints, embedding: list[float] | None) -> str:
    """The order before date or distance, "" for none: the nights the artist
    plays before those that only name them, the venues known to be of the kind
    asked for, then the closest to the vibe. With a kind and no vibe the
    known ones keep their date or distance order."""
    known = (
        "coalesce(venue_type = $venue_type, false)"
        if c.venue_type in UNTYPED_LIKE
        else None
    )
    order = "plays DESC, " if c.artist else ""
    order += f"{known} DESC, " if known else ""
    if embedding is None:
        return order
    if known and not c.free_text:
        return order + f"CASE WHEN {known} THEN 0 ELSE vibe END DESC, "
    return order + "vibe DESC, "


def _standard_return(
    c: Constraints, embedding: list[float] | None, distance: str = ""
) -> str:
    """The standard RETURN with the columns _best_first and a distance sort by."""
    extra_with, extra_return = distance, ", distance_m" if distance else ""
    if embedding is not None:
        extra_with, extra_return = extra_with + VIBE_WITH, extra_return + ", vibe"
    if c.artist:
        extra_with += f",\n     {PLAYS_RANK} AS plays"
        extra_return += ", plays"
    return STANDARD_RETURN.format(extra_with=extra_with, extra_return=extra_return)


def _by_date_or_vibe(
    c: Constraints, params: dict, embedding: list[float] | None
) -> str:
    """The RETURN and the order of a search with no distance."""
    if embedding is not None:
        params["embedding"] = embedding
    return (
        _standard_return(c, embedding)
        + f"ORDER BY {_best_first(c, embedding)}start_at LIMIT $limit"
    )


def build_template_query(
    c: Constraints, embedding: list[float] | None = None
) -> tuple[str, dict]:
    where, params = _constraint_clauses(c)
    params["limit"] = settings.fetch_results_limit
    cypher = (
        "MATCH (e:Event)-[:HOSTED_AT]->(v:Venue)-[:LOCATED_IN]->(c:City)\n"
        "WHERE "
        + "\n  AND ".join(where)
        + "\n"
        + _by_date_or_vibe(c, params, embedding)
    )
    return cypher, params


def _nearby_where(
    c: Constraints, lat: float, lng: float, radius_km: float
) -> tuple[list[str], dict]:
    """The WHERE of a circle: the constraints, a trusted pin, the distance."""
    where, params = _constraint_clauses(c)
    where.insert(0, "v.location IS NOT NULL")
    # A pin the repair sweep flagged as being in the wrong metro area is worse
    # than no pin: it would place the event confidently somewhere it is not.
    # Rows written before the flag existed are NULL and stay trusted.
    where.insert(1, "coalesce(v.geocode_precision, 'venue') <> 'suspect'")
    where.append(
        "point.distance(v.location, point({latitude: $lat, longitude: $lng})) <= $radius_m"
    )
    params.update(lat=lat, lng=lng, radius_m=radius_km * 1000)
    return where, params


def build_count_query(
    c: Constraints, centre: tuple[float, float, float] | None = None
) -> tuple[str, dict]:
    """How many events match: the probe behind a thin answer's suggestion.

    `centre` is (lat, lng, radius_km) for a circle; None counts the template
    shape. No LIMIT and no rows, just the number.
    """
    if centre:
        where, params = _nearby_where(c, *centre)
    else:
        where, params = _constraint_clauses(c)
    cypher = (
        "MATCH (e:Event)-[:HOSTED_AT]->(v:Venue)-[:LOCATED_IN]->(c:City)\n"
        "WHERE " + "\n  AND ".join(where) + "\n"
        "RETURN count(DISTINCT e) AS n"
    )
    return cypher, params


def build_nearby_query(
    c: Constraints,
    lat: float,
    lng: float,
    radius_km: float,
    embedding: list[float] | None = None,
    from_km: float | None = None,
) -> tuple[str, dict]:
    """The circle, nearest first; with a vibe, the closest to it first.

    A search that starts at `from_km` takes that whole ring before anything
    further out, or fifty better fits an hour away would crowd out the town.
    """
    where, params = _nearby_where(c, lat, lng, radius_km)
    params["limit"] = settings.fetch_results_limit
    if embedding is None:
        params["centroid_penalty_m"] = settings.location_centroid_penalty_km * 1000
        order = _best_first(c, None) + (
            "distance_m + CASE WHEN v.geocode_precision = 'city_centroid'\n"
            "                             THEN $centroid_penalty_m ELSE 0 END ASC,\n"
            "         distance_m ASC\n"
        )
    else:
        params.update(embedding=embedding, from_m=(from_km or 0) * 1000)
        order = (
            "($from_m > 0 AND distance_m > $from_m), "
            f"{_best_first(c, embedding)}distance_m\n"
        )
    cypher = (
        "MATCH (e:Event)-[:HOSTED_AT]->(v:Venue)-[:LOCATED_IN]->(c:City)\n"
        "WHERE "
        + "\n  AND ".join(where)
        + "\n"
        + _standard_return(
            c,
            embedding,
            distance=(
                ",\n     point.distance(v.location, point({latitude: $lat, longitude: $lng})) AS distance_m"
            ),
        )
        + f"ORDER BY {order}LIMIT $limit"
    )
    return cypher, params


def ring_cut(
    rows: list[dict], steps: list[float], min_events: int, cap: float
) -> tuple[list[dict], float]:
    """The smallest ring that holds min_events rows, and the rows inside it.

    One read out to the cap, nearest first, and the rings are cut here on the
    distance each row carries: one Aura round trip where there was one per
    ring. Nothing inside the cap is still an answer, from the cap.
    """
    for ring in steps:
        inside = [r for r in rows if r["distance_m"] <= ring * 1000]
        if len(inside) >= min_events:
            return inside, ring
    return rows, cap


def repeats_last(cards: list[EventCard]) -> list[EventCard]:
    """The first night of each show, then its other nights. Every night of a run
    reads the same, so by vibe one show took the first three places (2026-12-29)."""
    seen: set = set()
    first: list[EventCard] = []
    again: list[EventCard] = []
    for card in cards:
        show = (norm(card.name), norm(card.venue or ""))
        (again if show in seen else first).append(card)
        seen.add(show)
    return first + again


def _bare(name: str) -> list[str]:
    return re.findall(r"\w+", norm(name))


def title_note(artist: str, cards: list[EventCard]) -> str | None:
    """A night named after an artist is often a tribute; the reply says so. Not
    when the name is the night's own, whole: "Swing My Friend!" is no tribute."""
    named = sum(
        _bare(card.name) != _bare(artist)
        and not any(norm(artist) in norm(a) for a in card.artists)
        for card in cards
    )
    if not named:
        return None
    return (
        f"{named} of these {len(cards)} only have {artist!r} in the event's name and "
        f"do not list them as playing: say they may be tributes or nights around "
        f"{artist!r}, never that {artist!r} plays there"
    )


def venue_kind_note(kind: str, cards: list[EventCard]) -> str | None:
    """What the reply may say of "clubs" when some venues have no kind on file."""
    word = kind.replace("_", " ")
    known = sum(card.venue_type == kind for card in cards)
    if known == len(cards):
        return None
    first = (
        f"{known} of these {len(cards)} are at a venue filed as a {word} and come first"
        if known
        else f"none of these {len(cards)} is at a venue filed as a {word}"
    )
    return (
        f"{first}; the other venues have no kind on file, the most likely ones first: "
        f"say some venues may not be a {word}, never that all of these are"
    )


# "Something loud" is one word of mood.
_VIBE_FILLER = {
    *("something", "anything", "some", "qualcosa", "algo", "cosa"),
    *("quelque", "chose", "alguna", "di", "de", "d"),
}


def _vibe_words(c: Constraints) -> str | None:
    """What is embedded for a vibe: the user's words, and for a single word the
    line that describes it. "Chill" alone brought club nights named
    like it; the first ten nights of 18 one-word asks fitted 1.17 of 2 by the word
    and 1.56 by a line (2026-12-29). Longer asks did better by their own words."""
    words = [w for w in _bare(c.free_text or "") if w not in _VIBE_FILLER]
    if c.vibe_line and len(words) == 1:
        return c.vibe_line
    return c.free_text


def vibe_note(vibe: str, sorted_by_it: bool) -> str:
    """What the reply may claim about a vibe: an order, never a match. Told only
    "never that the events are X", 5 of 30 replies still said "50 nights for
    dancing"; saying where the words may stand, none of 30 (2026-12-29)."""
    if not sorted_by_it:
        return (
            f"{vibe!r} could not be used to sort these: say they match the rest of "
            f"the ask only"
        )
    return (
        f"none of these events is known to be {vibe!r}: they match the rest of the "
        f"ask and are only sorted, the closest to {vibe!r} first. In the reply "
        f"{vibe!r} may appear only after 'the closest to', in the reply's language; "
        f"call the events just concerts or events, whatever the user asked for"
    )


def offer_wider(ring: float) -> str:
    """The note clause that makes the reply offer the next ring."""
    wider = wider_ring(ring)
    if wider is None:
        return ""
    return f"; offer, in one clause, to look further (up to {wider:g} km)"


# Nominatim answers a place with whatever object carries the name, and for a
# third of the neighbourhoods measured that is the central square rather than
# the district: Lavapiés, Poblenou and Barceloneta all come back as a 10 m box,
# and every landmark (Sagrada Família, Puerta del Sol, Alexanderplatz, Parc
# Güell) is a building or a plaza. Unpadded, those queries can only ever match
# a venue at the exact same coordinate. The floor is the median real
# neighbourhood in the same measurement — 2.8 km diagonal, i.e. a 2 km square —
# so a point-shaped answer is treated as the smallest plausible place.
NAMED_PLACE_MIN_SPAN_KM = 2.0
KM_PER_DEGREE_LAT = 111.32


def pad_bbox(
    bbox: tuple[float, float, float, float],
    min_span_km: float = NAMED_PLACE_MIN_SPAN_KM,
) -> tuple[float, float, float, float]:
    """Grow a box that is smaller than min_span_km on either axis, around its centre."""
    south, north, west, east = bbox
    km_per_degree_lng = KM_PER_DEGREE_LAT * math.cos(math.radians((south + north) / 2))
    if (north - south) * KM_PER_DEGREE_LAT < min_span_km:
        pad = (min_span_km / KM_PER_DEGREE_LAT - (north - south)) / 2
        south, north = south - pad, north + pad
    if km_per_degree_lng > 0 and (east - west) * km_per_degree_lng < min_span_km:
        pad = (min_span_km / km_per_degree_lng - (east - west)) / 2
        west, east = west - pad, east + pad
    return (south, north, west, east)


def build_bbox_query(
    c: Constraints,
    bbox: tuple[float, float, float, float],
    embedding: list[float] | None = None,
) -> tuple[str, dict]:
    """Events inside a geographic box — the named-place leg.

    The city predicate is dropped because the box replaces it: "Kreuzberg" is
    not a City node and never will be, so matching it by name is what returned
    nothing in the first place.

    City-centroid pins are excluded rather than merely ranked down (as NEARBY
    does). A centroid sits inside the bbox of whichever central district
    contains it, so keeping them would put every un-located venue in Berlin
    inside Mitte — a confident wrong answer, not an imprecise one.

    That exclusion cannot rely on the flag alone. Measured against the live
    graph, all six venues sitting on Madrid's centroid are unstamped, and
    trusting NULL the way nearby does put the Metropolitano stadium in
    Malasaña. So the geometry is checked twice, neither test needing the flag:

    - a pin on its own city's stored centre is a fallback; and
    - a pin shared with another venue in the same city is a fallback too,
      whatever it happens to coincide with. This is the one that generalises:
      eight Barcelona venues sat on Nominatim's answer for "barcelona", which
      is 888 m from the City node's own location, so the centre test alone did
      not see them. Two venues cannot share a doorway.
    """
    south, north, west, east = bbox
    where, params = _constraint_clauses(c.model_copy(update={"city": None}))
    where.insert(0, "v.location IS NOT NULL")
    where.insert(1, "coalesce(v.geocode_precision, 'venue') = 'venue'")
    where.append(
        "(c.location IS NULL OR "
        "point.distance(v.location, c.location) > $centroid_collapse_m)"
    )
    # Scoped to the bound city, so this reads one city's venues rather than
    # scanning the label.
    where.append(
        "NOT EXISTS { MATCH (other:Venue)-[:LOCATED_IN]->(c) "
        "WHERE other.location = v.location AND other.uid <> v.uid }"
    )
    where.append("v.location.latitude >= $south AND v.location.latitude <= $north")
    where.append("v.location.longitude >= $west AND v.location.longitude <= $east")
    params.update(
        south=south,
        north=north,
        west=west,
        east=east,
        centroid_collapse_m=CENTROID_COLLAPSE_M,
        limit=settings.fetch_results_limit,
    )
    cypher = (
        "MATCH (e:Event)-[:HOSTED_AT]->(v:Venue)-[:LOCATED_IN]->(c:City)\n"
        "WHERE "
        + "\n  AND ".join(where)
        + "\n"
        + _by_date_or_vibe(c, params, embedding)
    )
    return cypher, params


def build_vector_query(c: Constraints) -> tuple[str, dict]:
    """The events the constraints allow whose text is close to the words: a
    festival the graph does not hold by name, or a vibe with nothing beside it.

    Filtered first, then every one left is scored. Asking the vector index for
    its nearest 20 and filtering those lost whole cities: the 20 nearest of
    14,850 events were over or elsewhere, and "candle-lit jazz" in Barcelona
    came back empty (live, 2026-12-28, docs/plans/done/retrieval-accuracy.md).
    """
    # ponytail: exact scoring grows with the events left. 4,331 in London took
    # 0.5 s and all 11,912 upcoming 1.2 s; past about 50,000 upcoming, an ask
    # with no place needs the index back.
    where, params = _constraint_clauses(c)
    params.update(
        threshold=settings.vector_score_threshold,
        limit=settings.max_results_limit,
    )
    cypher = (
        "MATCH (e:Event)-[:HOSTED_AT]->(v:Venue)-[:LOCATED_IN]->(c:City)\n"
        "WHERE " + "\n  AND ".join(where) + "\n"
        "WITH e, v, c, vector.similarity.cosine(e.embedding, $embedding) AS score\n"
        "WHERE score >= $threshold\n"
        "WITH e, v, c, score ORDER BY score DESC LIMIT $limit\n"
        + STANDARD_RETURN.format(extra_with=", score", extra_return="")
    )
    return cypher, params


# Lookup answers are for a picker, not a listing: ten is a dropdown, and a
# fragment matching more than ten means "keep typing", not "page through".
ENTITY_LOOKUP_LIMIT = 10


def build_venue_search(q: str, city: str | None) -> tuple[str, dict]:
    """Venues whose normalized name contains the typed fragment.

    CONTAINS over `venue_name_norm` is a scan, which is fine at venue counts —
    a venue base large enough to hurt here earns a full-text index first.
    Prefix matches sort ahead so "raz" puts Razzmatazz above Sala Razzmatazz 1.
    """
    cypher = (
        "MATCH (v:Venue)-[:LOCATED_IN]->(c:City)\n"
        "WHERE (v.name_norm CONTAINS $q_norm"
        " OR any(a IN coalesce(v.aliases_norm, []) WHERE a CONTAINS $q_norm))\n"
        + ("AND c.name_norm = $city_norm\n" if city else "")
        + "RETURN v.uid AS uid, v.name AS name, v.venue_type AS venue_type,\n"
        "       v.address AS address, c.name AS city,\n"
        "       v.capacity AS capacity, v.description AS description,\n"
        "       v.image_url AS image_url\n"
        "ORDER BY v.name_norm STARTS WITH $q_norm DESC, v.name\n"
        f"LIMIT {ENTITY_LOOKUP_LIMIT}"
    )
    params: dict = {"q_norm": norm(q)}
    if city:
        params["city_norm"] = norm(city)
    return cypher, params


def build_artist_search(q: str) -> tuple[str, dict]:
    """Artists whose normalized name contains the typed fragment."""
    cypher = (
        "MATCH (a:Artist)\n"
        "WHERE a.name_norm CONTAINS $q_norm\n"
        "OPTIONAL MATCH (a)-[:HAS_GENRE]->(g:Genre)\n"
        "OPTIONAL MATCH (a)-[:BASED_IN]->(bc:City)\n"
        "RETURN a.uid AS uid, a.name AS name, a.description AS description,\n"
        "       a.image_url AS image_url,\n"
        "       [x IN collect(DISTINCT g.name) WHERE x IS NOT NULL] AS genres,\n"
        "       head([x IN collect(DISTINCT bc.name) WHERE x IS NOT NULL]) AS city\n"
        "ORDER BY a.name_norm STARTS WITH $q_norm DESC, a.name\n"
        f"LIMIT {ENTITY_LOOKUP_LIMIT}"
    )
    return cypher, {"q_norm": norm(q)}


# The by-uid twins of the two searches above. A claim names a uid, not a name
# fragment, so the gateway needs to ask "does this exist, and what is it
# actually called" before recording that an organization speaks for it - the
# claim's display name has to come from the graph rather than from whatever the
# client typed. Same contract as build_uid_query: unknown uids come back as
# nothing, because a stale pointer is not a bad request.


def build_venues_by_uid(uids: list[str]) -> tuple[str, dict]:
    """Venues for a known set of uids - a lookup, not a search."""
    cypher = (
        "MATCH (v:Venue)-[:LOCATED_IN]->(c:City)\n"
        "WHERE v.uid IN $uids\n"
        "RETURN v.uid AS uid, v.name AS name, v.venue_type AS venue_type,\n"
        "       v.address AS address, c.name AS city,\n"
        "       v.capacity AS capacity, v.description AS description,\n"
        "       v.image_url AS image_url"
    )
    return cypher, {"uids": uids}


def build_artists_by_uid(uids: list[str]) -> tuple[str, dict]:
    """Artists for a known set of uids."""
    cypher = (
        "MATCH (a:Artist)\n"
        "WHERE a.uid IN $uids\n"
        "OPTIONAL MATCH (a)-[:HAS_GENRE]->(g:Genre)\n"
        "OPTIONAL MATCH (a)-[:BASED_IN]->(bc:City)\n"
        "RETURN a.uid AS uid, a.name AS name, a.description AS description,\n"
        "       a.image_url AS image_url,\n"
        "       [x IN collect(DISTINCT g.name) WHERE x IS NOT NULL] AS genres,\n"
        "       head([x IN collect(DISTINCT bc.name) WHERE x IS NOT NULL]) AS city"
    )
    return cypher, {"uids": uids}


# A saved list is fetched by uid in one call. The cap is protocol, not tuning:
# it bounds the query string the gateway forwards and the rows one request can
# pull. Anything longer is the client's to page through.
EVENT_LOOKUP_MAX_UIDS = 50


def build_uid_query(uids: list[str]) -> tuple[str, dict]:
    """Cards for a known set of event uids — a lookup, not a search.

    No status, no date and no location predicate, unlike every other builder
    here. Those answer "what is on"; this answers "what did I put aside", and a
    saved event that was cancelled or has already happened is still the thing
    somebody saved. Filtering it out would make a card vanish from the list
    with no explanation, which is worse than a card showing a past date.

    `e.uid` is backed by the event_uid uniqueness constraint, so the IN is an
    index seek rather than a label scan.
    """
    cypher = (
        "MATCH (e:Event)-[:HOSTED_AT]->(v:Venue)-[:LOCATED_IN]->(c:City)\n"
        "WHERE e.uid IN $uids\n"
        + STANDARD_RETURN.format(extra_with="", extra_return="")
        + "ORDER BY start_at"
    )
    return cypher, {"uids": uids}


def rows_to_cards(rows: list[dict]) -> list[EventCard]:
    """Standard-shape rows → EventCards. Distance arrives in meters."""
    cards = []
    for row in rows:
        distance_m = row.get("distance_m")
        # A pin the repair sweep flagged as being in the wrong metro area is
        # not sent at all. Nearby already refuses to match on one, but the
        # template and vector legs have no location predicate, so this is where
        # the guarantee has to hold: the card keeps its event and loses its map.
        # A city-centroid pin goes the same way, and so does a "venue" that is
        # only the city's own name (owner, 2026-10-15): drawn, every such night
        # stacks on one spot in the middle of town and reads as a venue with
        # twenty gigs. The card keeps its precision, so it can still say the
        # address was not stated.
        precision = row.get("geocode_precision")
        venue, city = row.get("venue"), row.get("city")
        unplaced = precision in ("suspect", "city_centroid") or (
            bool(venue) and bool(city) and norm(venue) == norm(city)
        )
        cards.append(
            EventCard(
                uid=row.get("uid") or "",
                name=row.get("name") or "",
                artists=[a for a in (row.get("artists") or []) if a],
                # The event's own genres; an event the page gave none borrows
                # its artists' (owner, 2026-10-10).
                genres=sorted(
                    g
                    for g in (row.get("event_genres") or row.get("artist_genres") or [])
                    if g
                ),
                format=row.get("format"),
                group=row.get("event_group"),
                venue=row.get("venue"),
                venue_uid=row.get("venue_uid"),
                venue_address=row.get("venue_address"),
                venue_type=row.get("venue_type"),
                city=row.get("city"),
                start_at=row.get("start_at"),
                timezone=row.get("timezone"),
                start_time_known=row.get("start_time_known"),
                price_min=row.get("price_min"),
                price_max=row.get("price_max"),
                price_currency=row.get("price_currency"),
                description=row.get("description"),
                ticket_url=row.get("ticket_url"),
                lat=None if unplaced else row.get("lat"),
                lng=None if unplaced else row.get("lng"),
                geocode_precision=precision,
                source=row.get("source") or "unknown",
                source_url=row.get("source_url"),
                source_domain=row.get("source_domain"),
                claimed=bool(row.get("claimed")),
                distance_km=round(distance_m / 1000, 2)
                if distance_m is not None
                else None,
            )
        )
    return cards


@dataclass
class Outcome:
    cards: list[EventCard] = field(default_factory=list)
    cypher: str | None = None
    error: str | None = None
    # How the rows were found, when that is not what the user literally asked
    # for. Reaches the composer so it does not overstate the match.
    note: str | None = None
    # The graph could not be reached at all (Aura paused, DNS gone). Not the
    # same as an error the composer can talk around, like a missing location.
    unavailable: bool = False
    # The ring a distance search answered from, in km: the reply names it and
    # the chat offers the next one. None when the search had no centre.
    within_km: float | None = None


class Executor:
    def __init__(self, neo4j_client, embed_fn, geocoder=None):
        """
        Args:
            neo4j_client: read-access client with execute_read(cypher, params).
            embed_fn: text → embedding vector (for the vector leg).
            geocoder: resolves a named place to a bounding box when the city
                template finds nothing. Omitted → the fallback never runs.
        """
        self.neo4j = neo4j_client
        self.embed = embed_fn
        self.geocoder = geocoder

    def execute(
        self,
        plan: ExecutionPlan,
        location: dict | None = None,
    ) -> Outcome:
        vibe = plan.constraints.free_text
        kind = plan.constraints.venue_type
        embedding = None
        if plan.kind in (PlanKind.TEMPLATE, PlanKind.NEARBY):
            if words := _vibe_words(plan.constraints) or UNTYPED_LIKE.get(kind or ""):
                try:
                    embedding = self.embed(words)
                except Exception as e:  # noqa: BLE001 - the search stands unsorted
                    logger.warning(f"Vibe {words!r} not embedded: {e}")
            outcome = self._execute(plan, location, embedding)
            outcome = self._widen_genre(plan, outcome, location, embedding)
            if vibe and embedding is not None:
                outcome.cards = repeats_last(outcome.cards)
            if artist := plan.constraints.artist:
                if note := title_note(artist, outcome.cards):
                    outcome.note = f"{outcome.note}; {note}" if outcome.note else note
            if kind in UNTYPED_LIKE:
                outcome.cards.sort(key=lambda card: card.venue_type != kind)
                if note := venue_kind_note(kind, outcome.cards):
                    outcome.note = f"{outcome.note}; {note}" if outcome.note else note
            if vibe and outcome.cards:
                note = vibe_note(vibe, sorted_by_it=embedding is not None)
                outcome.note = f"{outcome.note}; {note}" if outcome.note else note
        else:
            outcome = self._execute(plan, location)
        left_out = _left_out_genres_note(plan.constraints, outcome.cards)
        if left_out and not outcome.error:
            outcome.note = f"{outcome.note}; {left_out}" if outcome.note else left_out
        after, before = plan.constraints.start_after, plan.constraints.start_before
        if (after or before) and not outcome.error:
            # The hour filter also drops every listing with no start time
            # (121 upcoming on 2026-10-14), which the reply has to own.
            if after and before:
                window = f"between {after} and {before}"
            else:
                window = f"at or after {after}" if after else f"before {before}"
            note = (
                f"only events with a known start time {window} are shown; "
                f"listings with no time were left out"
            )
            outcome.note = f"{outcome.note}; {note}" if outcome.note else note
        return outcome

    def _widen_genre(
        self,
        plan: ExecutionPlan,
        outcome: Outcome,
        location: dict | None,
        embedding: list[float] | None = None,
    ) -> Outcome:
        """A thin genre answer also takes the genres the graph scores close.

        "rock in Torino" finding two events is better answered with the punk
        and alternative gigs beside them than with two cards, as long as the
        reply says which are which. The asked genre stays in the filter, so
        nothing the narrow search found is lost; the wider answer is kept only
        when it adds events. NEAR edges come from `scripts/genre_tree.py`.
        """
        c = plan.constraints
        if (
            not c.genre
            or c.near_genres
            or outcome.error
            or len(outcome.cards) >= settings.location_min_events
        ):
            return outcome
        try:
            # ponytail: exact slug only, so "punk" (the graph holds "punk-rock")
            # does not widen; add a NEAR lookup by slug parts if that shows up.
            rows = self.neo4j.execute_read(
                "MATCH (g:Genre)-[n:NEAR]->(o:Genre) WHERE g.slug IN $genres\n"
                "RETURN o.slug AS slug, max(n.score) AS score ORDER BY score DESC",
                {"genres": genre_family(c.genre)},
            )
        except Exception as e:  # noqa: BLE001 - the narrow answer still stands
            logger.warning(f"NEAR lookup failed: {e}")
            return outcome
        near = [r["slug"] for r in rows if not is_left_out(r["slug"], c.not_genres)]
        if not near:
            return outcome
        wide_plan = ExecutionPlan(plan.kind, c.model_copy(update={"near_genres": near}))
        wide = self._execute(wide_plan, location, embedding)
        if len(wide.cards) <= len(outcome.cards):
            return outcome
        names = ", ".join(s.replace("-", " ") for s in near)
        note = (
            f"few {c.genre!r} events, so close genres were added ({names}); each "
            f"card lists its genres: say which events are {c.genre!r} and which "
            f"are a close genre"
        )
        wide.note = f"{wide.note}; {note}" if wide.note else note
        return wide

    def _execute(
        self,
        plan: ExecutionPlan,
        location: dict | None = None,
        embedding: list[float] | None = None,
    ) -> Outcome:
        try:
            if plan.kind == PlanKind.TEMPLATE:
                cypher, params = build_template_query(plan.constraints, embedding)
                rows = self.neo4j.execute_read(cypher, params)
                best = Outcome(rows_to_cards(rows), cypher)
                if not rows:
                    best = (
                        self._execute_named_place(plan.constraints, embedding) or best
                    )
                # "near X" (radius_km set) always looks around X; a city whose
                # own nights matched looks 20 km out (owner, 2026-11-12: the
                # towns around it belong in the answer); any other place only
                # when it came back thin (owner, 2026-10-09).
                c = plan.constraints
                from_km = (
                    settings.city_default_radius_km
                    if rows and c.city and not c.radius_km
                    else None
                )
                if (
                    c.radius_km
                    or from_km
                    or len(best.cards) < settings.location_min_events
                ):
                    around = self._execute_around_place(c, from_km, embedding)
                    if around and (
                        c.radius_km
                        or len(around.cards) > len(best.cards)
                        or (from_km and len(around.cards) == len(best.cards))
                    ):
                        return around
                return best

            if plan.kind == PlanKind.NEARBY:
                return self._execute_nearby(plan.constraints, location, embedding)

            cypher, params = build_vector_query(plan.constraints)
            params["embedding"] = self.embed(
                plan.constraints.free_text or plan.constraints.query_text or ""
            )
            return Outcome(
                rows_to_cards(self.neo4j.execute_read(cypher, params)), cypher
            )
        except Exception as e:
            logger.error(f"Execution failed for {plan.kind}: {e}")
            return Outcome(
                error=str(e),
                unavailable=isinstance(e, (ServiceUnavailable, SessionExpired)),
            )

    def _execute_named_place(
        self, c: Constraints, embedding: list[float] | None = None
    ) -> Outcome | None:
        """Second chance for a place that is not a City node.

        The classifier puts every named place in `city`, so "techno in
        Kreuzberg" asks for a City whose name is Kreuzberg and gets nothing.
        Geocoding it yields a bounding box, and the box is a filter the graph
        can answer. This runs only after the template returned zero rows, so
        the common case — a real city with events — pays nothing for it.

        Returns None when the fallback does not apply or finds nothing, leaving
        the caller's empty result (and its cypher) as the answer.
        """
        if self.geocoder is None or not c.city:
            return None
        place = self.geocoder.geocode(c.city)
        if place is None or place.bbox is None:
            return None
        diagonal = place.bbox_diagonal_km()
        if diagonal is None or diagonal > settings.named_place_max_diagonal_km:
            # A region or a country resolves to a box big enough to contain the
            # whole graph, at which point "in X" has stopped filtering anything.
            logger.info(
                f"Named-place fallback skipped for {c.city!r}: "
                f"{place.display_name!r} spans {diagonal:.0f} km"
            )
            return None
        cypher, params = build_bbox_query(c, pad_bbox(place.bbox), embedding)
        rows = self.neo4j.execute_read(cypher, params)
        if not rows:
            return None
        logger.info(
            f"Named-place fallback matched {c.city!r} to {place.display_name!r} "
            f"({diagonal:.1f} km across): {len(rows)} events"
        )
        # The box is padded to a minimum span and a neighbourhood has no hard
        # edge anyway, so some of these are near the place rather than in it.
        # The composer is told, because "events in Barceloneta" is a claim the
        # retrieval cannot actually make.
        return Outcome(
            rows_to_cards(rows),
            cypher,
            note=(
                f"{c.city!r} is not a city in the graph; these were found in the "
                f"area around it, so some may be just outside it"
            ),
        )

    def _execute_around_place(
        self,
        c: Constraints,
        from_km: float | None = None,
        embedding: list[float] | None = None,
    ) -> Outcome | None:
        """Widen around a named place: "near Bergamo" finds the gig in Ponteranica.

        The point is the graph's own City centre when the place is a city we
        hold, else Nominatim's; never the model's. Nominatim alone is not enough:
        it answers "Bergamo" with the province, 98 km across, centred off the
        city. The same radius steps as "near me" grow from the point until there
        are enough events, and the place's own filter is dropped since the circle
        replaces it. A region-sized place, or one with no extent to judge its size
        by, is refused: 50 km around the middle of Lombardy is not "in Lombardy".
        `from_km` skips the rings under it.
        """
        if not c.city:
            return None
        point = self.point_of(c.city)
        if point is None:
            return None
        circle = c.model_copy(update={"city": None, "country_code": None})
        found = self._rings(circle, *point, from_km, embedding)
        if not found.cards:
            return None
        found.note = (
            f"searched within {found.within_km:g} km of {c.city!r}"
            f"{'' if _best_first(c, embedding) else ', nearest first'}, so some events are in nearby towns: say so, and say which town"
            + offer_wider(found.within_km)
        )
        return found

    def point_of(self, city: str) -> tuple[float, float] | None:
        """Where a named place is: the graph's own City centre when we hold
        it, else Nominatim's point; a region-sized answer is refused."""
        found = self.neo4j.execute_read(
            "MATCH (c:City {name_norm: $city_norm}) WHERE c.location IS NOT NULL\n"
            "RETURN c.location.latitude AS lat, c.location.longitude AS lng LIMIT 1",
            {"city_norm": norm(city)},
        )
        if found:
            return found[0]["lat"], found[0]["lng"]
        if self.geocoder is None:
            return None
        place = self.geocoder.geocode(city)
        diagonal = place.bbox_diagonal_km() if place else None
        if (
            place is None
            or diagonal is None
            or diagonal > settings.named_place_max_diagonal_km
        ):
            return None
        return place.lat, place.lng

    def home_location(self, home_place: str) -> dict | None:
        """The user's home place as the location nobody shared (owner,
        2026-10-18, docs/plans/done/user-places.md): the same shape the chat sends,
        marked so the notes say whose place it is."""
        try:
            point = self.point_of(home_place)
        except Exception as e:  # noqa: BLE001 - a home place never fails the turn
            logger.warning(f"Home place {home_place!r} not located: {e}")
            return None
        if point is None:
            return None
        return {
            "latitude": point[0],
            "longitude": point[1],
            "city": home_place,
            "home": True,
        }

    def _execute_nearby(
        self,
        c: Constraints,
        location: dict | None,
        embedding: list[float] | None = None,
    ) -> Outcome:
        if not location:
            return Outcome(error="nearby search requested without a location")
        found = self._rings(
            c, location["latitude"], location["longitude"], embedding=embedding
        )
        # The reply names the ring (owner, 2026-10-14): "within 3 km" is the
        # difference between a street and a city, and each card only prints
        # its own distance.
        inside = "these are within" if found.cards else "nothing within"
        where = (
            f"their home place {location['city']!r}"
            if location.get("home")
            else "the user's position"
        )
        found.note = (
            f"searched around {where}: {inside} {found.within_km:g} km"
            f"{'' if _best_first(c, embedding) else ', nearest first'}; say the distance"
            + offer_wider(found.within_km)
        )
        return found

    def _rings(
        self,
        c: Constraints,
        lat: float,
        lng: float,
        from_km: float | None = None,
        embedding: list[float] | None = None,
    ) -> Outcome:
        """Nearest (or closest to the vibe) first, inside the smallest ring that holds enough events.

        An explicit radius is one ring and never grows. Otherwise one read goes
        out to the cap and `ring_cut` picks the ring, 1, 2, 3, 5, 10 km..., so
        a dense centre answers from the street and a quiet town from the region.
        """
        cap = settings.location_radius_steps[-1]
        if c.radius_km:
            ring = min(c.radius_km, cap)
            cypher, params = build_nearby_query(c, lat, lng, ring, embedding)
            rows = self.neo4j.execute_read(cypher, params)
        else:
            cypher, params = build_nearby_query(c, lat, lng, cap, embedding, from_km)
            rows, ring = ring_cut(
                self.neo4j.execute_read(cypher, params),
                [s for s in settings.location_radius_steps if s >= (from_km or 0)],
                settings.location_min_events,
                cap,
            )
        return Outcome(rows_to_cards(rows), cypher, within_km=ring)

    def alternatives(
        self,
        c: Constraints,
        kind: PlanKind,
        location: dict | None,
        profile: Profile | None = None,
    ) -> list[str]:
        """What a thin answer could widen into, counted: "3 after 2026-10-19".

        One count per constraint the ask carried, dropped one at a time, so the
        reply suggests only what the graph can deliver (owner, 2026-10-10: "no
        rock in Torino this week; 3 next week", never a blind suggestion). A
        ring is only widened when the user pinned one: left alone, the rings
        already reach the cap before an answer comes back thin. The user's own
        places and liked genres are counted too (docs/plans/done/user-places.md), so the
        reply can say "nothing in Bergamo; 4 in Torino".
        """
        cap = settings.location_radius_steps[-1]
        centre = None
        if kind == PlanKind.NEARBY:
            if not location:
                return []
            centre = (location["latitude"], location["longitude"])
        variants: list[tuple[str, Constraints]] = []
        # A day is that day (owner, 2026-10-18: Saturday is not the weekend);
        # thin, it is counted over its weekend and its week before "after".
        for label, date_from, date_to in widen_day(c.date_from, c.date_to):
            variants.append(
                (
                    label,
                    c.model_copy(update={"date_from": date_from, "date_to": date_to}),
                )
            )
        if c.date_to:
            variants.append(
                (
                    f"after {c.date_to[:10]}",
                    c.model_copy(update={"date_from": c.date_to, "date_to": None}),
                )
            )
        if c.genre:
            variants.append(
                ("any genre", c.model_copy(update={"genre": None, "near_genres": []}))
            )
        if c.not_genres:
            variants.append(
                (
                    f"with {' and '.join(c.not_genres)} included",
                    c.model_copy(update={"not_genres": []}),
                )
            )
        # A venue or artist the resolver could not match is the likeliest
        # reason for an empty answer, and the way out is the place itself.
        if c.venue:
            variants.append(("any venue", c.model_copy(update={"venue": None})))
        if c.venue_type:
            variants.append(
                ("any kind of venue", c.model_copy(update={"venue_type": None}))
            )
        if c.artist:
            variants.append(("any artist", c.model_copy(update={"artist": None})))
        if c.group:
            variants.append(("any festival", c.model_copy(update={"group": None})))
        if c.start_after or c.start_before:
            variants.append(
                (
                    "any start time",
                    c.model_copy(update={"start_after": None, "start_before": None}),
                )
            )
        if c.price_max is not None:
            variants.append(("any price", c.model_copy(update={"price_max": None})))
        if centre and c.radius_km and c.radius_km < cap:
            variants.append(
                (f"within {cap:g} km", c.model_copy(update={"radius_km": cap}))
            )
        # The user's own places, as whole towns rather than rings, so they are
        # counted by name whatever leg the ask ran on; the one asked for, or
        # the home a near-me search already ran from, is not repeated.
        towns: list[tuple[str, Constraints]] = []
        if profile:
            asked = norm(c.city) if c.city else None
            searched_home = bool(location and location.get("home"))
            for place in profile.places:
                if norm(place) == asked or (
                    searched_home and place == profile.home_place
                ):
                    continue
                what = "home" if place == profile.home_place else "a usual place"
                towns.append(
                    (
                        f"in {place} ({what})",
                        c.model_copy(
                            update={
                                "city": place,
                                "country_code": None,
                                "venue": None,
                                "near_me": False,
                                "radius_km": None,
                            }
                        ),
                    )
                )
            # The liked genres the ask did not already carry, named the way
            # "any genre" is, so the count sits next to its own word. Live, a
            # thin "techno" answer had only "8 any genre" and the reply called
            # them jazz because the user likes jazz (replay, 2026-10-20).
            asked_genre = genre_slug(c.genre) if c.genre else None
            liked = [
                g
                for g in profile.interests
                if g != asked_genre and not is_left_out(g, c.not_genres)
            ]
            if liked:
                which = "a genre they like" if len(liked) == 1 else "genres they like"
                variants.append(
                    (
                        f"{' or '.join(liked)} ({which})",
                        c.model_copy(
                            update={"genre": liked[0], "near_genres": liked[1:]}
                        ),
                    )
                )
        found = []
        for label, variant in variants + towns:
            inside_ring = centre and (label, variant) not in towns
            circle = (
                (*centre, min(variant.radius_km or cap, cap)) if inside_ring else None
            )
            cypher, params = build_count_query(variant, circle)
            try:
                rows = self.neo4j.execute_read(cypher, params)
            except Exception as e:  # noqa: BLE001 - a suggestion never fails the turn
                logger.warning(f"Alternative count failed: {e}")
                continue
            found.append(f"{rows[0]['n'] if rows else 0} {label}")
        return found
