"""Pusher API — multimodal event submission via chat, voice and image."""

import asyncio
import threading
import time
from datetime import date
from typing import List, Literal, Optional

import httpx
from fastapi import FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from laiive_shared import (
    ALLOWED_AUDIO_SUFFIXES,
    AudioTooLarge,
    Done,
    Error,
    EventDraft,
    FormExtracted,
    MessageDelta,
    Status,
    UnsupportedAudioFormat,
    WalkState,
    install_internal_auth,
    register_health,
    request_id_from,
    setup_tracing,
    sse_frame,
)
from loguru import logger
from openai import APITimeoutError
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from config import settings

from . import graph, push_records
from .conversation import WalkInput, process_turn
from .converters import (
    TooMuchToRead,
    UnreadableDocument,
    document_to_text,
    image_to_text,
    translate,
)
from .scripts import extraction_cases

app = FastAPI(title="laiive pusher API", version="0.3.0")

# No CORS middleware on purpose: browser traffic terminates at the gateway, and
# the service is only reachable through it (compose `expose`s it, `make start-*`
# binds 127.0.0.1). The SERVICE_CORS_ALLOW_ORIGINS escape hatch existed for the
# Phase 3 frontend that still called 8002/8003 directly; that frontend is gone.

# /livez for Fly's checks and the compose healthcheck — the deep `/health` below
# stays for humans.
register_health(app, service="pusher")

# Defence in depth behind the NetworkPolicy — matters most here, since this is
# the service that writes. Unset key = no-op (local runs, compose, tests).
install_internal_auth(app, expected=settings.internal_api_key)

# The OpenAI clients are module-level in conversation.py, converters.py and
# graph.py. The instrumentor patches the openai module, so all three are covered
# without being touched — but only if this runs before they issue their first
# call, which module scope guarantees.
tracing_on = setup_tracing(
    "pusher",
    enabled=settings.phoenix_enabled,
    endpoint=settings.phoenix_collector_endpoint,
    api_key=settings.phoenix_api_key,
)


# ============== Pydantic Models ==============


# The page sends the last of them only (`pro/api/push.ts`): a walk of 25 events
# with one correction each is 99.
MAX_MESSAGES = 200


class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatStreamRequest(BaseModel):
    messages: List[Message] = Field(max_length=MAX_MESSAGES)
    walk: Optional[WalkInput] = None


class ValidateEventRequest(BaseModel):
    """The full draft the review form approved.

    A draft carries genre, venue_type, address, price ranges and a real
    timestamp. The flat `event` payload that flattened all of that away went
    with the old frontend.
    """

    draft: EventDraft
    # owner identity is the gateway's X-User-Id header; a body user_id is ignored

    # An existing graph venue the form picked from /api/venues. Beside the
    # draft rather than on it for the same reason source_url is a writer
    # argument: drafts round-trip through an LLM mid-walk, and an invented
    # uid must die on the writer's MATCH, not name a venue.
    venue_uid: str | None = None


# ============== Helpers ==============


def _record(request_id: str, *, start: float, **fields) -> None:
    """Fire-and-forget the write verdict, off the caller's latency.

    A daemon thread for the same reason the retriever's eval_records write uses
    one, and with the same ceiling: unbounded at high write rates, and a thread
    caught mid-POST at shutdown loses its record. Writes are hand-triggered
    today, so that is a long way off — but see _write_eval_record in the
    retriever for the upgrade path when it is not.

    ponytail: duplicated rather than shared with the retriever's copy. Five
    lines, and the two are likely to diverge (this one should grow a bounded
    queue first, since a scheduled sweep will burst).
    """
    threading.Thread(
        target=push_records.write,
        args=(request_id,),
        kwargs={**fields, "latency_ms": int((time.perf_counter() - start) * 1000)},
        daemon=True,
    ).start()


STATUS_CODES = {"invalid": 422, "duplicate": 409, "not_found": 404}


