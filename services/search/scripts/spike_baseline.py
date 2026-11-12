"""The baseline of the Phase 1 spike: three spike flyers through the pusher's
own image agent (agent.converters.image_to_text, then its text extraction).

Runs inside the pusher's venv, because that is where the agent lives:

  $env:PYTHONPATH='.'; uv run --no-sync --directory services/pusher python ../search/scripts/spike_baseline.py

Reads services/search/data/flyers/manifest.jsonl, writes
services/search/tests/fixtures/spike/flyers_baseline.json. The pusher's calls
return no usage, so their cost is not measured here.
"""

import json
import sys
from pathlib import Path

from agent.converters import extract_drafts_from_text, image_to_text

SEARCH = Path(__file__).resolve().parents[1]
MANIFEST = SEARCH / "data" / "flyers" / "manifest.jsonl"
OUT = SEARCH / "tests" / "fixtures" / "spike" / "flyers_baseline.json"

N = int(sys.argv[1]) if len(sys.argv) > 1 else 3

rows = []
for line in MANIFEST.read_text(encoding="utf-8").splitlines()[:N]:
    entry = json.loads(line)
    image = (SEARCH / entry["file"]).read_bytes()
    prose = image_to_text(image, entry["media_type"])
    drafts = extract_drafts_from_text(prose)
    rows.append(
        {
            "shortcode": entry["shortcode"],
            "owner": entry["owner"],
            "prose": prose,
            "drafts": [d.model_dump(exclude_none=True) for d in drafts],
        }
    )
    print(f"{entry['owner']}/{entry['shortcode']}: {len(drafts)} draft(s)")
    for d in drafts:
        print(
            f"  {d.name!r} artists={d.artists} venue={d.venue!r} city={d.city!r} start={d.start_at!r}"
        )

OUT.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"saved {OUT.relative_to(SEARCH)}")
