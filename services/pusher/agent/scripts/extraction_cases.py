"""The extraction set between the dataset file and the admin console.

The console labels the publisher's cases (docs/plans/admin-reviews.md, part 2,
step 8; Supabase `extraction_cases`, migration 40). This script, run by the
owner from services/pusher with the root .env, moves cases in and out:

    uv run --no-sync python -m agent.scripts.extraction_cases seed
        The dataset's cases (evals/datasets/extraction/test_cases.json) into
        the table, each read live by the pusher so the console shows what it
        extracted. A case already there is replaced, label included.

    uv run --no-sync python -m agent.scripts.extraction_cases add FILE \
        --language it --source "a flyer from Druso's window" [--today 2026-11-18] [--id slug]
        One flyer, voice note or document: read by the pusher's own reader
        (vision, Whisper, the text layer), the file uploaded to the
        `extraction` bucket, the drafts extracted, the row inserted unlabelled.
        The console's "Add" button does the same through the pusher's
        POST /extraction-cases (`add_case` below serves both).

    uv run --no-sync python -m agent.scripts.extraction_cases export
        The labelled rows back into the dataset file, the files beside it
        under evals/datasets/extraction/media/, so `make evals-pusher` reads
        the set the owner labelled. A case's `known_gap` in the file is kept.

Every write is the owner's: the service role key comes from their .env, and
nothing here runs on a schedule.
"""

import argparse
import json
import mimetypes
import re
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
from laiive_shared import EventDraft

from config import settings

from ..converters import (
    EXTRACTION_PROMPT_VERSION,
    audio_to_text,
    document_to_text,
    extract_drafts_from_text,
    image_to_text,
)

DATASET = Path(__file__).resolve().parents[2] / "evals" / "datasets" / "extraction"
CASES_FILE = DATASET / "test_cases.json"
MEDIA = DATASET / "media"
BUCKET = "extraction"
TABLE = "extraction_cases"
AUDIO_SUFFIXES = (".webm", ".ogg", ".oga", ".mp3", ".m4a", ".mp4", ".wav", ".opus")
IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp")


def kind_of(name: str | Path) -> str:
    suffix = Path(name).suffix.lower()
    if suffix in AUDIO_SUFFIXES:
        return "audio"
    if suffix in IMAGE_SUFFIXES:
        return "image"
    return "document"


def read_bytes(data: bytes, filename: str) -> str:
    """The pusher's own reading of a file, as /ingest does it."""
    kind = kind_of(filename)
    if kind == "audio":
        return audio_to_text(data, filename)
    if kind == "image":
        return image_to_text(data, mimetypes.guess_type(filename)[0] or "image/jpeg")
    return document_to_text(data, filename)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def drafts_json(drafts: list[EventDraft]) -> list[dict]:
    return [draft.model_dump(mode="json", exclude_none=True) for draft in drafts]


def read_with() -> dict:
    return {
        "model": settings.conversation_model,
        "prompt_version": EXTRACTION_PROMPT_VERSION,
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
    }


def row_of(case: dict, drafts: list[EventDraft]) -> dict:
    """A dataset case as a table row, what the pusher read beside it."""
    return {
        "id": case["id"],
        "kind": case.get("kind", "text"),
        "language": case["language"],
        "source": case["source"],
        "today": case["today"],
        "text": case["text"],
        "media_path": case.get("media_path"),
        "media_type": case.get("media_type"),
        "drafts": drafts_json(drafts),
        "read_with": read_with(),
        "expect": case.get("expect"),
        "note": case.get("note"),
    }


def case_of(row: dict, known_gaps: dict[str, str]) -> dict:
    """A labelled row as a dataset case. The file's own `known_gap` is kept:
    the console does not know it, and a gap is a decision, not a label."""
    case: dict = {"id": row["id"], "source": row["source"]}
    if row["id"] in known_gaps:
        case["known_gap"] = known_gaps[row["id"]]
    case["language"] = row["language"]
    case["today"] = row["today"]
    if row["kind"] != "text":
        case["kind"] = row["kind"]
        case["media"] = Path(row["media_path"]).name
        case["media_path"] = row["media_path"]
        case["media_type"] = row["media_type"]
    case["text"] = row["text"]
    if row.get("note"):
        case["note"] = row["note"]
    case["expect"] = row["expect"]
    return case


# ── Supabase, plain PostgREST and Storage over httpx (as push_records does) ──


def _headers() -> dict[str, str]:
    key = settings.supabase_service_role_key
    if not settings.supabase_url or not key:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are needed (the root .env)"
        )
    return {"apikey": key, "Authorization": f"Bearer {key}"}


def _rest(path: str) -> str:
    return f"{settings.supabase_url.rstrip('/')}/rest/v1/{path}"