def _raise_for(result) -> None:
    """The verdict-to-HTTP half both write helpers used to spell out in full.

    `not_found` cannot come back from a create, and mapping it anyway costs a
    dict entry rather than a second copy of this function.
    """
    code = STATUS_CODES.get(result.status)
    if code:
        raise HTTPException(code, result.message)
    if result.status == "error":
        # A waking Aura already survived one in-process retry by now; tell the
        # promoter something they can act on rather than a bare 500.
        if graph.is_transient_graph_error(result.message):
            raise HTTPException(
                503,
                "The events database is briefly unavailable — "
                "please try again in a moment.",
            )
        raise HTTPException(500, result.message)


def _write_or_raise(
    draft: EventDraft,
    owner_id: str | None,
    venue_uid: str | None = None,
    request_id: str = "",
):
    start = time.perf_counter()
    result = graph.write_event(draft, owner_id=owner_id, venue_uid=venue_uid)
    # Before the raises, not after: duplicate, invalid and error all leave this
    # function as HTTPExceptions, and those are the verdicts worth having.
    _record(
        request_id,
        start=start,
        kind="create",
        entity_type="event",
        result=result,
        user_id=owner_id,
        draft=draft.model_dump(mode="json"),
    )
    if result.status == "duplicate" and result.own:
        # The page says "published", not "already there", and moves on.
        raise HTTPException(409, {"message": result.message, "code": "own_event"})
    _raise_for(result)
    return result


def _updated_or_raise(
    result,
    request_id: str = "",
    entity_type: str = "event",
    user_id: str | None = None,
    start: float | None = None,
):
    """Map an UpdateResult onto HTTP, mirroring _write_or_raise."""
    _record(
        request_id,
        start=start if start is not None else time.perf_counter(),
        kind="edit",
        entity_type=entity_type,
        result=result,
        user_id=user_id,
    )
    _raise_for(result)
    return result.model_dump()


# ============== Health ==============


@app.get("/health")
def health():
    checks = {"api": "ok", "neo4j": "unknown"}
    try:
        graph.verify_connectivity()
        checks["neo4j"] = "ok"
    except Exception as e:
        logger.warning(f"Neo4j health check failed: {e}")
        checks["neo4j"] = "error"
    all_ok = all(v == "ok" for v in checks.values())
    return {
        "status": "ok" if all_ok else "degraded",
        "checks": checks,
        # Not a check: a failed verdict record never degrades a write, by
        # design. Reported so a rotated service-role key cannot quietly empty
        # push_records while this endpoint keeps saying ok. Process-local.
        "telemetry": {
            "push_records_writes_failed": push_records.writes_failed,
            "tracing": tracing_on,
        },
    }


# ============== SSE Chat ==============


@app.post("/chat/stream")
async def chat_stream(request: ChatStreamRequest, raw: Request):
    """Submission chat. One clarification round, then the form — always."""
    if not request.messages:
        raise HTTPException(400, "No messages provided")
    # This was a locally minted uuid4, which meant the service's logs and its
    # done frame carried an id that appeared in no table: the gateway had
    # already written conversation_logs under its own. Same contract as the
    # retriever now.
    request_id = request_id_from(raw)
    messages = [{"role": m.role, "content": m.content} for m in request.messages]
    return StreamingResponse(
        _generate(request_id, messages, request.walk),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "X-Request-ID": request_id,
        },
    )


