"""The search service's graph access — owns the clients, delegates writes.

Writes go only through laiive_shared.neo4j_writer (04-plan Phase 5 risk note:
same writer code path, never bespoke Cypher). Reads here are the dry-run dedup
probes and the backfill selects. Tests patch _openai / _driver / _geocoder
(see tests/conftest.py).
"""

from laiive_shared import EventDraft
from laiive_shared.embedding_text import event_text
from laiive_shared.geocode import (
    CENTROID_COLLAPSE_M,
    VENUE_MAX_KM,
    VENUE_OUTLIER_KM,
    NominatimGeocoder,
    haversine_km,
)
from laiive_shared.geocode_store import RedisGeocodeStore
from laiive_shared.neo4j_writer import (
    WriteResult,
    backfill_embeddings,
    event_name,
    parse_start_at,
    same_town,
)
from laiive_shared.neo4j_writer import write_event as _shared_write_event
from laiive_shared.normalize import norm
from neo4j import READ_ACCESS, GraphDatabase
from openai import OpenAI
from pydantic import BaseModel

from agent import address_lookup
from config import settings

_openai = OpenAI(api_key=settings.openai_api_key)
_driver = GraphDatabase.driver(
    settings.neo4j_uri,
    auth=(settings.neo4j_user, settings.neo4j_password),
    connection_timeout=10,
    # Single replica, sequential per-candidate probes and writes — a small pool
    # keeps a sweep or an approve from crowding the retriever out of Aura.
    max_connection_pool_size=settings.neo4j_max_pool_size,
)
_geocoder = NominatimGeocoder(
    cache_path=settings.geocode_cache_path,
    store=RedisGeocodeStore(settings.redis_url) if settings.redis_url else None,
)


def _embed_texts(texts: list[str]) -> list[list[float]]:
    response = _openai.embeddings.create(model=settings.embedding_model, input=texts)
    return [d.embedding for d in response.data]


def write_event(draft: EventDraft, source_url: str = "") -> WriteResult:
    with _driver.session(database=settings.neo4j_database) as session:
        return _shared_write_event(
            session,
            draft,
            source="admin_search",
            owner_id=None,
            embed_texts=_embed_texts,
            embedding_model=settings.embedding_model,
            geocoder=_geocoder,
            address_resolver=address_lookup.resolve_address,
            source_url=source_url,
        )


class GraphMatch(BaseModel):
    uid: str
    name: str
    score: float | None = None  # None for an exact identity hit


def probe_duplicate(draft: EventDraft) -> GraphMatch | None:
    """The writer's dedup probe (name + day + venue), widened to the city.

    Sweeps write without a human look, and the same night read off two pages
    often names its venue twice over: "Bergamo" on one, the hall on the other.
    Keyed on the venue alone, the first direct sweep wrote ~20 such twins. So a
    sweep also treats the same name on the same day anywhere in the same city as
    the same event. The shared writer stays strict: a promoter is never refused
    because a listing elsewhere in town shares their event's name. In both, a
    hall of the same name in another town is another hall.
    """
    start_at = parse_start_at(draft.start_at or "")
    if start_at is None or not (draft.venue or draft.city):
        return None
    name = event_name(draft.name, draft.artists)
    if not name:
        return None
    # A read session: in the default write mode every probe of a sweep failed
    # with "Failed to obtain connection towards 'WRITE' server" while Aura
    # still answered reads (2026-10-30, 74 of 74), and each night read "new".
    with _driver.session(
        database=settings.neo4j_database, default_access_mode=READ_ACCESS
    ) as session:
        rows = list(
            session.run(
                """
                MATCH (e:Event {name_norm: $name_norm})-[:HOSTED_AT]->(v:Venue)
                WHERE date(e.start_at) = date(datetime($start_at))
                OPTIONAL MATCH (v)-[:LOCATED_IN]->(c:City)
                RETURN e.uid AS uid, e.name AS name, c.name AS city,
                       v.name_norm = $venue_norm AS at_venue
                """,
                name_norm=norm(name),
                venue_norm=norm(draft.venue or ""),
                start_at=start_at.isoformat(),
            )
        )
    city = draft.city or ""
    # In this town first, whatever the hall is called.
    for row in rows:
        if city and row["city"] and norm(row["city"]) == norm(city):
            return GraphMatch(uid=row["uid"], name=row["name"])
    # Then the same hall, when its town is this one under another spelling.
    for row in rows:
        if row["at_venue"] and (
            not city or not row["city"] or same_town(city, row["city"], _geocoder)
        ):
            return GraphMatch(uid=row["uid"], name=row["name"])
    return None


