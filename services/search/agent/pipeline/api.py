"""The pipeline's routes, under /discovery, reached through the gateway's
admin-only `/api/admin/search/*` like the sweep's.

A stage answers 202 with a job row id and runs in a background task (plain
`def`, the threadpool, as api.py explains); the caller polls
GET /discovery/runs/{id} until its status leaves "running". The job row is the
stage's summary in the run registry; the provider calls under it are their
own rows.
"""

from collections.abc import Callable
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, HTTPException
from loguru import logger
from pydantic import BaseModel, Field

from agent.pipeline import collect as collect_stage
from agent.pipeline import discover as discover_stage
from agent.pipeline import extract as extract_stage
from agent.pipeline import profile as profiles
from agent.pipeline import profiling, registry, runs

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
    mode: Literal["intense", "review"] = "intense"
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


@router.post("/profile", status_code=202)
def profile(body: ProfileRequest, background: BackgroundTasks):
    """Stage 2 for one city: find and choose each source's channels."""
    city = _profile_or_404(body.city)
    job = runs.open_job(city.id, "profile", body.model_dump())
    background.add_task(
        _job,
        job,
        lambda: profiling.profile_sources(
            city.id, cap=body.cap, only=body.sources or None, job_id=job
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
