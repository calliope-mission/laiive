"""The text of every page a sweep read, kept beside its report.

One file per report, `<data_dir>/sweep_pages/<report id>.json`, on the laptop
like the flyer dataset (pipeline/dataset.py): git ignores the folder and the
container mounts it. A candidate's `source_url` finds its page in the file.

The judge between the sweep and the graph is measured on it
(docs/plans/sweep-judge.md, step 1b), and a page cannot be fetched again later
as it read that night. Not in Supabase: the text is large, only studies read
it, and a column would need a migration.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from agent.page_reader import EXTRACTION_PROMPT_VERSION
from config import settings


class SweptPage(BaseModel):
    url: str
    # As handed to the page reader, which may read less of it: the first
    # PAGE_MAX_CHARS, or AGENDA_MAX_CHUNKS chunks of a date-first listing.
    text: str


def folder() -> Path:
    return Path(settings.data_dir) / "sweep_pages"


def save(report_id: str, city: str, pages: list[SweptPage]) -> Path:
    """Write the report's pages, and say where."""
    path = folder() / f"{report_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "report_id": report_id,
                "city": city,
                "saved_at": datetime.now(UTC).isoformat(),
                "prompt_version": EXTRACTION_PROMPT_VERSION,
                "pages": [page.model_dump() for page in pages],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return path
