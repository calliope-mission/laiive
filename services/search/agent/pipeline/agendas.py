"""Stage 3b: the web agendas, weekly.

Stage 2 marks a source's website `tavily_extract` when its page carries
dates (a dated agenda). Nothing read those pages until now: the weekly sweep
only fetches the hand list in `learning.SEED_SOURCES`, never the registry,
so the owner saw a queue made of Instagram flyers alone (2026-11-10).

Here every active source's dated page is fetched with Tavily extract (one
credit per five pages), read by the sweep's page extractor, and each draft
goes through the same queue writer as a flyer (`extract.enqueue`): the past
dropped, the dedup rings, the confidence, the trusted gate. Nothing reaches
the graph without the owner unless the source is trusted. A page's text is
taken at the caption's word: a stated field is 0.9, like the caption's.
"""

from __future__ import annotations

from datetime import datetime

from laiive_shared import EventDraft
from loguru import logger

from agent import page_reader, tavily
from agent.pipeline import extract
from agent.pipeline import city_profile as profiles
from agent.pipeline import registry
from agent.pipeline.runs import Run

KIND = "web_agenda"
PAGE_CAP = 60
PAGE_CONFIDENCE = 0.9
# gpt-4o-mini over one page head of 12k characters, for the budget guard.
PAGE_USD_ESTIMATE = 0.003


def _same_page(a: str, b: str) -> bool:
    strip = lambda u: u.lower().split("#")[0].rstrip("/").replace("://www.", "://")  # noqa: E731
    return strip(a) == strip(b)


def agenda_pages(rows: list[dict]) -> list[tuple[dict, str]]:
    """(source row, url) for every website channel chosen as a dated agenda."""
    pages: list[tuple[dict, str]] = []
    for row in rows:
        for channel in registry.channels_of(row):
            if (
                channel.type == "website"
                and channel.url
                and channel.method == "tavily_extract"
                and not any(_same_page(channel.url, u) for _, u in pages)
            ):
                pages.append((row, channel.url))
    return pages


def record_of(draft: EventDraft) -> dict:
    """The per-field read the review page shows: what the page stated."""
    return {
        field: {
            "value": getattr(draft, field, None),
            "confidence": PAGE_CONFIDENCE if getattr(draft, field, None) else 0.0,
            "origin": "page",
        }
        for field in extract.REQUIRED
    }


def read_agendas(
    city_id: str,
    *,
    cap: int | None = None,
    job_id: str | None = None,
    now: datetime | None = None,
) -> dict:
    """Run Stage 3b for one city; the stage's summary."""
    profile = profiles.load(city_id)
    now = now or datetime.now()
    pages = agenda_pages(registry.rows(profile.id, "active"))[: cap or PAGE_CAP]
    by_url = {url: row for row, url in pages}
    counts = {
        "pages": len(pages),
        "fetched": 0,
        "pages_with_events": 0,
        "items": 0,
        "pending": 0,
        "duplicates": 0,
        "written": 0,
        "undated": 0,
        "skipped_past": 0,
        "not_music": 0,
    }
    rates = extract.approval_rates(sorted({row["domain"] for row, _ in pages}))
    seen = extract.pending_keys(profile.id)
    request = {"pages": len(pages), "job_id": job_id}
    with (
        Run(profile.id, "collect", KIND, "tavily", request) as fetch_run,
        Run(profile.id, "extract", KIND, "openai", request) as read_run,
    ):
        fetch_run.result = read_run.result = counts
        urls = list(by_url)
        for at in range(0, len(urls), tavily.EXTRACT_MAX_URLS):
            batch = urls[at : at + tavily.EXTRACT_MAX_URLS]
            credits = tavily.extract_credits(len(batch))
            if not fetch_run.try_charge(credits):
                break
            hits = tavily.extract(batch)
            # Only successes are billed.
            fetch_run.spend(units=tavily.extract_credits(len(hits)) - credits)
            stopped = False
            for hit in hits:
                row = next(
                    (r for u, r in by_url.items() if _same_page(u, hit.url)), None
                )
                if row is None:
                    continue
                counts["fetched"] += 1
                if not read_run.try_charge(units=1, usd=PAGE_USD_ESTIMATE):
                    stopped = True
                    break
                town = row.get("town") or profile.name
                drafts = page_reader.extract_events_from_page(
                    hit.raw_content or hit.content,
                    url=hit.url,
                    city=town,
                    vouched=True,
                )
                if drafts:
                    counts["pages_with_events"] += 1
                for draft in drafts:
                    # The page's own town only when it names a comune the city
                    # knows; a promoter's site lists nights all over the province.
                    draft.city = profile.comune_of(draft.city or "") or town
                    # "club" under Ink Club is Ink Club; "Sala 2" is a room.
                    place, room = extract.split_room(
                        draft.venue or "", row["name"], row.get("kind") or "venue"
                    )
                    draft.venue = place or draft.venue
                    draft.stage = draft.stage or room
                    extract.enqueue(
                        profile,
                        draft,
                        record_of(draft),
                        [],
                        meta={
                            "source_id": row["domain"],
                            "platform": "web",
                            "post_id": None,
                            "source_url": hit.url,
                            "image_sha256": None,
                            "raw_text": None,
                        },
                        source=row,
                        rate=rates.get(row["domain"]),
                        seen=seen,
                        counts=counts,
                        job_id=job_id,
                        now=now,
                    )
            if stopped:
                break
        fetch_run.found(results=counts["fetched"])
        read_run.found(
            results=counts["pages_with_events"],
            candidates=counts["items"],
            duplicates=counts["duplicates"],
        )
        logger.info(
            f"agendas {profile.id}: {counts['fetched']} of {len(pages)} pages read, "
            f"{counts['items']} items, {counts['pending']} pending"
        )
    return {
        **counts,
        "job_id": job_id,
        "budget": [fetch_run.line(), read_run.line()],
    }