async def _generate(request_id: str, messages: list[dict], walk: WalkInput | None):
    """Named-event frames: form.extracted replaces the sentinel.

    A conversation that carries several events (a spreadsheet, a line-up)
    walks them one per turn: walk.state carries the whole set for the client
    to persist and echo back, form.extracted only the event under the cursor.
    A single event stays one form.extracted, index 0 of 1, also when the page
    sends its open form back (`walk` with one draft).
    """
    try:
        yield sse_frame(Status(state="extracting"))
        turn = await asyncio.to_thread(process_turn, messages, walk, graph._geocoder)
        if turn.walk:
            total = len(turn.drafts)
            yield sse_frame(
                WalkState(
                    drafts=turn.drafts,
                    missing=turn.missing,
                    doubts=turn.doubts,
                    cursor=turn.cursor,
                    total=total,
                )
            )
            yield sse_frame(
                FormExtracted(
                    draft=turn.drafts[turn.cursor],
                    missing=turn.missing[turn.cursor],
                    corrections=turn.corrections[turn.cursor],
                    doubts=turn.doubts[turn.cursor],
                    index=turn.cursor,
                    total=total,
                )
            )
        elif turn.show_form:
            yield sse_frame(
                FormExtracted(
                    draft=turn.drafts[0],
                    missing=turn.missing[0],
                    corrections=turn.corrections[0],
                    doubts=turn.doubts[0],
                    index=0,
                    total=1,
                )
            )
        # Empty when the reply model failed: the page then says a line of its own.
        if turn.reply:
            yield sse_frame(MessageDelta(text=turn.reply))
    except Exception as e:
        logger.error(f"[{request_id}] SSE stream error: {e}", exc_info=True)
        yield sse_frame(_error_for(e))
    yield sse_frame(Done(request_id=request_id))


def _error_for(e: Exception) -> Error:
    """What the page can tell a promoter to do about it: it words the two codes
    itself, in their language, and keeps the form as it was."""
    if isinstance(e, APITimeoutError):
        return Error(code="timeout", message="That took too long. Try again.")
    if isinstance(e, TooMuchToRead):
        return Error(code="too_long", message="That is too much at once. Send less.")
    return Error(code="internal_error", message="Something went wrong.")


# ============== Multimodal ingestion ==============


@app.post("/ingest")
async def ingest(
    file: UploadFile | None = File(None),
):
    """Turn any input modality into plain text.

    Flyer photo and PDF/DOCX reduce to text here; the client
    then appends that text to the conversation as an ordinary user message and
    the normal turn extracts the fields. That is the whole point of this
    endpoint: **one** extraction path over the whole conversation, so a photo
    that supplies the venue and a follow-up sentence that supplies the price
    merge into one draft without any client-side merge rules.

    Returns `{kind, source, text}`. Extraction deliberately does not happen
    here — /chat/stream owns it. Nor does a recording: the page sends it to the
    public chat's `/api/transcribe`, which pays for its first 90 seconds only.
    """
    if file is None:
        raise HTTPException(400, "Send a file")

    payload = await file.read()
    filename = file.filename or "upload"
    content_type = file.content_type or ""

    try:
        if content_type.startswith("audio/") or filename.lower().endswith(
            ALLOWED_AUDIO_SUFFIXES
        ):
            raise HTTPException(415, "Recordings are read at /api/transcribe.")
        elif content_type.startswith("image/"):
            text = await run_in_threadpool(image_to_text, payload, content_type)
            kind = "image"
        else:
            text = await run_in_threadpool(document_to_text, payload, filename)
            kind = "document"
    except HTTPException:
        raise
    except (UnreadableDocument, ValueError) as e:
        raise HTTPException(400, str(e)) from e
    except APITimeoutError as e:
        raise HTTPException(504, "Reading that file took too long.") from e
    except Exception as e:
        logger.error(f"Ingestion of {filename} ({content_type}) failed: {e}")
        raise HTTPException(502, "Could not read that file") from e

    if not text.strip():
        raise HTTPException(422, f"No readable event information in {filename}")

    return {"kind": kind, "source": filename, "text": text}


# ============== The admin console's review boxes ==============


class TranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    to: str = Field(min_length=2, max_length=8)


@app.post("/translate")
async def translate_text(body: TranslateRequest):
    """The owner's words in the set's language (docs/plans/admin-reviews.md,
    part 2), as a suggestion the owner takes or edits. Admin only, through the
    gateway's /api/admin/push/translate."""
    try:
        text = await run_in_threadpool(translate, body.text, body.to)
    except Exception as e:
        logger.error(f"translate failed: {e}")
        raise HTTPException(502, "Could not translate that.") from e
    return {"text": text}


def _add_extraction_case(
    data: bytes,
    filename: str,
    language: str,
    source: str,
    today: date,
    case_id: str | None,
) -> dict:
    with httpx.Client(timeout=120.0) as client:
        return extraction_cases.add_case(
            client, data, filename, language, source, today, case_id
        )