def similar_event(draft: EventDraft) -> GraphMatch | None:
    """Nearest existing event by embedding; advisory dedup for the report."""
    text = event_text(
        draft.name or "",
        artists=draft.artists,
        venue=draft.venue,
        city=draft.city,
        genres=[draft.genre] if draft.genre else [],
        start_at=draft.start_at,
        description=draft.description,
    )
    embedding = _embed_texts([text])[0]
    with _driver.session(
        database=settings.neo4j_database, default_access_mode=READ_ACCESS
    ) as session:
        record = session.run(
            """
            CALL db.index.vector.queryNodes('event_embedding', 1, $embedding)
            YIELD node, score
            WHERE score >= $threshold
            RETURN node.uid AS uid, node.name AS name, score
            """,
            embedding=embedding,
            threshold=settings.dedup_similarity,
        ).single()
    if record is None:
        return None
    return GraphMatch(uid=record["uid"], name=record["name"], score=record["score"])


class BackfillResult(BaseModel):
    embedded: int = 0
    cities_repinned: int = 0
    venues_geocoded: int = 0
    venues_flagged: int = 0
    warnings: list[str] = []


# A City whose stored point is further than this from the settlement lookup's
# answer is moved there. Measured on the live graph (2026-10-15): Bergamo was
# 9.5 km off (the province) and Padova 7.1 km; the hand-placed seed points of
# Berlin and Barcelona sit under a kilometre from the lookup's and are left.
CITY_REPIN_M = 2000.0


# A venue that re-geocodes to nothing would be re-selected every night and
# starve the LIMIT, so a failed attempt is stamped and not retried for a week
# -- the same window Redis uses for a cached miss.
GEOCODE_RETRY_DAYS = 7


# One embedding call takes at most 2,048 texts, and a vector is 1,536 numbers:
# the 14,572 nodes a dead API key left without one on 2026-12-24 fit neither
# the call nor the container's memory in one piece. A batch is embedded and
# stored before the next starts, so a run that fails half-way keeps its work.
EMBED_BATCH = 200

MISSING_EMBEDDING_UIDS = """
MATCH (n) WHERE (n:Event OR n:Artist OR n:Venue)
  AND n.embedding IS NULL AND n.uid IS NOT NULL
RETURN n.uid AS uid
"""


def _embed_missing(session) -> int:
    """Embed every node that has no embedding, a batch at a time."""
    uids = [row["uid"] for row in session.run(MISSING_EMBEDDING_UIDS)]
    embedded = 0
    for start in range(0, len(uids), EMBED_BATCH):
        embedded += backfill_embeddings(
            session,
            _embed_texts,
            settings.embedding_model,
            uids=uids[start : start + EMBED_BATCH],
        )
    return embedded


