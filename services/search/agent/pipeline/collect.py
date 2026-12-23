"""Stage 3: the Instagram collector, incremental.

Every active source with a chosen Instagram handle goes into one actor run
(`directUrls` takes a list, one actor start is paid once). The run asks only
for posts newer than the oldest "last seen" among those sources, so a
twice-a-week run pays for a few new posts per source and not for its whole
feed; a source never read gets a first look back of LOOKBACK_DAYS. Posts
already in seen_posts are skipped; the rest have their images downloaded
at once, because the CDN URLs the actor returns expire in hours, and saved
to the dataset. What comes out is the list of new posts for Stage 4.

The dated web agendas are Stage 3b (agendas.py), once a week.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from loguru import logger

from agent.pipeline import dataset, extract
from agent.pipeline import city_profile as profiles
from agent.pipeline import providers, registry, store
from agent.pipeline.runs import Run

KIND = "instagram_posts"
TABLE = "seen_posts"
LOOKBACK_DAYS = 14
MAX_LOOKBACK_DAYS = 60
# The ceiling the actor is given per source (owner, 2026-11-10): Daste posts
# 150 times a month and would otherwise take the run; a post the ceiling cuts
# is read on the next run through onlyPostsNewerThan.
POSTS_PER_SOURCE = 10
IMAGES_PER_POST = 4


def last_seen(source_ids: list[str]) -> dict[str, str]:
    """The newest posted_at already seen, per source."""
    if not source_ids:
        return {}
    rows = store.get(
        TABLE,
        {
            "source_id": f"in.({','.join(source_ids)})",
            "platform": "eq.instagram",
            "select": "source_id,post_id,posted_at",
            "order": "posted_at.desc",
            "limit": "5000",
        },
    )
    newest: dict[str, str] = {}
    for row in rows:
        newest.setdefault(row["source_id"], row["posted_at"])
    return newest


def seen_ids(source_ids: list[str]) -> set[tuple[str, str]]:
    if not source_ids:
        return set()
    rows = store.get(
        TABLE,
        {
            "source_id": f"in.({','.join(source_ids)})",
            "platform": "eq.instagram",
            "select": "source_id,post_id",
            "limit": "20000",
        },
    )
    return {(r["source_id"], r["post_id"]) for r in rows}


def newer_than(newest: dict[str, str], handles: list[str], now: datetime) -> str:
    """The one date the actor is asked for: a day before the oldest "newest
    seen" among the sources, so none misses a post, never further back than
    MAX_LOOKBACK_DAYS; the lookback for a source never read."""
    floor = now - timedelta(days=LOOKBACK_DAYS)
    if newest and all(h in newest for h in handles):
        oldest = min(
            datetime.fromisoformat(v.replace("Z", "+00:00")) for v in newest.values()
        )
        floor = max(oldest - timedelta(days=1), now - timedelta(days=MAX_LOOKBACK_DAYS))
    return floor.date().isoformat()


def expected_posts(
    rows: list[dict], since: str, now: datetime, ceiling: int = POSTS_PER_SOURCE
) -> float:
    """What the actor will likely return: each source's measured posting rate
    over the days asked for, never more than the ceiling it is given. The
    budget guard is charged this before the call (the worst case, every source
    at its ceiling, is 152 x 10 posts and would stop every run); the actor's
    own bill replaces it after. Without the ceiling, Daste's 150 posts a month
    counted as 75 for two weeks where the actor brings 10."""
    days = max((now.date() - date.fromisoformat(since)).days, 1)
    return sum(min(registry.posts_per_month(row) * days / 30, ceiling) for row in rows)


def collect(
    city_id: str,
    *,
    cap: int | None = None,
    job_id: str | None = None,
    now: datetime | None = None,
) -> dict:
    """Run Stage 3 for one city; the new posts, with their images saved."""
    profile = profiles.load(city_id)
    now = now or datetime.now(UTC)
    active = registry.rows(profile.id, "active")
    by_handle = {
        handle: row for row in active if (handle := registry.instagram_handle(row))
    }
    handles = sorted(by_handle)
    source_ids = [by_handle[h]["domain"] for h in handles]
    newest = last_seen(source_ids)
    newest_by_handle = {
        h: newest[by_handle[h]["domain"]]
        for h in handles
        if by_handle[h]["domain"] in newest
    }
    since = newer_than(newest_by_handle, handles, now)
    # A cap, when given, sizes what the actor is asked for, per source: a post
    # fetched is a post paid for, so every one that comes back is read (the
    # first run paid for 309 and read 60). Without one, the per-source ceiling.
    per_source = POSTS_PER_SOURCE
    if cap:
        per_source = max(1, min(POSTS_PER_SOURCE, -(-cap // max(len(handles), 1))))

    posts_out: list[dict] = []
    images = 0
    result: dict = {
        "sources": len(handles),
        "since": since,
        "posts": 0,
        "new_posts": 0,
        "images": 0,
        "job_id": job_id,
    }
    with Run(
        profile.id,
        "collect",
        KIND,
        "apify",
        {"handles": handles, "since": since, "cap": cap, "job_id": job_id},
        counter_usd=providers.apify_usd_this_month(),
    ) as run:
        run.result = result
        if not handles:
            logger.info(f"collect {profile.id}: no active Instagram source")
            return {**result, "run_id": run.id, "status": run.status, "posts_list": []}
        expected = expected_posts(
            [by_handle[h] for h in handles], since, now, per_source
        )
        estimate = round(max(expected, 1.0) * providers.APIFY_USD_PER_POST + 0.01, 4)
        if not run.try_charge(units=0, usd=estimate):
            return {**result, "run_id": run.id, "status": run.status, "posts_list": []}
        posts, accounting = providers.instagram_posts(
            handles, limit=per_source, newer_than=since
        )
        run.spend(units=len(posts), usd=accounting["usd"] - estimate)
        already = seen_ids(source_ids)
        fresh = []
        for post in posts:
            row = by_handle.get(post.source_handle)
            if row is None or (row["domain"], post.shortcode) in already:
                continue
            fresh.append((row, post))
        # "Link in bio" (owner, 2026-11-13): the profiles whose new posts send
        # there, in one details run; Stage 4 takes the link as the ticket link.
        bio_handles = sorted(
            {
                post.source_handle
                for _, post in fresh
                if extract.link_in_bio(post.caption)
            }
        )
        bio_links: dict[str, str] = {}
        bio_estimate = round(len(bio_handles) * providers.APIFY_USD_PER_PROFILE, 4)
        if bio_handles and run.try_charge(units=0, usd=bio_estimate):
            try:
                bio_links, bio_run = providers.instagram_bio_links(bio_handles)
                run.spend(usd=bio_run["usd"] - bio_estimate)
            except providers.ProviderError as e:
                logger.warning(f"collect {profile.id}: bio links not read: {e}")
        result["bio_links"] = len(bio_links)
        seen_rows = []
        for row, post in fresh:
            saved: list[dict] = []
            for index, url in enumerate(post.images[:IMAGES_PER_POST]):
                try:
                    data, media = providers.download(url)
                    saved.append(
                        dataset.save_image(
                            data,
                            media,
                            city_profile=profile.id,
                            source_id=row["domain"],
                            post_id=post.shortcode,
                            post_url=post.url,
                            posted_at=post.timestamp,
                            caption=post.caption,
                            location_name=post.location_name,
                            index=index,
                        )
                    )
                except Exception as e:  # noqa: BLE001 - one lost image is not a lost post
                    logger.warning(f"{post.url}: image {index} not saved: {e}")
            images += len(saved)
            seen_rows.append(
                {
                    "source_id": row["domain"],
                    "platform": "instagram",
                    "post_id": post.shortcode,
                    "posted_at": post.timestamp,
                    "run_id": run.id,
                }
            )
            posts_out.append(
                {
                    "source_id": row["domain"],
                    "source_name": row.get("name") or post.source_handle,
                    "source_kind": row.get("kind") or "venue",
                    "town": row.get("town") or "",
                    "handle": post.source_handle,
                    "owner": post.owner,
                    "shortcode": post.shortcode,
                    "url": post.url,
                    "type": post.type,
                    "caption": post.caption,
                    "timestamp": post.timestamp,
                    "location_name": post.location_name,
                    "bio_link": bio_links.get(post.source_handle),
                    "images": [
                        {
                            "sha256": s["sha256"],
                            "path": s["path"],
                            "media_type": s["media_type"],
                            "url": s["url"],
                        }
                        for s in saved
                    ],
                }
            )
        store.upsert(TABLE, seen_rows)
        result.update(posts=len(posts), new_posts=len(fresh), images=images)
        run.found(results=len(posts), candidates=len(fresh))
        logger.info(
            f"collect {profile.id}: {len(posts)} posts from {len(handles)} sources since {since}, "
            f"{len(fresh)} new, {images} images saved"
        )
    return {
        **result,
        "run_id": run.id,
        "status": run.status,
        "budget": run.line(),
        "posts_list": posts_out,
    }
