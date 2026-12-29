"""Resolver — the names in the ask, checked against the graph.

The classifier says which word is the city, the venue and the artist; this
reads each against the names the graph holds, so "razmatazz" reaches
Razzmatazz, "choruslife" reaches Chorus Life Arena and "Marsella" reaches
Marseille (feedback thread name-spelling). Code, not a model call: the lists
are short (225 cities, 2,271 venues, 14,332 artists on 2026-12-29) and difflib from
the stdlib is enough for a misspelling. A correction is a note for the reply
and travels back in search.context with the graph's spelling; a name nothing
matches is a note too, so the reply says that rather than "nothing found".

A bare venue name the model filed as the city ("the hiroshima tonight",
"all'Hiroshima") is read against the venues first, before Nominatim turns it
into Hiroshima, Japan (docs/plans/done/name-clarifier.md, owner 2026-10-18).
"""

import difflib
import re

from laiive_shared.normalize import canonical_city_name, norm
from loguru import logger

from .classifier import Classification, Constraints, Profile, named_format

# "bergmao" scores Bergamo 0.86 and "marsella" Marseille 0.82; "lecco" scores
# Lecce 0.80, which is why a city is asked of Nominatim before it is fuzzed.
CUTOFF = 0.8
# "ogr torino" scored "cpg torino" 0.80 on the shared city word alone (live,
# 2026-10-18). A hit whose first words are not themselves close has to be
# this close as a whole.
FIRST_WORD_CUTOFF = 0.9
# How far a name may be from what the graph holds and still be shown to the
# clarifier as a candidate: "hiro mon amour" scores "hiroshima mon amour"
# 0.85 and is refused above; the clarifier reads it as the same name.
NEAR = 0.6

# A leading article is not part of the name people type: "molotof" scored
# "le molotov" 0.70 and "molotov" 0.86 (live, 2026-10-14).
ARTICLE = re.compile(r"^(the|le|la|les|l'|el|los|las|il|lo|gli|i|der|die|das)\s+")
# Words that carry no name, for the word-set rung below; anything under three
# letters (de, i, of, la, el, di...) is dropped before this list is read.
FILLER = {"the", "and", "del", "les", "los", "las", "gli", "der", "die", "das", "dels"}


def _core(name: str) -> str:
    return ARTICLE.sub("", norm(name))


def _ratio(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b).ratio()


def closest(asked: str, names: list[str]) -> tuple[str | None, str]:
    """The graph's spelling for `asked`, and how it was found.

    "exact" and "contains" are what the executor already matches, so they
    need no correction; "squeezed" (spaces ignored) and "close" (difflib) are
    the ones the executor would miss, so the caller rewrites the field.
    """
    key = _core(asked)
    by_norm = {_core(n): n for n in names if n}
    if key in by_norm:
        return by_norm[key], "exact"
    if contains := [n for k, n in by_norm.items() if key in k]:
        return min(contains, key=len), "contains"
    squeezed = key.replace(" ", "")
    if squeezed and (
        hits := [n for k, n in by_norm.items() if squeezed in k.replace(" ", "")]
    ):
        return min(hits, key=len), "squeezed"
    # Word order is the user's, not the graph's: "girona fires" is Fires de
    # Girona (owner, 2026-10-26). Every real word of the ask is a word of the
    # name; a one-word ask is "contains" above, so this is for two or more.
    words = {w for w in key.split() if len(w) >= 3 and w not in FILLER}
    if len(words) >= 2 and (
        hits := [n for k, n in by_norm.items() if words <= set(k.split())]
    ):
        return min(hits, key=len), "words"
    for close in difflib.get_close_matches(key, list(by_norm), n=1, cutoff=CUTOFF):
        first_words_apart = _ratio(key.split()[0], close.split()[0]) < CUTOFF
        if first_words_apart and _ratio(key, close) < FIRST_WORD_CUTOFF:
            break
        return by_norm[close], "close"
    return None, "none"


