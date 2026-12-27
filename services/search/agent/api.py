"""SEARCH service API (Phase 5) — internal, reached via the gateway's
`/api/admin/search/*` (admin only).

A sweep persists a report and, with SEARCH_SWEEP_AUTO_WRITE on (the default),
writes its "new" candidates through the shared writer with
source='admin_search' as soon as it finishes. Off, sweeps stay dry-run and
approve replays from the stored report. Endpoints are
plain `def` — Starlette runs them in a threadpool, so blocking work never
starves the event loop (the Phase-3 SSE lesson, applied here).

Sweep and backfill answer 202 with a report id and finish in a background
task; callers poll GET /reports/{id} until the status leaves 'running'.
The synchronous shape died with Phase 6: PaaS proxies cut a silent 2–6 min
response long before the sweep returns.
"""

import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from laiive_shared import EventDraft, install_internal_auth, register_health
from laiive_shared.normalize import source_domain
from loguru import logger
from pydantic import BaseModel, Field

from agent import graph, learning, pages, reports, stats
from agent import sweep as city_sweep
from agent.pipeline import routes as pipeline_routes
from config import settings


@asynccontextmanager
async def _lifespan(app: FastAPI):
    # A sweep runs in this process, so none survives a restart; its report
    # would read "running" forever, and nothing can dismiss that. One blocking
    # call before the first request, never on a request path.
    try:
        stuck = reports.fail_running("the search service restarted during the run")
        if stuck:
            logger.warning(f"{stuck} report(s) were running at the last stop: failed")
    except Exception as e:  # noqa: BLE001 - the report store is no reason to stay down
        logger.warning(f"Could not check for reports left running: {e}")
    yield


app = FastAPI(title="laiive search", version="0.1.0", lifespan=_lifespan)

# /livez for the compose healthcheck — the `/health` below stays for humans.
register_health(app, service="search")

# Defence in depth behind the NetworkPolicy; unset key = no-op.
install_internal_auth(app, expected=settings.internal_api_key)

# The city discovery pipeline (agent/pipeline), under /discovery.
app.include_router(pipeline_routes.router)


@app.exception_handler(reports.ReportStoreError)
async def _report_store_error(request, exc):
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.get("/health")
def health():
    return {
        "status": "ok",
        "neo4j": "ok" if graph.check_neo4j() else "error",
        "extraction_model": settings.extraction_model,
    }


class SweepRequest(BaseModel):
    city: str = Field(min_length=1)
    max_pages: int | None = Field(None, ge=1, le=25)


@app.post("/sweep", status_code=202)
def sweep(body: SweepRequest, background: BackgroundTasks):
    """Dry-run discovery for one city; 202 now, results land on the report."""
    city = body.city.strip()
    report = reports.create_report(city)
    background.add_task(_run_sweep, report["id"], city, body.max_pages)
    return {"report_id": report["id"], "city": city, "status": "running"}


def _run_sweep(report_id: str, city: str, max_pages: int | None) -> None:
    # Plain def — BackgroundTasks runs it in the threadpool after the 202.
    try:
        result = city_sweep.sweep_city(city, max_pages)
        result.stats["pages_saved"] = _save_pages(report_id, result)
        reports.update_report(
            report_id,
            {
                "status": "dry_run",
                "candidates": [c.model_dump() for c in result.candidates],
                "stats": result.stats,
            },
        )
        logger.info(f"Sweep of {result.city}: {result.stats}")
    except Exception as e:  # noqa: BLE001 — a running report must never stay running
        logger.exception(f"Sweep of {city} failed")
        _mark_failed(report_id, e)
        return

    if not settings.sweep_auto_write:
        return
    # The same path a human approve takes with no indices: only candidates the
    # dry run marked "new", claimed first so a racing approve cannot double-write.
    selected = _new_candidates([c.model_dump() for c in result.candidates])
    try:
        written = _write_candidates(report_id, selected, approved_by=None)
    except Exception:  # noqa: BLE001 — the report stays as the record either way
        logger.exception(f"Auto-write of report {report_id} failed")
        return
    if written is None:
        logger.warning(f"Report {report_id} was approved before the auto-write")


