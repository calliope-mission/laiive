"""The pipeline's routes, under /discovery, reached through the gateway's
admin-only `/api/admin/search/*` like the sweep's.

A stage answers 202 with a job row id and runs in a background task (plain
`def`, the threadpool, as agent/api.py explains); the caller polls
GET /discovery/runs/{id} until its status leaves "running". The job row is the
stage's summary in the run registry; the provider calls under it are their
own rows.
"""

from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException
from loguru import logger
from pydantic import BaseModel, Field

from agent.pipeline import agendas
from agent.pipeline import collect as collect_stage
from agent.pipeline import discover as discover_stage
from agent.pipeline import evaluate
from agent.pipeline import extract as extract_stage
from agent.pipeline import city_profile as profiles
from agent.pipeline import profiling, registry, review, runs

router = APIRouter(prefix="/discovery")


def _profile_or_404(city: str) -> profiles.CityProfile:
    try:
        return profiles.load(city.strip())
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e


def _job(job_id: str, work: Callable[[], dict]) -> None:
    try:
        runs.close_job(job_id, work())
    except Exception as e:  # noqa: BLE001 - a running job must never stay running
        logger.exception(f"job {job_id} failed")
        runs.close_job(job_id, {}, error=str(e)[:2000])


class DiscoverRequest(BaseModel):
    city: str = Field(min_length=1)
    # extend: only the pairs no run has searched yet (new comuni, areas, terms).
    mode: Literal["intense", "review", "extend"] = "intense"
    # Searches at most; the run's own budget cap applies on top.
    cap: int | None = Field(None, ge=1, le=200)


@router.post("/discover", status_code=202)
def discover(body: DiscoverRequest, background: BackgroundTasks):
    """Stage 1 for one city: 202 now, the summary lands on the job row."""
    profile = _profile_or_404(body.city)
    job = runs.open_job(profile.id, "discover", body.model_dump())
    background.add_task(
        _job,
        job,
        lambda: discover_stage.discover(
            profile.id, body.mode, cap=body.cap, job_id=job
        ),
    )
    return {"run_id": job, "city": profile.id, "status": "running"}


class ProfileRequest(BaseModel):
    city: str = Field(min_length=1)
    # Sources at most; the providers' run caps apply on top.
    cap: int | None = Field(None, ge=1, le=200)
    # Registry keys to probe again whatever their state; empty = every
    # candidate or active source with no checked channel.
    sources: list[str] = []
    # Re-check the known websites only: the agenda sub-page, no search, no
    # Instagram (Tavily extract alone).
    websites: bool = False


@router.post("/profile", status_code=202)
def profile(body: ProfileRequest, background: BackgroundTasks):
    """Stage 2 for one city: find and choose each source's channels."""
    city = _profile_or_404(body.city)
    job = runs.open_job(city.id, "profile", body.model_dump())
    background.add_task(
        _job,
        job,
        lambda: profiling.profile_sources(
            city.id,
            cap=body.cap,
            only=body.sources or None,
            websites=body.websites,
            job_id=job,
        ),
    )
    return {"run_id": job, "city": city.id, "status": "running"}


def _collect_job(city_id: str, cap: int | None, job: str) -> dict:
    """Stage 3 then Stage 4 in one job: the posts collected are read into
    review items at once, while their images are fresh on disk."""
    summary = collect_stage.collect(city_id, cap=cap, job_id=job)
    posts = summary.pop("posts_list", [])
    if not posts:
        return {**summary, "extract": None}
    profile = profiles.load(city_id)
    sources = {row["domain"]: row for row in registry.rows(profile.id)}
    extracted = extract_stage.extract_posts(profile, posts, sources, job_id=job)
    return {
        **summary,
        "extract": extracted,
        "candidates": extracted["items"],
        "duplicates": extracted["duplicates"],
    }


class CollectRequest(BaseModel):
    city: str = Field(min_length=1)
    # New posts at most this run; the Apify run cap applies on top.
    cap: int | None = Field(None, ge=1, le=500)


@router.post("/collect", status_code=202)
def collect(body: CollectRequest, background: BackgroundTasks):
    """Stage 3 (and 4, once wired) for one city: the new posts of every
    active Instagram source, their images into the dataset."""
    city = _profile_or_404(body.city)
    job = runs.open_job(city.id, "collect", body.model_dump())
    background.add_task(_job, job, lambda: _collect_job(city.id, body.cap, job))
    return {"run_id": job, "city": city.id, "status": "running"}