def same_name(asked: str, name: str) -> bool:
    """Whether a graph name can be the typed one: a shorter or longer form
    of the same first word ("hiro mon amour" for Hiroshima Mon Amour, "molotov
    club" for Le Molotov) or a near-exact spelling. "velluto nero" is not
    "vetro nero", however close difflib finds them; the clarifier picks only
    inside this line."""
    a, b = _core(asked).split(), _core(name).split()
    if not a or not b:
        return False
    first_a, first_b = a[0], b[0]
    shared = min(len(first_a), len(first_b)) >= 3 and (
        first_a.startswith(first_b) or first_b.startswith(first_a)
    )
    return shared or _ratio(" ".join(a), " ".join(b)) >= FIRST_WORD_CUTOFF


def title_regex(name: str) -> str:
    """Matches an event's name_norm that says this name as whole words: "low" is
    not in "slow", and "queen" is in "candlelight: queen & the beatles"."""
    words = re.escape(norm(name))
    return rf"(?s).*(?<![\p{{L}}\p{{N}}]){words}(?![\p{{L}}\p{{N}}]).*"


TONIGHT = re.compile(
    r"\b(now|today|tonight|adesso|ora|oggi|stasera|stanotte|ahora|hoy|esta noche|"
    r"ara|avui|aquesta nit|maintenant|aujourd|ce soir)\b",
    re.IGNORECASE,
)


def number_name(message: str, venues: list[dict]) -> dict | None:
    """The venue with a number in its name that the message says, spaces aside.

    "Concerti al dieci 10 a Bergamo" is the bar Dieci10, and the model read ten
    o'clock 8 times in 8 (live, 2026-12-29). The town after the name is not
    needed: "Dieci10 Bergamo" is "dieci 10"."""
    said = norm(message)
    for row in venues:
        parts = re.findall(r"\d+|[^\W\d]+", _without(row["name"], row["city"]))
        letters = "".join(p for p in parts if not p.isdigit())
        if len(letters) < 3 or not any(p.isdigit() for p in parts):
            continue
        if re.search(rf"\b{r'[^\w]*'.join(parts)}\b", said):
            return row
    return None


def _without(name: str, city: str) -> str:
    """The venue without the city the user put after it: "OGR Torino" → "ogr"."""
    bare = re.sub(rf"\b{re.escape(norm(city))}\b", " ", norm(name))
    return " ".join(bare.split())


