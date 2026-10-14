"""Resolver — the names in the ask, checked against the graph.

The classifier says which word is the city, the venue and the artist; this
reads each against the names the graph holds, so "razmatazz" reaches
Razzmatazz, "choruslife" reaches Chorus Life Arena and "Marsella" reaches
Marseille (feedback thread name-spelling). Code, not a model call: the lists
are small (46 cities, 245 venues, 707 artists on 2026-10-14) and difflib from
the stdlib is enough for a misspelling. A correction is a note for the reply
and travels back in search.context with the graph's spelling; a name nothing
matches is a note too, so the reply says that rather than "nothing found".
"""

import difflib
import re

from laiive_shared.normalize import canonical_city_name, norm
from loguru import logger

from .classifier import Classification, Constraints

# "bergmao" scores Bergamo 0.86 and "marsella" Marseille 0.82; "lecco" scores
# Lecce 0.80, which is why a city is asked of Nominatim before it is fuzzed.
CUTOFF = 0.8

# A leading article is not part of the name people type: "molotof" scored
# "le molotov" 0.70 and "molotov" 0.86 (live, 2026-10-14).
ARTICLE = re.compile(r"^(the|le|la|les|l'|el|los|las|il|lo|gli|i|der|die|das)\s+")


def _core(name: str) -> str:
    return ARTICLE.sub("", norm(name))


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
    if close := difflib.get_close_matches(key, list(by_norm), n=1, cutoff=CUTOFF):
        return by_norm[close[0]], "close"
    return None, "none"


class Resolver:
    def __init__(self, neo4j_client, geocoder=None):
        self.neo4j = neo4j_client
        # Shared with the executor, so an exonym looked up here is already
        # cached when the named-place fallback asks for it.
        self.geocoder = geocoder

    def resolve(self, c: Classification) -> list[str]:
        """Correct the names in place; return the notes the reply needs."""
        notes: list[str] = []
        for q in c.sub_queries:
            try:
                notes.extend(self._resolve_one(q))
            except Exception as e:  # noqa: BLE001 - a check never fails the turn
                logger.warning(f"Resolver skipped a sub-query: {e}")
        return notes

    def _names(self, cypher: str, params: dict | None = None) -> list[str]:
        return [row["name"] for row in self.neo4j.execute_read(cypher, params or {})]

    def _resolve_one(self, q: Constraints) -> list[str]:
        notes: list[str] = []
        if q.city:
            q.city, note = self._city(q.city)
            if note:
                notes.append(note)
        if q.venue:
            venues = self._names(
                "MATCH (v:Venue)-[:LOCATED_IN]->(c:City)\n"
                "WHERE $city_norm IS NULL OR c.name_norm = $city_norm\n"
                "RETURN v.name AS name",
                {"city_norm": norm(q.city) if q.city else None},
            )
            where = f" in {q.city}" if q.city else ""
            q.venue, note = self._entity("venue", q.venue, venues, where)
            if note:
                notes.append(note)
        if q.artist:
            artists = self._names("MATCH (a:Artist) RETURN a.name AS name")
            q.artist, note = self._entity("artist", q.artist, artists, "")
            if note:
                notes.append(note)
        return notes

    def _city(self, asked: str) -> tuple[str, str | None]:
        """A city as the graph spells it; a real place it does not hold is
        left alone for the named-place fallback."""
        cities = self._names("MATCH (c:City) RETURN c.name AS name")
        by_norm = {norm(n): n for n in cities}
        if norm(asked) in by_norm:
            return asked, None
        # A real place first: Lecco is not a misspelling of Lecce, and
        # Marsella is Marseille's name in Spanish, not a typo.
        local = self._local_name(asked)
        if local:
            if (name := by_norm.get(norm(local))) and norm(name) != norm(asked):
                return name, _read_as("city", asked, name)
            return asked, None
        name, how = closest(asked, cities)
        if name and how != "exact":
            return name, _read_as("city", asked, name)
        return asked, None

    def _local_name(self, asked: str) -> str | None:
        if self.geocoder is None:
            return None
        place = self.geocoder.geocode(asked)
        return canonical_city_name(place.display_name) if place else None

    @staticmethod
    def _entity(
        kind: str, asked: str, names: list[str], where: str
    ) -> tuple[str, str | None]:
        name, how = closest(asked, names)
        if how in ("squeezed", "close") and name:
            return name, _read_as(kind, asked, name)
        if how == "none":
            return asked, f"no {kind} called {asked!r} is known{where}; say so"
        return asked, None


def _read_as(kind: str, asked: str, name: str) -> str:
    return f"read the {kind} {asked!r} as {name!r}, the graph's spelling; confirm it in passing"