def run_backfill(max_venues: int = 25) -> BackfillResult:
    """Fill missing embeddings and repair venue locations. Bounded, idempotent.

    Geocoding is Nominatim at 1 req/s (D12), so the venue pass is capped per
    run — the nightly schedule drains any backlog a few venues at a time.

    "Repair", not just "fill": a venue is also selected when its pin is only
    the city centroid, when it predates the geocode_precision flag, or when it
    sits further than VENUE_MAX_KM from its own city — the last case catches
    the answers a geocoder returned confidently and wrongly, which are not NULL
    and were therefore invisible to this sweep before.
    """
    result = BackfillResult()
    with _driver.session(database=settings.neo4j_database) as session:
        result.embedded = _embed_missing(session)

        # ── Cities first: every venue distance below is measured from them ──
        # A City written off the plain lookup carries the province's point when
        # the two share a name: Bergamo's sat on a road above Nembro, ten
        # kilometres from town, and every centroid fallback, plausibility
        # check and "near Bergamo" circle used it (owner, 2026-10-15). The
        # settlement lookup is cached, so this costs nothing after the first run.
        for row in session.run(
            """
            MATCH (c:City) WHERE c.name IS NOT NULL
            RETURN c.name AS name, c.name_norm AS name_norm, c.country_code AS cc,
                   c.location.latitude AS lat, c.location.longitude AS lng
            """
        ):
            point = _geocoder.geocode_city(row["name"])
            if point is None or (
                row["cc"] and point.country_code and point.country_code != row["cc"]
            ):
                continue
            if (
                row["lat"] is not None
                and haversine_km(row["lat"], row["lng"], point.lat, point.lng) * 1000
                < CITY_REPIN_M
            ):
                continue
            session.run(
                """
                MATCH (c:City {name_norm: $name_norm})
                WHERE c.country_code = $cc OR $cc IS NULL
                SET c.location = point({latitude: $lat, longitude: $lng})
                """,
                name_norm=row["name_norm"],
                cc=row["cc"],
                lat=point.lat,
                lng=point.lng,
            )
            result.cities_repinned += 1

        rows = list(
            session.run(
                """
                MATCH (v:Venue)-[:LOCATED_IN]->(c:City)
                WHERE (
                        v.location IS NULL
                        OR v.geocode_precision IS NULL
                        OR v.geocode_precision <> 'venue'
                        OR (c.location IS NOT NULL
                            AND point.distance(v.location, c.location) > $outlier_m)
                      )
                  AND (v.geocode_checked_at IS NULL
                       OR v.geocode_checked_at
                          < datetime() - duration({days: $retry_days}))
                RETURN v.uid AS uid, v.name AS name, v.address AS address,
                       c.name AS city,
                       (v.location IS NOT NULL AND c.location IS NOT NULL
                        AND point.distance(v.location, c.location) > $max_m)
                           AS misplaced,
                       // Inside the guard but further out than any correct
                       // answer ever measured: a same-name street in another
                       // town, most often. Re-asked under the town rule.
                       (v.location IS NOT NULL AND c.location IS NOT NULL
                        AND point.distance(v.location, c.location) > $outlier_m)
                           AS outlier
                // A pin known to be in the wrong metro area is actively
                // misleading; an unstamped legacy one is merely unverified.
                ORDER BY misplaced DESC, outlier DESC
                LIMIT $limit
                """,
                limit=max_venues,
                max_m=VENUE_MAX_KM * 1000,
                outlier_m=VENUE_OUTLIER_KM * 1000,
                retry_days=GEOCODE_RETRY_DAYS,
            )
        )
        for row in rows:
            # Same form-and-plausibility rules as the write path; the city
            # lookup collapses to one cache key across every venue in it.
            city_point = _geocoder.geocode_city(row["city"])
            geo = _geocoder.geocode_venue(
                row["name"],
                row["address"],
                row["city"],
                near=city_point,
                address_resolver=address_lookup.resolve_address,
            )
            if geo is None:
                # Stamp the attempt either way, so one unresolvable venue does
                # not occupy a slot in every future run. A pin already known to
                # be in the wrong metro area is marked, so it is visible to a
                # human and can be ranked down rather than silently trusted.
                # An unstamped pin sitting on its city's own point is named for
                # what it is too: the retriever trusts a NULL stamp as a real
                # door, so a cleared stamp on a centroid pin put five nights
                # back in the middle of town (2026-10-15). An outlier the town
                # rule could not re-find is suspect for the same reason: its
                # pin was a same-name street elsewhere, and a reader sent there
                # is worse than one sent nowhere.
                session.run(
                    """
                    MATCH (v:Venue {uid: $uid})
                    OPTIONAL MATCH (v)-[:LOCATED_IN]->(c:City)
                    WITH v, c LIMIT 1
                    SET v.geocode_checked_at = datetime(),
                        v.geocode_precision = CASE
                            WHEN $misplaced OR $outlier THEN 'suspect'
                            WHEN v.geocode_precision IS NULL AND v.location IS NOT NULL
                                 AND c.location IS NOT NULL
                                 AND point.distance(v.location, c.location) < $collapse_m
                                THEN 'city_centroid'
                            ELSE v.geocode_precision END
                    """,
                    uid=row["uid"],
                    misplaced=row["misplaced"],
                    outlier=row["outlier"],
                    collapse_m=CENTROID_COLLAPSE_M,
                )
                if row["misplaced"] or row["outlier"]:
                    result.venues_flagged += 1
                result.warnings.append(f"Could not geocode venue {row['name']!r}")
                continue
            # An answer that lands on the city's own geocode is the provider
            # falling back to the city, not an address — stamping it 'venue'
            # would bless a pin that means "somewhere in Barcelona" as if it
            # were a doorway. Eight Barcelona venues in the live graph share
            # exactly that point. Comparing against the geocoder's own answer
            # rather than c.location matters: the two differ by 888 m there,
            # which is enough for the graph-side distance check to miss it.
            collapsed = city_point is not None and (
                haversine_km(geo.lat, geo.lng, city_point.lat, city_point.lng) * 1000
                < CENTROID_COLLAPSE_M
            )
            session.run(
                """
                MATCH (v:Venue {uid: $uid})
                SET v.location = point({latitude: $lat, longitude: $lng}),
                    v.geocode_precision = $precision,
                    v.geocode_checked_at = datetime()
                """,
                uid=row["uid"],
                lat=geo.lat,
                lng=geo.lng,
                precision="city_centroid" if collapsed else "venue",
            )
            if collapsed:
                result.venues_flagged += 1
            else:
                result.venues_geocoded += 1
    return result


def check_neo4j() -> bool:
    try:
        with _driver.session(database=settings.neo4j_database) as session:
            session.run("RETURN 1").single()
        return True
    except Exception:
        return False