class Resolver:
    def __init__(self, neo4j_client, geocoder=None):
        self.neo4j = neo4j_client
        # Shared with the executor, so an exonym looked up here is already
        # cached when the named-place fallback asks for it.
        self.geocoder = geocoder

    def resolve(
        self, c: Classification, places: Profile | None = None, message: str = ""
    ) -> list[str]:
        """Correct the names in place; return the notes the reply needs.
        `message` is read for a venue whose name holds a number.
        `places` is the user's profile: its towns rank first when a name could
        be in several (docs/plans/done/user-places.md)."""
        notes: list[str] = []
        towns = {norm(p) for p in places.places} if places else set()
        for q in c.sub_queries:
            try:
                if (q.start_after or q.start_before) and not (q.venue or q.artist):
                    if row := number_name(message, self._venue_rows(q.city)):
                        # With a town, that town's branch and no other.
                        bare = _without(row["name"], row["city"])
                        q.venue = row["name"] if q.city else bare
                        q.start_after = q.start_before = None
                        if q.when in ("now", "tonight") and not TONIGHT.search(message):
                            # The misread hour brought its evening along.
                            q.when = q.date_from = q.date_to = None
                notes.extend(self._resolve_one(q, towns))
            except Exception as e:  # noqa: BLE001 - a check never fails the turn
                logger.warning(f"Resolver skipped a sub-query: {e}")
        return notes

    def _names(self, cypher: str) -> list[str]:
        """One row that holds the whole list. A row per name costs the driver
        Python time on each: 14,332 artists took 1.7 s against 0.25, and six
        turns at once ran into the read timeout, so the check was skipped
        (2026-12-29)."""
        return self.neo4j.execute_read(cypher)[0]["names"]

    def _resolve_one(
        self, q: Constraints, towns: frozenset[str] | set[str] = frozenset()
    ) -> list[str]:
        notes: list[str] = []
        if q.city:
            cities = self._names("MATCH (c:City) RETURN collect(c.name) AS names")
            if not q.venue and norm(q.city) not in {norm(c) for c in cities}:
                # The place the user named is a venue, not a town. The venue's
                # own city is left to the graph: a scoped search would miss a
                # venue the graph holds twice under two towns (plans/dedup.md).
                venue, city, how = self._venue_as_place(q.city, towns)
                # (the user's own towns were read first, docs/plans/done/user-places.md)
                # A misspelling counts only when no real place has that name.
                if venue and (how != "close" or not self._local_name(q.city)):
                    notes.append(
                        f"read {q.city!r} as the venue {venue!r} in {city}; confirm it in passing"
                    )
                    q.venue, q.city = venue, None
                    q.near_me = False
        if q.city:
            asked = q.city
            note = self._city(q, cities)
            if note:
                notes.append(note)
            q.not_cities = [
                q.city if norm(town) == norm(asked) else town for town in q.not_cities
            ]
        if q.venue or q.artist or q.group:
            venues, artists = self._venues(q.city), self._artists()
        if q.group:
            notes.extend(self._group(q, venues, artists))
        if q.venue:
            name, note = self._entity("venue", q.venue, venues, q.city)
            if name:
                q.venue = name
                if closest(name, artists)[1] == "exact":
                    # An act and a venue of one name: the clarifier reads
                    # which one the message means.
                    q.doubts.append(self._doubt("venue", name, q.city, towns=towns))
            elif not q.group and (group := self._group_name(q.venue)):
                # "what's on at Club to Club?": a festival after "at".
                note = (
                    f"read {q.venue!r} as the festival {group!r}; confirm it in passing"
                )
                q.group, q.venue = group, None
            elif (
                not q.artist
                and closest(q.venue, artists)[1] != "exact"
                and self._in_a_title(q.venue, q.city)
            ):
                # A series sounds like a place: "The Jazz Room" in Barcelona.
                note = (
                    f"no venue is called {q.venue!r}, but events are: confirm in "
                    f"passing that these have it in their name"
                )
                q.artist, q.venue = q.venue, None
            elif not q.artist and (other := closest(q.venue, artists)[0]):
                # The model guesses the kind of a name it does not know
                # (prompt v12); the graph knows it under the other one.
                note = (
                    f"read {q.venue!r} as the artist {other!r}; confirm it in passing"
                )
                q.artist, q.venue = other, None
            else:
                where = f" in {q.city}" if q.city else ""
                note = f"no venue called {q.venue!r} is known{where}; say so"
                q.doubts.append(self._doubt("venue", q.venue, q.city, note, towns))
            if note:
                notes.append(note)
        if q.artist and q.genre:
            # "swing my friend milano": the model took the first word of the
            # night's own name for its genre (live, 4 of 4, 2026-12-29).
            whole = f"{q.genre.replace('-', ' ')} {q.artist}"
            if self._in_a_title(whole, q.city):
                q.artist, q.genre = whole, None
        if q.artist:
            name, note = self._entity("artist", q.artist, artists)
            titled = (note or not name) and self._in_a_title(q.artist)
            if name and note and titled:
                # Typed as the titles spell it, so it is no misspelling.
                note = None
            elif name:
                q.artist = name
            elif not q.group and (group := self._group_name(q.artist)):
                note = f"read {q.artist!r} as the festival {group!r}; confirm it in passing"
                q.group, q.artist = group, None
            elif not q.venue and (other := closest(q.artist, venues)[0]):
                note = (
                    f"read {q.artist!r} as the venue {other!r}; confirm it in passing"
                )
                q.venue, q.artist = other, None
                # A venue is a place (classifier.enforce): live, "the hiroshima
                # tonight" came as an artist near me and searched 50 km around
                # Bergamo for a Torino club (replay, 2026-10-19).
                q.near_me = False
            elif titled:
                # "Candlelight: Coldplay" is filed under its quartet, or under
                # nobody (docs/plans/done/retrieval-accuracy.md, step 4b).
                note = None
            else:
                note = f"no artist called {q.artist!r} is known; say so"
                q.doubts.append(self._doubt("artist", q.artist, q.city, note, towns))
            if note:
                notes.append(note)
        if q.artist and named_format(q.genre or "") == "tribute":
            # "A Queen tribute": the name finds it. 58 of the 87 upcoming nights
            # with Queen in their name are not marked as a tribute (2026-12-29).
            q.genre = None
        return notes

    def _in_a_title(self, asked: str, city: str | None = None) -> bool:
        """Whether an event still to come says this name in its own."""
        return bool(
            self.neo4j.execute_read(
                "MATCH (e:Event)-[:HOSTED_AT]->(:Venue)-[:LOCATED_IN]->(c:City)\n"
                "WHERE e.status = 'scheduled' AND e.start_at >= datetime()\n"
                "  AND ($city_norm IS NULL OR c.name_norm = $city_norm)\n"
                "  AND e.name_norm =~ $title\n"
                "RETURN e.uid AS uid LIMIT 1",
                {
                    "title": title_regex(asked),
                    "city_norm": norm(city) if city else None,
                },
            )
        )

    def _group_name(self, asked: str) -> str | None:
        """The group a name or an alias names ("C2C" is Club to Club), as
        the graph spells it."""
        by_name: dict[str, str] = {}
        for row in self.neo4j.execute_read(
            "MATCH (g:EventGroup) RETURN g.name AS name, g.aliases AS aliases"
        ):
            for name in [row["name"], *(row["aliases"] or [])]:
                by_name.setdefault(name, row["name"])
        name, _ = closest(asked, list(by_name))
        return by_name[name] if name else None

    def _group(
        self, q: Constraints, venues: list[str], artists: list[str]
    ) -> list[str]:
        """The group as the graph spells it; a venue or act the model filed as
        one goes back to its field; a name nobody holds goes to the vector leg,
        which reads it in the descriptions."""
        asked = q.group or ""
        if name := self._group_name(asked):
            q.group = name
            return (
                [] if norm(name) == norm(asked) else [_read_as("festival", asked, name)]
            )
        q.group = None
        if not q.venue and (venue := closest(asked, venues)[0]):
            q.venue = venue
            return [f"read {asked!r} as the venue {venue!r}; confirm it in passing"]
        if not q.artist and (artist := closest(asked, artists)[0]):
            q.artist = artist
            return [f"read {asked!r} as the artist {artist!r}; confirm it in passing"]
        q.free_text = " ".join(filter(None, (q.free_text, asked)))
        q.free_text_is_name = True
        return [f"no festival called {asked!r} is known; say so if nothing matches"]

    def _venue_rows(self, city: str | None) -> list[dict]:
        """One row per name a venue goes by: its name and each alias ("BAU"
        for a Bau Bau Arena, owner 2026-10-26), so a nickname is found by every
        rung `closest` has. The executor matches aliases too, so the typed
        nickname can stay in the field (plans/name-aliases.md)."""
        rows = self.neo4j.execute_read(
            "MATCH (v:Venue)-[:LOCATED_IN]->(c:City)\n"
            "WHERE $city_norm IS NULL OR c.name_norm = $city_norm\n"
            "RETURN collect([v.name, c.name, v.aliases]) AS venues",
            {"city_norm": norm(city) if city else None},
        )
        return [
            {"name": name, "city": town}
            for venue, town, aliases in rows[0]["venues"]
            for name in [venue, *(aliases or [])]
        ]

    def _venues(self, city: str | None) -> list[str]:
        return [row["name"] for row in self._venue_rows(city)]

    def _artists(self) -> list[str]:
        return self._names("MATCH (a:Artist) RETURN collect(a.name) AS names")

    def _venue_as_place(
        self, asked: str, towns: frozenset[str] | set[str] = frozenset()
    ) -> tuple[str | None, str | None, str]:
        """The venue a bare name is, with its town; the user's own towns are
        read first, so "Teatro Sociale" is the one where they live."""
        rows = self._venue_rows(None)
        for subset in (
            [row for row in rows if norm(row["city"]) in towns] if towns else [],
            rows,
        ):
            name, how = closest(asked, [row["name"] for row in subset])
            if name is not None:
                return (
                    name,
                    next(row["city"] for row in subset if row["name"] == name),
                    how,
                )
        return None, None, "none"

    def _doubt(
        self,
        field: str,
        asked: str,
        city: str | None,
        note: str | None = None,
        towns: frozenset[str] | set[str] = frozenset(),
    ) -> dict:
        """What the clarifier gets: the nearest names the graph holds, of
        every kind the name could be, with their towns, the user's own towns
        first. `note` is what the reply says if the doubt stays one."""
        kinds: list[tuple[str, list[dict]]] = [
            ("venue", self._venue_rows(city)),
            ("artist", [{"name": a} for a in self._artists()]),
        ]
        if field == "city":
            cities = self._names("MATCH (c:City) RETURN collect(c.name) AS names")
            kinds.insert(0, ("city", [{"name": c} for c in cities]))
        near = []
        for kind, rows in kinds:
            by_core = {_core(row["name"]): row for row in rows if row["name"]}
            for key in difflib.get_close_matches(
                _core(asked), list(by_core), n=3, cutoff=NEAR
            ):
                row = by_core[key]
                candidate = {"kind": kind, "name": row["name"]}
                if row.get("city"):
                    candidate["city"] = row["city"]
                near.append(candidate)
        near.sort(key=lambda c: norm(c.get("city", "")) not in towns)
        return {"field": field, "asked": asked, "candidates": near, "note": note}

    def _city(self, q: Constraints, cities: list[str]) -> str | None:
        """The city as the graph spells it, in place; a real place the graph
        does not hold is left alone for the named-place fallback, a name
        nobody knows is a doubt."""
        asked = q.city or ""
        by_norm = {norm(n): n for n in cities}
        if norm(asked) in by_norm:
            return None
        # A real place first: Lecco is not a misspelling of Lecce, and
        # Marsella is Marseille's name in Spanish, not a typo.
        local = self._local_name(asked)
        if local:
            if (name := by_norm.get(norm(local))) and norm(name) != norm(asked):
                q.city = name
                return _read_as("city", asked, name)
            return None
        name, how = closest(asked, cities)
        if name and how != "exact":
            q.city = name
            return _read_as("city", asked, name)
        q.doubts.append(self._doubt("city", asked, None))
        return None

    def _local_name(self, asked: str) -> str | None:
        if self.geocoder is None:
            return None
        place = self.geocoder.geocode(asked)
        return canonical_city_name(place.display_name, asked) if place else None

    @staticmethod
    def _entity(
        kind: str, asked: str, names: list[str], city: str | None = None
    ) -> tuple[str | None, str | None]:
        """The field as the search should carry it, with a note when it was
        rewritten; (None, None) when the graph holds nothing like it."""
        name, _ = closest(asked, names)
        if name is None and city and (bare := _without(asked, city)) != norm(asked):
            # "OGR Torino" when the graph says "OGR": the city after the name
            # is the user's bearing, not the name. Tried second, because a
            # graph name may carry its city too ("OGR Torino" in the fixture).
            name, _ = closest(bare, names)
        if name is None:
            return None, None
        if norm(asked) not in norm(name):
            # The executor matches name_norm CONTAINS the typed name, so any
            # other spelling, the article included, is rewritten: "the
            # Molotov" missed "Le Molotov" as typed (2026-10-18).
            return name, _read_as(kind, asked, name)
        return asked, None


def _read_as(kind: str, asked: str, name: str) -> str:
    return f"read the {kind} {asked!r} as {name!r}, the graph's spelling; confirm it in passing"