def _save_pages(report_id: str, result: city_sweep.SweepResult) -> int:
    """How many page texts were kept. A full disk costs the study its text and
    never the report, so 0 on the report's stats is how the loss shows."""
    try:
        pages.save(report_id, result.city, result.pages)
    except Exception as e:  # noqa: BLE001 - the report matters more than its pages
        logger.error(f"Report {report_id}: its page text was not saved: {e}")
        return 0
    return len(result.pages)


def _new_candidates(candidates: list[dict]) -> list[tuple[int, dict]]:
    """Every candidate the dry run marked "new", with its position."""
    return [(i, c) for i, c in enumerate(candidates) if c.get("dedup_status") == "new"]


def _mark_failed(report_id: str, exc: Exception) -> None:
    try:
        reports.update_report(report_id, {"status": "failed", "error": str(exc)[:2000]})
    except reports.ReportStoreError as e:
        logger.error(f"Report {report_id} failed and could not be marked: {e}")


@app.get("/reports")
def get_reports(limit: int = 20, status: str = "", city: str = ""):
    """The review queue. `status` accepts one value or a comma-separated set."""
    return {
        "reports": reports.list_reports(
            min(max(limit, 1), 100), status=status or None, city=city or None
        )
    }


@app.get("/reports/{report_id}")
def get_report(report_id: str):
    return _report_or_404(report_id)


def _report_or_404(report_id: str) -> dict:
    report = reports.get_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="No such report")
    return report


def _conflict(report_id: str, what: str) -> HTTPException:
    # The CAS matches only dry_run, so say what state actually blocked it.
    current = reports.get_report(report_id)
    status = (current or {}).get("status") or "unknown"
    return HTTPException(
        status_code=409, detail=f"Report is not {what} (status: {status})"
    )


class DismissRequest(BaseModel):
    # Free text, for the admin's own benefit later. Never shown to a user.
    note: str = ""


@app.post("/reports/{report_id}/dismiss")
def dismiss(report_id: str, body: DismissRequest, x_user_id: str = Header("")):
    """Clear a report without writing any of it.

    A sweep that found only junk had no exit before this: the queue could only
    be emptied by approving, which is the wrong verb and the wrong side effect.
    """
    _report_or_404(report_id)

    reviewed_at = datetime.now(UTC).isoformat()
    if not reports.dismiss_report(
        report_id, _as_uuid(x_user_id), reviewed_at, body.note
    ):
        raise _conflict(report_id, "dismissable")
    logger.info(f"Report {report_id} dismissed by {x_user_id or 'unknown'}")
    return {"report_id": report_id, "status": "dismissed"}


class ApproveRequest(BaseModel):
    # Candidate positions to write; None = every candidate the dry run
    # marked "new". "exists" candidates are never written unless explicitly
    # indexed (and the writer's probe will still 409 a real duplicate).
    indices: list[int] | None = None


@app.post("/reports/{report_id}/approve")
def approve(report_id: str, body: ApproveRequest, x_user_id: str = Header("")):
    candidates = _report_or_404(report_id).get("candidates") or []
    if body.indices is None:
        selected = _new_candidates(candidates)
    else:
        bad = [i for i in body.indices if i < 0 or i >= len(candidates)]
        if bad:
            raise HTTPException(status_code=422, detail=f"No such candidates: {bad}")
        selected = [(i, candidates[i]) for i in body.indices]

    written = _write_candidates(report_id, selected, _as_uuid(x_user_id))
    if written is None:
        raise _conflict(report_id, "approvable")
    return written


