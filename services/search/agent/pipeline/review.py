"""The review queue: what the owner sees, decides and adds as missed.

An item waits `pending` (or `duplicate`, when the probe said so) until the
owner approves or rejects it, field by field. Approving writes one event
through the shared writer, the same path a sweep's approve takes; the click
is the owner's explicit OK for that one event, and the item keeps the
corrected draft and every decision, which is what the evaluation reads.
A missed event is a row the owner adds by hand, so recall can be measured.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from laiive_shared import EventDraft
from loguru import logger

from agent import graph
from agent.pipeline import dataset, registry, store

TABLE = "review_items"
OPEN = ("pending", "duplicate")
REJECT_REASONS = (
    "not_music",
    "past",
    "duplicate",
    "not_in_province",
    "wrong_date",
    "wrong_venue",
    "other",
)
SOURCE_EDITABLE = ("registry_status", "trusted", "notes", "kind", "town", "name")


class ReviewError(RuntimeError):
    """A decision that cannot be taken: the API turns it into a 409 or 502."""


def _as_uuid(value: str | None) -> str | None:
    try:
        return str(uuid.UUID(value or ""))
    except (ValueError, AttributeError, TypeError):
        return None


def _with_images(items: list[dict]) -> list[dict]:
    """Each item's image URL, from the dataset row its hash names."""
    hashes = sorted({i["image_sha256"] for i in items if i.get("image_sha256")})
    paths: dict[str, str] = {}
    if hashes:
        try:
            paths = {
                r["sha256"]: r["path"]
                for r in store.get(
                    dataset.TABLE,
                    {"sha256": f"in.({','.join(hashes)})", "select": "sha256,path"},
                )
            }
        except store.StoreError as e:
            logger.warning(f"image paths unreadable: {e}")
    for item in items:
        path = paths.get(item.get("image_sha256") or "")
        item["image_url"] = store.public_url(dataset.BUCKET, path) if path else None
    return items


def list_items(
    city: str | None = None,
    status: str | None = None,
    source: str | None = None,
    limit: int = 100,
) -> list[dict]:
    params = {"select": "*", "order": "created_at.desc", "limit": str(limit)}
    if city:
        params["city_profile"] = f"eq.{city}"
    if status:
        params["status"] = f"in.({status})" if "," in status else f"eq.{status}"
    if source:
        params["source_id"] = f"eq.{source}"
    return _with_images(store.get(TABLE, params))


def get_item(item_id: str) -> dict | None:
    rows = store.get(TABLE, {"id": f"eq.{item_id}", "limit": "1"})
    return _with_images(rows)[0] if rows else None


def apply_decisions(draft: dict, decisions: dict[str, dict]) -> dict:
    """The draft with every "changed" decision written over it."""
    out = dict(draft)
    for field, decision in (decisions or {}).items():
        if not isinstance(decision, dict) or decision.get("verdict") != "changed":
            continue
        value = decision.get("value")
        if field == "artists" and isinstance(value, str):
            value = [a.strip() for a in value.split(",") if a.strip()]
        if field in ("price_min", "price_max") and isinstance(value, str):
            try:
                value = float(value.replace(",", ".")) if value.strip() else None
            except ValueError:
                continue
        if value in ("", None):
            out.pop(field, None)
        else:
            out[field] = value
    return out


def decide(
    item_id: str,
    status: str,
    decisions: dict[str, dict] | None,
    reject_reason: str | None,
    reviewer: str | None,
) -> dict:
    """Approve (write one event) or reject one item; what happened."""
    item = get_item(item_id)
    if item is None:
        raise LookupError("No such item")
    if item["status"] not in OPEN:
        raise ReviewError(f"Item already {item['status']}")
    now = datetime.now(UTC).isoformat()
    base = {
        "decisions": decisions or {},
        "reviewed_by": _as_uuid(reviewer),
        "reviewed_at": now,
    }
    if status == "rejected":
        if reject_reason not in REJECT_REASONS:
            raise ValueError(
                f"reject_reason must be one of {', '.join(REJECT_REASONS)}"
            )
        rows = store.patch(
            TABLE,
            {"id": f"eq.{item_id}", "status": f"in.({','.join(OPEN)})"},
            {**base, "status": "rejected", "reject_reason": reject_reason},
        )
        if not rows:
            raise ReviewError("Item was decided meanwhile")
        return {"id": item_id, "status": "rejected"}

    corrected = apply_decisions(item.get("draft") or {}, decisions or {})
    draft = EventDraft(**corrected)
    outcome = graph.write_event(draft, item.get("source_url") or "")
    if outcome.status == "created":
        final = "approved"
    elif outcome.status == "duplicate":
        final = "duplicate"
    else:
        raise ReviewError(f"The writer refused: {outcome.message}")
    rows = store.patch(
        TABLE,
        {"id": f"eq.{item_id}", "status": f"in.({','.join(OPEN)})"},
        {
            **base,
            "status": final,
            "draft": draft.model_dump(exclude_none=True),
            "written_uid": outcome.uid,
            "dedup": (
                {
                    **(item.get("dedup") or {}),
                    "status": "exists",
                    "matched_uid": outcome.uid,
                }
                if final == "duplicate"
                else item.get("dedup") or {}
            ),
        },
    )
    if not rows:
        logger.warning(
            f"item {item_id}: written as {outcome.uid} but decided meanwhile"
        )
    logger.info(
        f"review {item_id}: {final} by {reviewer or 'unknown'} -> {outcome.uid}"
    )
    return {
        "id": item_id,
        "status": final,
        "uid": outcome.uid,
        "name": outcome.name or draft.name,
        "message": outcome.message,
        "warnings": outcome.warnings,
    }


def add_missed(city: str, payload: dict[str, Any], reviewer: str | None) -> dict:
    """An event the pipeline never saw, as the owner names it."""
    draft = {
        k: v
        for k, v in {
            "name": payload.get("name"),
            "start_at": payload.get("date"),
            "venue": payload.get("venue"),
            "city": payload.get("town"),
            "ticket_url": payload.get("url")
            if str(payload.get("url") or "").startswith("http")
            else None,
        }.items()
        if v
    }
    return store.insert(
        TABLE,
        {
            "city_profile": city,
            "source_id": payload.get("source_id") or None,
            "platform": payload.get("platform") or "manual",
            "source_url": payload.get("url") or None,
            "raw_text": payload.get("note") or None,
            "extraction": {},
            "draft": draft,
            "missing": [],
            "dedup": {},
            "status": "missed",
            "reviewed_by": _as_uuid(reviewer),
            "reviewed_at": datetime.now(UTC).isoformat(),
        },
    )


def sources(city: str) -> list[dict]:
    return registry.rows(city)


def update_source(domain: str, values: dict[str, Any]) -> dict:
    allowed = {
        k: v for k, v in values.items() if k in SOURCE_EDITABLE and v is not None
    }
    # The owner looked at it (admin Reviews, 2026-11-13): "keep as is" sends this
    # alone. A reviewed row is the owner's, so `prune` leaves it.
    if values.get("reviewed"):
        allowed["last_reviewed_at"] = datetime.now(UTC).isoformat()
    if not allowed:
        raise ValueError("nothing to change")
    registry.update(domain, allowed)
    return {"domain": domain, **allowed}
