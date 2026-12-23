"""The flyer dataset: every image a collector sees, kept once, with its row.

The file goes under `<data_dir>/flyers/<city>/<post>[-n].<ext>` on the laptop
(the primary copy, a compose volume in the container) and to the `flyers`
bucket under the same path, so the review page can show it by URL; the row
in `flyer_images` carries the post, the caption and, once Stage 4 has read
it, the model's structured read. The corrected labels come later from the
review's decisions (review_items.image_sha256): that join is the training
set (owner, 2026-11-10). Content-hashed, so a reposted flyer is one image.
"""

import hashlib
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

from agent.pipeline import store
from config import settings

BUCKET = "flyers"
TABLE = "flyer_images"
EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def folder() -> Path:
    return Path(settings.data_dir) / "flyers"


def save_image(
    data: bytes,
    media_type: str,
    *,
    city_profile: str,
    source_id: str,
    post_id: str,
    post_url: str,
    posted_at: str,
    caption: str,
    location_name: str,
    index: int = 0,
    platform: str = "instagram",
) -> dict:
    """One image into the folder, the bucket and the table; its row back.

    The bucket upload is best effort: the laptop copy is the dataset, the
    bucket is how the review page sees it, and a failed upload must not lose
    the post. Unknown media types are kept with their type as the extension.
    """
    sha = hashlib.sha256(data).hexdigest()
    ext = EXTENSIONS.get(media_type, media_type.rsplit("/", 1)[-1] or "bin")
    suffix = f"-{index}" if index else ""
    path = f"{city_profile}/{post_id}{suffix}.{ext}"
    local = folder() / path
    if not local.exists():
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(data)
    try:
        store.upload(BUCKET, path, data, media_type)
    except store.StoreError as e:
        logger.warning(f"flyer {path} kept locally only: {e}")
    row = {
        "sha256": sha,
        "path": path,
        "bytes": len(data),
        "media_type": media_type,
        "city_profile": city_profile,
        "source_id": source_id,
        "platform": platform,
        "post_id": post_id,
        "post_url": post_url,
        "posted_at": posted_at or None,
        "caption": caption,
        "location_name": location_name,
        "collected_at": datetime.now(UTC).isoformat(),
    }
    store.upsert(TABLE, [row])
    return {**row, "url": store.public_url(BUCKET, path), "local": str(local)}


def record_read(sha256: str, reader: dict, extraction: dict, usd: float) -> None:
    """The model's structured read of an image, onto its row."""
    try:
        store.patch(
            TABLE,
            {"sha256": f"eq.{sha256}"},
            {"reader": reader, "extraction": extraction, "usd": usd},
        )
    except store.StoreError as e:
        logger.warning(f"flyer {sha256[:12]}: read not recorded: {e}")


def load_local(path: str) -> bytes | None:
    local = folder() / path
    return local.read_bytes() if local.exists() else None
