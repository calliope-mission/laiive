"""The source registry: one row per source, on `search_sources`.

The sweep's ranking columns (status, the decayed counters, cities) belong to
learning.py and are never written here; the registry's own columns (migration
37) are. A row is keyed as city_profile.source_key says, once, when it is made.
"""

import difflib
from datetime import UTC, datetime

from laiive_shared.normalize import norm
from loguru import logger

from agent.pipeline import store
from agent.pipeline.city_profile import Channel, CityProfile, Seed, source_key

TABLE = "search_sources"
COLUMNS = (
    "domain,name,kind,town,city_profile,channels,registry_status,added_by,"
    "found_by_run,notes,last_reviewed_at,trusted,updated_at,status"
)

# Words that tell nothing about which place a name means: "Club" is in half
# the clubs. Dropped before two names are compared.
_GENERIC = frozenset(
    {
        "club",
        "discoteca",
        "disco",
        "circolo",
        "bar",
        "live",
        "pub",
        "teatro",
        "music",
        "musica",
        "social",
        "arci",
        "il",
        "la",
        "lo",
        "the",
        "di",
        "al",
        "del",
        "della",
        "night",
    }
)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def rows(city_profile: str, status: str | None = None) -> list[dict]:
    """Every registry row of a city, optionally one registry status."""
    params = {
        "city_profile": f"eq.{city_profile}",
        "select": COLUMNS,
        "order": "name.asc",
        "limit": "1000",
    }
    if status:
        params["registry_status"] = f"eq.{status}"
    else:
        params["registry_status"] = "not.is.null"
    return store.get(TABLE, params)


def _core(name: str) -> str:
    words = [w for w in norm(name).replace("'", " ").split() if w not in _GENERIC]
    return " ".join(words) or norm(name)


def same_source(a_name: str, a_town: str, b_name: str, b_town: str) -> bool:
    """Whether two names in two towns are one place.

    The resolver's approach (difflib, no model): equal once the generic words
    are gone, close enough as strings, or one name inside the other ("Bolgia"
    in "Discoteca Bolgia"). A different town is a different place, unless one
    side has no town at all.
    """
    if a_town and b_town and norm(a_town) != norm(b_town):
        return False
    a, b = _core(a_name), _core(b_name)
    if not a or not b:
        return False
    if a == b or difflib.SequenceMatcher(None, a, b).ratio() >= 0.9:
        return True
    shorter, longer = sorted((a, b), key=len)
    return len(shorter) >= 4 and f" {shorter} " in f" {longer} "


def match(existing: list[dict], name: str, town: str) -> dict | None:
    for row in existing:
        if same_source(name, town, row.get("name") or "", row.get("town") or ""):
            return row
    return None


def _seed_row(profile: CityProfile, seed: Seed) -> dict:
    instagram = next((c.handle for c in seed.channels if c.type == "instagram"), "")
    facebook = next(
        (c.url or c.handle for c in seed.channels if c.type == "facebook"), ""
    )
    website = seed.domain or next(
        (c.url for c in seed.channels if c.type == "website"), ""
    )
    key = source_key(
        seed.name, seed.town, website=website, instagram=instagram, facebook=facebook
    )
    return {
        "domain": key,
        "name": seed.name,
        "kind": seed.kind,
        "town": seed.town or None,
        "city_profile": profile.id,
        "channels": [c.model_dump() for c in seed.channels],
        "registry_status": seed.status,
        "added_by": "seed",
        "notes": seed.notes,
        "updated_at": _now(),
    }


def seed(profile: CityProfile) -> dict:
    """The profile's seeds into the registry; rows already there are left alone.

    A seed is a floor: once a row exists the owner's edits (status, channels,
    notes) outrank the file, so a second seeding writes nothing over them.
    """
    wanted = [_seed_row(profile, s) for s in profile.seeds]
    keys = [r["domain"] for r in wanted]
    present = {
        r["domain"]: r
        for r in store.get(
            TABLE,
            {"domain": f"in.({','.join(keys)})", "select": "domain,registry_status"},
        )
    }
    fresh = [
        r
        for r in wanted
        if (present.get(r["domain"]) or {}).get("registry_status") is None
    ]
    store.upsert(TABLE, fresh)
    logger.info(
        f"registry {profile.id}: {len(fresh)} seeds added, {len(wanted) - len(fresh)} kept"
    )
    return {"added": len(fresh), "kept": len(wanted) - len(fresh)}