@router.post("/agendas", status_code=202)
def read_agendas(body: CollectRequest, background: BackgroundTasks):
    """Stage 3b for one city: every active source's dated web agenda, read
    into the review queue."""
    city = _profile_or_404(body.city)
    job = runs.open_job(city.id, "collect", {**body.model_dump(), "kind": agendas.KIND})
    background.add_task(
        _job, job, lambda: agendas.read_agendas(city.id, cap=body.cap, job_id=job)
    )
    return {"run_id": job, "city": city.id, "status": "running"}


@router.get("/runs")
def list_runs(city: str = "", limit: int = 50):
    """The run registry, newest first, with this month's spend per provider."""
    return {
        "runs": runs.recent(city or None, min(max(limit, 1), 500)),
        "month": runs.month_summary(city or None),
    }


@router.get("/runs/{run_id}")
def get_run(run_id: str):
    row = runs.get(run_id)
    if row is None:
        raise HTTPException(status_code=404, detail="No such run")
    return row


@router.get("/cities")
def cities():
    return {"cities": profiles.available()}


class PruneRequest(BaseModel):
    city: str = Field(min_length=1)


@router.post("/prune")
def prune(body: PruneRequest):
    """Candidates whose Maps category the city profile drops (town halls,
    clinics, cooperatives) are set `dropped` so Stage 2 never probes them.
    Synchronous: one read, one write."""
    profile = _profile_or_404(body.city)
    return registry.prune(profile)


@router.get("/eval")
def evaluation(city: str, days: int = 7, week: bool = False, record: bool = True):
    """Stage 5: the metrics over the last `days`, from the owner's decisions;
    `week` adds the improvement summary. Synchronous: a few table reads."""
    profile = _profile_or_404(city)
    return evaluate.evaluate(
        profile.id, days=min(max(days, 1), 365), week=week, record=record
    )


# ── the review queue ─────────────────────────────────────────────────────────


@router.get("/review")
def review_items(
    city: str = "", status: str = "pending", source: str = "", limit: int = 100
):
    """The queue: `status` takes one value, a comma-separated set, or "" for all."""
    return {
        "items": review.list_items(
            city or None, status or None, source or None, min(max(limit, 1), 500)
        )
    }


@router.get("/review/reasons")
def review_reasons():
    return {"reasons": list(review.REJECT_REASONS)}


@router.get("/review/sources")
def review_sources(city: str):
    return {"sources": review.sources(city)}


class SourceUpdate(BaseModel):
    registry_status: Literal["candidate", "active", "silent", "dropped"] | None = None
    trusted: bool | None = None
    notes: str | None = None
    kind: str | None = None
    town: str | None = None
    name: str | None = None
    reviewed: bool | None = None


@router.post("/review/sources/{domain:path}")
def review_source_update(domain: str, body: SourceUpdate):
    try:
        return review.update_source(domain, body.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


class MissedRequest(BaseModel):
    city: str = Field(min_length=1)
    name: str = Field(min_length=1)
    date: str = Field(min_length=4)
    venue: str = ""
    town: str = ""
    url: str = ""
    source_id: str = ""
    note: str = ""


@router.post("/review/missed", status_code=201)
def review_missed(body: MissedRequest, x_user_id: str = Header("")):
    city = _profile_or_404(body.city)
    return review.add_missed(city.id, body.model_dump(), x_user_id)


@router.get("/review/{item_id}")
def review_item(item_id: str):
    item = review.get_item(item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="No such item")
    return item


class DecisionRequest(BaseModel):
    status: Literal["approved", "rejected"]
    # Per field: {verdict: ok|changed, value, comment}.
    decisions: dict[str, dict] = {}
    reject_reason: str | None = None


@router.post("/review/{item_id}")
def review_decide(item_id: str, body: DecisionRequest, x_user_id: str = Header("")):
    """Approve writes one event through the shared writer; the click is the
    owner's OK for that event. Reject keeps the reason."""
    try:
        return review.decide(
            item_id, body.status, body.decisions, body.reject_reason, x_user_id
        )
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except review.ReviewError as e:
        code = 502 if "writer" in str(e) else 409
        raise HTTPException(status_code=code, detail=str(e)) from e