@app.post("/extraction-cases", status_code=201)
async def add_extraction_case(
    file: UploadFile = File(...),
    language: str = Form(min_length=2, max_length=8),
    source: str = Form(min_length=1, max_length=400),
    today: str | None = Form(None),
    case_id: str | None = Form(None, max_length=80),
):
    """One flyer, voice note or document into the publisher's extraction set
    (docs/plans/admin-reviews.md, part 2, step 10), as `add` does from the
    laptop: the pusher's own reader, the file in the `extraction` bucket, the
    drafts, the row waiting for its label. Admin only, through the gateway's
    /api/admin/push/extraction-cases."""
    try:
        day = date.fromisoformat(today) if today else date.today()
    except ValueError as e:
        raise HTTPException(422, "today must be a day, YYYY-MM-DD") from e
    data = await file.read()
    filename = file.filename or "upload"
    try:
        row = await run_in_threadpool(
            _add_extraction_case, data, filename, language, source, day, case_id
        )
    except AudioTooLarge as e:
        raise HTTPException(413, str(e)) from e
    except (UnsupportedAudioFormat, UnreadableDocument, ValueError) as e:
        raise HTTPException(400, str(e)) from e
    except RuntimeError as e:
        # No Supabase key on this pusher: the set cannot be written from here.
        raise HTTPException(503, str(e)) from e
    except Exception as e:
        logger.error(f"extraction case {filename} failed: {e}")
        raise HTTPException(502, "Could not add that file.") from e
    return {
        "id": row["id"],
        "kind": row["kind"],
        "drafts": len(row["drafts"]),
        "text": row["text"],
    }


# ============== Validation / Publication ==============


@app.post("/validate-event")
async def validate_event(
    request: ValidateEventRequest,
    raw: Request,
    x_user_id: Optional[str] = Header(None),
):
    """Publish a form-approved event — the only write trigger."""
    draft = request.draft
    # owner identity comes only from the gateway-verified header, never the body.
    # The write blocks for a dedup probe, two geocodes (>=1 s each on a cache miss)
    # and the MERGE — off the event loop, or one submission stalls the whole
    # process. Same shape as `/chat/stream` above.
    result = await asyncio.to_thread(
        _write_or_raise, draft, x_user_id, request.venue_uid, request_id_from(raw)
    )
    return {
        "success": True,
        "event_id": result.uid,
        "event_name": result.name,
        "artist": draft.artists[0] if draft.artists else None,
        "venue": result.venue,
        "city": result.city,
        "warnings": result.warnings,
        # What this write brought into existence. The gateway records ownership
        # from it: you own what you made, and a venue this event merely names
        # is somebody else's room.
        "venue_uid": result.venue_uid,
        "venue_created": result.venue_created,
        "artist_uids_created": result.artist_uids_created,
    }


# ============== Owner edits (Phase E) ==============
#
# One thin handler over the shared update functions, reachable only through the
# gateway (internal key + explicit named routes there): authorization is the
# gateway's user_may_edit question, asked BEFORE it calls here, and the audit
# row is its to write AFTER — this service only performs the graph write.


class EditRequest(BaseModel):
    """PATCH body: only the fields to change; an explicit null clears."""

    fields: dict


# Three named paths, not one /{collection}/{uid}: a catch-all would answer 405
# or 422 on every other two-segment path, where these answer 404.
@app.patch("/events/{uid}")
@app.patch("/venues/{uid}")
@app.patch("/artists/{uid}")
async def edit(
    uid: str,
    request: EditRequest,
    raw: Request,
    x_user_id: Optional[str] = Header(None),
):
    start = time.perf_counter()
    # Looked up per call, so tests patching graph's functions take effect.
    update, entity_type = {
        "events": (graph.update_event, "event"),
        "venues": (graph.update_venue, "venue"),
        "artists": (graph.update_artist, "artist"),
    }[raw.url.path.split("/")[1]]
    result = await asyncio.to_thread(update, uid, request.fields)
    return _updated_or_raise(
        result, request_id_from(raw), entity_type, x_user_id, start
    )