def add_candidates(profile: CityProfile, found: list[dict], run_id: str | None) -> dict:
    """Places a discovery run found, as candidate rows; known ones are skipped.

    Each `found` item: name, town, address, website (may be ""), category.
    Dedup is by name and town against every registry row of the city (the
    resolver approach, no model), then by key.
    """
    existing = rows(profile.id)
    added: list[dict] = []
    known = 0
    dropped = 0
    for place in found:
        name = (place.get("name") or "").strip()
        if not name:
            continue
        if profile.category_tier(place.get("category") or "", name) is None:
            dropped += 1
            continue
        town = place.get("town") or profile.comune_of(place.get("address") or "") or ""
        if match(existing, name, town) or match(added, name, town):
            known += 1
            continue
        website = place.get("website") or ""
        instagram = place.get("instagram") or ""
        facebook = place.get("facebook") or ""
        key = source_key(
            name, town, website=website, instagram=instagram, facebook=facebook
        )
        if any(r["domain"] == key for r in existing) or any(
            r["domain"] == key for r in added
        ):
            known += 1
            continue
        channels: list[Channel] = []
        if website:
            channels.append(
                Channel(type="website", url=website, method="", info="text")
            )
        if instagram:
            channels.append(Channel(type="instagram", handle=instagram, info="both"))
        if facebook:
            channels.append(Channel(type="facebook", url=facebook, info="both"))
        added.append(
            {
                "domain": key,
                "name": name,
                "kind": "venue",
                "town": town or None,
                "city_profile": profile.id,
                "channels": [c.model_dump() for c in channels],
                "registry_status": "candidate",
                "added_by": "discovery",
                "found_by_run": run_id,
                "notes": " · ".join(
                    p
                    for p in (place.get("category") or "", place.get("address") or "")
                    if p
                ),
                "updated_at": _now(),
            }
        )
    store.upsert(TABLE, added)
    return {
        "new": len(added),
        "known": known,
        "dropped": dropped,
        "names": [r["name"] for r in added],
    }


def update(domain: str, values: dict) -> None:
    """The registry's columns of one row (status, channels, notes, trusted...)."""
    store.patch(TABLE, {"domain": f"eq.{domain}"}, {**values, "updated_at": _now()})


def prune(profile: CityProfile) -> dict:
    """Discovered candidates whose Maps category the city drops, set `dropped`.

    For rows written before the fence existed, and for a city that tightens
    its lists later. Only discovered rows the owner has not reviewed: a seed,
    a manual row or a reviewed one is theirs. A probe may have set such a row
    active (the pensioners' association had an Instagram); its name still
    says what it is.
    """
    pruned: list[str] = []
    for row in rows(profile.id):
        if row.get("added_by") != "discovery" or row.get("last_reviewed_at"):
            continue
        if row.get("registry_status") not in ("candidate", "active", "silent"):
            continue
        category = (row.get("notes") or "").split(" | ")[0].split(" · ")[0].strip()
        if profile.category_tier(category, row.get("name") or "") is None:
            pruned.append(row["domain"])
            update(
                row["domain"],
                {
                    "registry_status": "dropped",
                    "notes": f"{row.get('notes') or ''} | pruned: category {category!r}"[
                        :600
                    ],
                },
            )
    logger.info(f"registry {profile.id}: {len(pruned)} candidates pruned by category")
    return {"pruned": len(pruned), "domains": pruned}


def channels_of(row: dict) -> list[Channel]:
    return [Channel.model_validate(c) for c in row.get("channels") or []]


def instagram_handle(row: dict) -> str:
    """The chosen Instagram handle of a source, or ""."""
    for channel in channels_of(row):
        if channel.type == "instagram" and channel.chosen and channel.handle:
            return channel.handle
    return ""


def posts_per_month(row: dict) -> float:
    """How often the chosen Instagram channel posts, as Stage 2 measured it; 0
    for a source never probed."""
    for channel in channels_of(row):
        if channel.type == "instagram" and channel.chosen and channel.handle:
            return float(channel.posts_per_month or 0.0)
    return 0.0