def _storage(path: str) -> str:
    return f"{settings.supabase_url.rstrip('/')}/storage/v1/object/{path}"


def upsert(client: httpx.Client, row: dict) -> None:
    response = client.post(
        _rest(TABLE),
        headers={
            **_headers(),
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates,return=minimal",
        },
        json=row,
    )
    response.raise_for_status()


def upload(client: httpx.Client, data: bytes, filename: str, object_path: str) -> str:
    media_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    response = client.post(
        _storage(f"{BUCKET}/{object_path}"),
        headers={**_headers(), "Content-Type": media_type, "x-upsert": "true"},
        content=data,
    )
    response.raise_for_status()
    return media_type


def labelled_rows(client: httpx.Client) -> list[dict]:
    response = client.get(
        _rest(f"{TABLE}?select=*&expect=not.is.null&order=id.asc"), headers=_headers()
    )
    response.raise_for_status()
    return response.json()


def download(client: httpx.Client, object_path: str, to: Path) -> None:
    response = client.get(_storage(f"public/{BUCKET}/{object_path}"))
    response.raise_for_status()
    to.parent.mkdir(parents=True, exist_ok=True)
    to.write_bytes(response.content)


# ── the three commands ───────────────────────────────────────────────────────


def seed(client: httpx.Client) -> None:
    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))["test_cases"]
    for case in cases:
        today = date.fromisoformat(case["today"])
        text = case["text"]
        drafts = extract_drafts_from_text(text, today=today)
        upsert(client, row_of(case, drafts))
        print(f"{case['id']}: {len(drafts)} draft(s)")
    print(f"{len(cases)} cases in the console")


def add_case(
    client: httpx.Client,
    data: bytes,
    filename: str,
    language: str,
    source: str,
    today: date,
    case_id: str | None = None,
) -> dict:
    """One flyer, voice note or document into the set, from the laptop (`add`)
    or the console's button (the pusher's POST /extraction-cases): the pusher's
    own reader, the file in the bucket, the drafts extracted, the row waiting
    for its label. Returns the row as written."""
    case_id = case_id or f"{language}-{slug(Path(filename).stem)}"
    text = read_bytes(data, filename)
    if not text.strip():
        raise ValueError(f"nothing readable in {filename}")
    object_path = f"{case_id}/{re.sub(r'[^A-Za-z0-9._-]+', '-', filename)}"
    media_type = upload(client, data, filename, object_path)
    drafts = extract_drafts_from_text(text, today=today)
    row = row_of(
        {
            "id": case_id,
            "kind": kind_of(filename),
            "language": language,
            "source": source,
            "today": today.isoformat(),
            "text": text,
            "media_path": object_path,
            "media_type": media_type,
        },
        drafts,
    )
    upsert(client, row)
    return row


def add(client: httpx.Client, args: argparse.Namespace) -> None:
    path = Path(args.file)
    today = date.fromisoformat(args.today) if args.today else date.today()
    row = add_case(
        client, path.read_bytes(), path.name, args.language, args.source, today, args.id
    )
    print(
        f"{row['id']}: {row['kind']}, {len(row['drafts'])} draft(s), "
        "waiting for its label"
    )
    print(row["text"][:400])


def export(client: httpx.Client) -> None:
    file = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    known_gaps = {
        c["id"]: c["known_gap"] for c in file["test_cases"] if "known_gap" in c
    }
    rows = labelled_rows(client)
    file["test_cases"] = [case_of(row, known_gaps) for row in rows]
    for row in rows:
        if row.get("media_path"):
            download(client, row["media_path"], MEDIA / Path(row["media_path"]).name)
    CASES_FILE.write_text(
        json.dumps(file, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    kinds: dict[str, int] = {}
    for row in rows:
        kinds[row["kind"]] = kinds.get(row["kind"], 0) + 1
    print(f"{len(rows)} labelled cases written to {CASES_FILE.name}: {kinds}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed")
    adder = sub.add_parser("add")
    adder.add_argument("file")
    adder.add_argument("--language", required=True, help="ISO 639-1 code of the input")
    adder.add_argument(
        "--source", required=True, help="where it came from, for the reader"
    )
    adder.add_argument("--today", help="the day the text is read on, YYYY-MM-DD")
    adder.add_argument(
        "--id", help="the case id; the language and the file name otherwise"
    )
    sub.add_parser("export")
    args = parser.parse_args(argv)
    try:
        with httpx.Client(timeout=120.0) as client:
            if args.command == "seed":
                seed(client)
            elif args.command == "add":
                add(client, args)
            else:
                export(client)
    except (RuntimeError, ValueError) as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main()