def _write_candidates(
    report_id: str, selected: list[tuple[int, dict]], approved_by: str | None
) -> dict | None:
    """Claim the report, write the selected candidates, record what happened.

    None when the claim is lost (the report is no longer dry_run). Shared by a
    human approve and the sweep's own auto-write; approved_by is None for the
    latter.
    """
    # Claim before writing. A read-then-check let two concurrent approves both
    # pass and write the same candidates twice; the writer's dedup probe would
    # have caught most of it, but not the wasted geocodes and embeddings.
    approved_at = datetime.now(UTC).isoformat()
    if not reports.claim_report(report_id, approved_by, approved_at):
        return None

    results = []
    written_domains: list[str] = []
    for index, candidate in selected:
        draft = EventDraft(**(candidate.get("draft") or {}))
        # The page this was read off. It has been on the candidate since the
        # sweep and was dropped here, which left the card promising a source
        # it could not name.
        source_url = candidate.get("source_url") or ""
        outcome = graph.write_event(draft, source_url)
        if outcome.status == "created":
            written_domains.append(source_domain(source_url))
        results.append(
            {
                "index": index,
                "status": outcome.status,
                "uid": outcome.uid,
                "name": outcome.name or draft.name,
                "message": outcome.message,
                "warnings": outcome.warnings,
            }
        )

    created = sum(1 for r in results if r["status"] == "created")
    # The only signal in the ranking that survives the writer's own duplicate
    # and validity probes: a site whose listings parse but never write is not
    # actually producing events.
    learning.record_writes(written_domains)
    # The report is already marked approved by the claim above; this only records
    # what the writes did. The graph writes are committed, so a failure here must
    # not turn them into a 502 that hides what was written.
    warnings = []
    patch: dict = {"write_results": results}
    if results and all(r["status"] == "error" for r in results):
        # Nothing reached the graph (2026-10-15: Aura answered every row with
        # "Failed to obtain connection towards 'WRITE' server"). Left approved,
        # the report could never be approved again with nothing written, so it
        # goes back to the queue.
        patch.update({"status": "dry_run", "approved_by": None, "approved_at": None})
        warnings.append("No event was written; the report is back in the queue.")
    try:
        reports.update_report(report_id, patch)
    except reports.ReportStoreError as e:
        logger.error(f"Report {report_id} written but results not recorded: {e}")
        warnings.append(f"Events written, but the report update failed: {e}")
    logger.info(
        f"Report {report_id} approved by {approved_by or 'the sweep'}: "
        f"{created}/{len(results)} created"
    )
    return {
        "report_id": report_id,
        "created": created,
        "results": results,
        "warnings": warnings,
    }


def _as_uuid(value: str) -> str | None:
    """approved_by is a uuid column; anything else must not break the update."""
    try:
        return str(uuid.UUID(value))
    except (ValueError, AttributeError, TypeError):
        return None


class BackfillRequest(BaseModel):
    max_venues: int = Field(25, ge=1, le=200)


@app.get("/stats")
def dashboard_stats():
    """Everything the admin dashboard renders, in one call — the gateway rate
    limit is per-user across all of /api/*, so the dashboard gets one request,
    not one per section."""
    return stats.build()


@app.post("/backfill", status_code=202)
def backfill(background: BackgroundTasks, body: BackfillRequest | None = None):
    """Fill missing embeddings and venue locations; bounded and idempotent."""
    report = reports.create_report(None, kind="backfill")
    background.add_task(
        _run_backfill, report["id"], (body or BackfillRequest()).max_venues
    )
    return {"report_id": report["id"], "status": "running"}


def _run_backfill(report_id: str, max_venues: int) -> None:
    try:
        result = graph.run_backfill(max_venues)
        reports.update_report(
            report_id, {"status": "done", "stats": result.model_dump()}
        )
        logger.info(f"Backfill: {result}")
    except Exception as e:  # noqa: BLE001 — a running report must never stay running
        logger.exception("Backfill failed")
        _mark_failed(report_id, e)
