"""API endpoints: sweep persists a report, approve replays from it."""

import json
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from agent.api import app
from conftest import http_response

client = TestClient(app)

REPORT_ID = "00000000-0000-0000-0000-000000000001"


def stored_report(**overrides):
    report = {
        "id": REPORT_ID,
        "city": "Berlin",
        "status": "dry_run",
        "candidates": [
            {
                "draft": {
                    "name": "Test Night",
                    "artists": ["Test Artist"],
                    "start_at": "2027-04-01T21:00:00",
                    "venue": "Test Venue",
                    "city": "Berlin",
                    "price_min": 15,
                },
                "source_url": "https://example.com/agenda",
                "missing": [],
                "dedup_status": "new",
            },
            {
                "draft": {"name": "Dupe"},
                "source_url": "https://example.com/dupe",
                "missing": ["artists"],
                "dedup_status": "exists",
            },
        ],
        "stats": {},
    }
    report.update(overrides)
    return report


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["neo4j"] == "ok"


def test_sweep_202_then_results_land_on_the_report(
    mock_reports_http, mock_neo4j, monkeypatch
):
    """202 immediately; the background worker patches the report to dry_run.

    TestClient runs BackgroundTasks before returning, so the terminal patch
    is assertable in the same call. Auto-write off: the dry-run shape.
    """
    from config import settings

    monkeypatch.setattr(settings, "sweep_auto_write", False)
    response = client.post("/sweep", json={"city": "Berlin"})
    assert response.status_code == 202
    body = response.json()
    assert body["report_id"] == REPORT_ID
    assert body["status"] == "running"
    create_payload = mock_reports_http.post.call_args.kwargs["json"]
    assert create_payload["status"] == "running"
    terminal = mock_reports_http.patch.call_args.kwargs["json"]
    assert terminal["status"] == "dry_run"
    assert terminal["stats"]["candidates"] == 1
    assert len(terminal["candidates"]) == 1
    writes = [q for q, _ in mock_neo4j.fake_session.queries if "CREATE" in q]
    assert writes == []


def test_sweep_writes_its_new_candidates_by_default(
    mock_reports_http, mock_neo4j, monkeypatch
):
    """Auto-write on (the default): the report goes dry_run, is claimed with no
    approver, and its "new" candidate reaches the graph. Set here all the same:
    the settings read the root `.env`, which says false since 2026-12-24, and
    this test then failed on the owner's machine alone."""
    from config import settings

    monkeypatch.setattr(settings, "sweep_auto_write", True)
    assert client.post("/sweep", json={"city": "Berlin"}).status_code == 202
    patches = [c.kwargs["json"] for c in mock_reports_http.patch.call_args_list]
    assert patches[0]["status"] == "dry_run"
    assert patches[1]["status"] == "approved"
    assert patches[1]["approved_by"] is None
    assert patches[-1]["write_results"][0]["status"] == "created"
    writes = [q for q, _ in mock_neo4j.fake_session.queries if "CREATE (e:Event" in q]
    assert len(writes) == 1


def test_sweep_keeps_the_text_of_the_pages_it_read(mock_reports_http, data_dir):
    """The judge is measured on it (docs/plans/sweep-judge.md, step 1b): every
    candidate finds the text it was read off, and the report stays small."""
    assert client.post("/sweep", json={"city": "Berlin"}).status_code == 202
    report = mock_reports_http.patch.call_args_list[0].kwargs["json"]
    saved = json.loads((data_dir / "sweep_pages" / f"{REPORT_ID}.json").read_text())

    assert (saved["report_id"], saved["city"]) == (REPORT_ID, "Berlin")
    texts = {page["url"]: page["text"] for page in saved["pages"]}
    assert (
        texts[report["candidates"][0]["source_url"]]
        == "Test Artist plays Test Venue on 2027-04-01, 15 EUR"
    )
    assert report["stats"]["pages_saved"] == len(saved["pages"]) == 1
    assert "pages" not in report


def test_a_failed_page_save_never_costs_the_report(mock_reports_http, monkeypatch):
    from agent import pages

    def full_disk(*args):
        raise OSError("No space left on device")

    monkeypatch.setattr(pages, "save", full_disk)
    assert client.post("/sweep", json={"city": "Berlin"}).status_code == 202
    report = mock_reports_http.patch.call_args_list[0].kwargs["json"]
    assert report["status"] == "dry_run"
    assert len(report["candidates"]) == 1
    assert report["stats"]["pages_saved"] == 0


def test_sweep_worker_failure_marks_the_report_failed(mock_reports_http, monkeypatch):
    from agent import sweep

    def boom(city, max_pages):
        raise RuntimeError("tavily down")

    monkeypatch.setattr(sweep, "sweep_city", boom)
    response = client.post("/sweep", json={"city": "Berlin"})
    assert response.status_code == 202
    terminal = mock_reports_http.patch.call_args.kwargs["json"]
    assert terminal["status"] == "failed"
    assert "tavily down" in terminal["error"]


def test_sweep_validates_city():
    assert client.post("/sweep", json={"city": ""}).status_code == 422


def test_get_report_404(mock_reports_http):
    mock_reports_http.get.return_value = http_response(200, [])
    assert client.get(f"/reports/{REPORT_ID}").status_code == 404


def test_approve_writes_only_new_by_default(mock_reports_http, mock_neo4j):
    mock_reports_http.get.return_value = http_response(200, [stored_report()])
    response = client.post(f"/reports/{REPORT_ID}/approve", json={})
    assert response.status_code == 200
    body = response.json()
    assert body["created"] == 1
    assert [r["index"] for r in body["results"]] == [0]
    writes = [q for q, _ in mock_neo4j.fake_session.queries if "CREATE (e:Event" in q]
    assert len(writes) == 1
    assert mock_reports_http.patch.called


def test_approve_already_approved_409(mock_reports_http, mock_neo4j):
    """The claim is the gate: an empty representation means someone else won."""
    mock_reports_http.get.return_value = http_response(
        200, [stored_report(status="approved")]
    )
    mock_reports_http.patch.return_value = http_response(200, [])
    response = client.post(f"/reports/{REPORT_ID}/approve", json={})
    assert response.status_code == 409
    assert "approved" in response.json()["detail"]
    # and nothing was written
    assert [
        q for q, _ in mock_neo4j.fake_session.queries if "CREATE (e:Event" in q
    ] == []


def test_approve_of_running_report_409_with_reason(mock_reports_http, mock_neo4j):
    """A running (or failed) report loses the CAS — the 409 says why."""
    mock_reports_http.get.return_value = http_response(
        200, [stored_report(status="running", candidates=[])]
    )
    mock_reports_http.patch.return_value = http_response(200, [])
    response = client.post(f"/reports/{REPORT_ID}/approve", json={})
    assert response.status_code == 409
    assert "running" in response.json()["detail"]
    assert [
        q for q, _ in mock_neo4j.fake_session.queries if "CREATE (e:Event" in q
    ] == []


def test_approve_claims_before_writing(mock_reports_http, mock_neo4j):
    """The status filter must be part of the claiming UPDATE, not a prior read."""
    mock_reports_http.get.return_value = http_response(200, [stored_report()])
    assert client.post(f"/reports/{REPORT_ID}/approve", json={}).status_code == 200
    claim = mock_reports_http.patch.call_args_list[0]
    assert claim.kwargs["params"]["status"] == "eq.dry_run"
    assert claim.kwargs["json"]["status"] == "approved"
    assert claim.kwargs["headers"]["Prefer"] == "return=representation"


def test_approve_rejects_bad_indices(mock_reports_http):
    mock_reports_http.get.return_value = http_response(200, [stored_report()])
    response = client.post(f"/reports/{REPORT_ID}/approve", json={"indices": [7]})
    assert response.status_code == 422


def test_approve_source_is_admin_search(mock_reports_http, mock_neo4j):
    mock_reports_http.get.return_value = http_response(200, [stored_report()])
    client.post(f"/reports/{REPORT_ID}/approve", json={"indices": [0]})
    write_params = next(
        params
        for q, params in mock_neo4j.fake_session.queries
        if "CREATE (e:Event" in q
    )
    assert write_params["source"] == "admin_search"
    assert write_params["owner_id"] is None


def test_approve_carries_the_source_page_into_the_graph(mock_reports_http, mock_neo4j):
    """The candidate has carried source_url since the sweep, and approve used
    to read only its draft — so an approved event could not name the page it
    came from, while the card's own copy promised it could."""
    mock_reports_http.get.return_value = http_response(200, [stored_report()])
    client.post(f"/reports/{REPORT_ID}/approve", json={"indices": [0]})
    write_params = next(
        params
        for q, params in mock_neo4j.fake_session.queries
        if "CREATE (e:Event" in q
    )
    assert write_params["source_url"] == "https://example.com/agenda"
    # Stored beside the URL because it is what per-source questions group by.
    assert write_params["source_domain"] == "example.com"


def test_approve_without_a_source_url_still_writes(mock_reports_http, mock_neo4j):
    """A candidate from before source_url existed, or a hand-built report."""
    report = stored_report()
    del report["candidates"][0]["source_url"]
    mock_reports_http.get.return_value = http_response(200, [report])
    response = client.post(f"/reports/{REPORT_ID}/approve", json={"indices": [0]})
    assert response.status_code == 200
    write_params = next(
        params
        for q, params in mock_neo4j.fake_session.queries
        if "CREATE (e:Event" in q
    )
    assert write_params["source_url"] == ""
    assert write_params["source_domain"] == ""


def test_approve_non_uuid_user_id_does_not_break_the_update(mock_reports_http):
    """approved_by is a uuid column — a stray header value becomes null."""
    mock_reports_http.get.return_value = http_response(200, [stored_report()])
    response = client.post(
        f"/reports/{REPORT_ID}/approve",
        json={},
        headers={"X-User-Id": "not-a-uuid"},
    )
    assert response.status_code == 200
    claim_payload = mock_reports_http.patch.call_args_list[0].kwargs["json"]
    assert claim_payload["approved_by"] is None


def test_approve_update_failure_still_returns_write_results(mock_reports_http):
    """Graph writes are committed by then — surface them, never 502."""
    mock_reports_http.get.return_value = http_response(200, [stored_report()])
    # The claim succeeds; recording write_results afterwards is what fails.
    mock_reports_http.patch.side_effect = [
        http_response(200, [{"id": REPORT_ID, "status": "approved"}]),
        http_response(500, {}, text="boom"),
    ]
    response = client.post(f"/reports/{REPORT_ID}/approve", json={})
    assert response.status_code == 200
    body = response.json()
    assert body["created"] == 1
    assert body["warnings"]


def test_report_store_failure_is_502(mock_reports_http):
    mock_reports_http.post.return_value = http_response(500, {}, text="boom")
    response = client.post("/sweep", json={"city": "Berlin"})
    assert response.status_code == 502


def test_backfill_202_then_done_with_stats(mock_reports_http, mock_neo4j):
    response = client.post("/backfill", json={"max_venues": 5})
    assert response.status_code == 202
    assert response.json()["status"] == "running"
    create_payload = mock_reports_http.post.call_args.kwargs["json"]
    assert create_payload["kind"] == "backfill"
    assert create_payload["city"] is None
    terminal = mock_reports_http.patch.call_args.kwargs["json"]
    assert terminal["status"] == "done"
    assert terminal["stats"]["embedded"] == 0
    assert terminal["stats"]["venues_geocoded"] == 0


@pytest.fixture
def mock_neo4j_with_orphan_venue(mock_neo4j):
    session = mock_neo4j.fake_session
    original_run = session.run

    def run(query, **params):
        if "v.location IS NULL" in query:
            session.queries.append((query, params))
            result = MagicMock()
            result.__iter__ = lambda self: iter(
                [{"uid": "v1", "name": "Lost Venue", "address": None, "city": "Berlin"}]
            )
            return result
        return original_run(query, **params)

    session.run = run
    return mock_neo4j


def test_backfill_geocodes_venues(
    mock_neo4j_with_orphan_venue, mock_geocoder, mock_reports_http
):
    response = client.post("/backfill", json={"max_venues": 5})
    assert response.status_code == 202
    terminal = mock_reports_http.patch.call_args.kwargs["json"]
    assert terminal["stats"]["venues_geocoded"] == 1
    # The venue goes through geocode_venue (short form first, then the full
    # address), with the city as the plausibility reference.
    from agent import address_lookup

    mock_geocoder.geocode_venue.assert_called_once_with(
        "Lost Venue",
        None,
        "Berlin",
        near=mock_geocoder.geocode.return_value,
        address_resolver=address_lookup.resolve_address,
    )
    written = [
        params
        for query, params in mock_neo4j_with_orphan_venue.fake_session.queries
        if "SET v.location" in query
    ]
    assert written and written[0]["precision"] == "venue"


def test_backfill_marks_a_city_centroid_answer_as_one(
    mock_neo4j_with_orphan_venue, mock_geocoder, mock_reports_http
):
    """The provider answering with the city itself is not an address.

    Measured on the live graph: eight Barcelona venues share one pin, and that
    pin is exactly Nominatim's answer for "barcelona". Stamping those 'venue'
    would mark them verified and stop the repair sweep ever revisiting them.
    """
    mock_geocoder.geocode_venue.return_value = mock_geocoder.geocode.return_value

    assert client.post("/backfill", json={"max_venues": 5}).status_code == 202

    terminal = mock_reports_http.patch.call_args.kwargs["json"]
    assert terminal["stats"]["venues_geocoded"] == 0
    assert terminal["stats"]["venues_flagged"] == 1
    written = [
        params
        for query, params in mock_neo4j_with_orphan_venue.fake_session.queries
        if "SET v.location" in query
    ]
    assert written and written[0]["precision"] == "city_centroid"


def test_backfill_names_an_unresolvable_pin_on_the_centroid_for_what_it_is(
    mock_neo4j, mock_geocoder, mock_reports_http
):
    """A venue the geocoder cannot place keeps its pin, and the stamp has to say
    what that pin is worth: the retriever trusts a NULL stamp as a real door,
    so a cleared stamp on a centroid pin put five nights back in the middle
    of town (2026-10-15). The stamp query decides it on the graph's own
    distance, so the attempt is recorded and the pin is named in one write."""
    session = mock_neo4j.fake_session
    original_run = session.run

    def run(query, **params):
        if "v.location IS NULL" in query:
            session.queries.append((query, params))
            result = MagicMock()
            result.__iter__ = lambda self: iter(
                [
                    {
                        "uid": "v1",
                        "name": "Cinema Teatro Nuovo",
                        "address": "Via Antonio Locatelli 104",
                        "city": "Trescore Balneario",
                        "misplaced": False,
                        "outlier": False,
                    }
                ]
            )
            return result
        return original_run(query, **params)

    session.run = run
    mock_geocoder.geocode_venue.return_value = None

    assert client.post("/backfill", json={"max_venues": 5}).status_code == 202

    terminal = mock_reports_http.patch.call_args.kwargs["json"]
    assert terminal["stats"]["venues_geocoded"] == 0
    assert terminal["stats"]["warnings"] == [
        "Could not geocode venue 'Cinema Teatro Nuovo'"
    ]
    stamped = [
        (query, params)
        for query, params in session.queries
        if "SET v.geocode_checked_at" in query
    ]
    assert len(stamped) == 1 and "SET v.location" not in stamped[0][0]
    query, params = stamped[0]
    assert (
        "THEN 'city_centroid'" in query
        and "point.distance(v.location, c.location)" in query
    )
    assert params["misplaced"] is False and params["collapse_m"] == 100.0


def _rows(session, marker, rows):
    """Make the fake answer one of the backfill's selects with these rows."""
    original_run = session.run

    def run(query, **params):
        if marker in query:
            session.queries.append((query, params))
            result = MagicMock()
            result.__iter__ = lambda self: iter(rows)
            return result
        return original_run(query, **params)

    session.run = run


def test_backfill_embeds_a_large_backlog_a_batch_at_a_time(
    mock_neo4j, mock_reports_http
):
    # 14,572 nodes had no embedding after the API key died on 2026-12-24. One
    # embedding call takes 2,048 texts at most, so one call for all would fail.
    _rows(
        mock_neo4j.fake_session,
        "n.embedding IS NULL AND n.uid IS NOT NULL",
        [{"uid": f"u{i}"} for i in range(450)],
    )
    batches = []

    def embed(session, embed_texts, model, uids=None):
        batches.append(uids)
        return len(uids)

    with patch("agent.graph.backfill_embeddings", embed):
        assert client.post("/backfill", json={"max_venues": 5}).status_code == 202

    assert [len(b) for b in batches] == [200, 200, 50]
    assert batches[2][-1] == "u449"
    terminal = mock_reports_http.patch.call_args.kwargs["json"]
    assert terminal["stats"]["embedded"] == 450


def test_backfill_moves_a_city_off_its_province(
    mock_neo4j, mock_geocoder, mock_reports_http
):
    """The City of Bergamo sat on the province's point, a road above Nembro,
    ten kilometres from town; every venue distance is measured from the city,
    so the cities are put right first (owner, 2026-10-15)."""
    from laiive_shared.geocode import GeocodeResult

    session = mock_neo4j.fake_session
    _rows(
        session,
        "MATCH (c:City) WHERE c.name IS NOT NULL",
        [
            {
                "name": "Bergamo",
                "name_norm": "bergamo",
                "cc": "IT",
                "lat": 45.7566557,
                "lng": 9.7542192,
            }
        ],
    )
    mock_geocoder.geocode_city.return_value = GeocodeResult(
        lat=45.6944947, lng=9.6698727, country_code="IT", display_name="Bergamo"
    )
    assert client.post("/backfill", json={"max_venues": 5}).status_code == 202
    terminal = mock_reports_http.patch.call_args.kwargs["json"]
    assert terminal["stats"]["cities_repinned"] == 1
    moved = [p for q, p in session.queries if "SET c.location" in q]
    assert moved == [
        {"name_norm": "bergamo", "cc": "IT", "lat": 45.6944947, "lng": 9.6698727}
    ]


def test_backfill_leaves_a_city_that_is_already_right(
    mock_neo4j, mock_geocoder, mock_reports_http
):
    session = mock_neo4j.fake_session
    _rows(
        session,
        "MATCH (c:City) WHERE c.name IS NOT NULL",
        [
            {
                "name": "Berlin",
                "name_norm": "berlin",
                "cc": "DE",
                "lat": 52.5201,
                "lng": 13.4049,
            }
        ],
    )
    assert client.post("/backfill", json={"max_venues": 5}).status_code == 202
    assert not any("SET c.location" in q for q, _ in session.queries)


def test_backfill_marks_an_outlier_it_cannot_refind_as_suspect(
    mock_neo4j, mock_geocoder, mock_reports_http
):
    """A pin inside the guard but further out than any correct answer ever
    measured is re-asked under the town rule; when nothing in the town answers,
    the pin was a same-name street elsewhere and is not drawn again."""
    session = mock_neo4j.fake_session
    _rows(
        session,
        "v.location IS NULL",
        [
            {
                "uid": "v1",
                "name": "Dieci10 Bergamo",
                "address": "Via G. Quarenghi 42",
                "city": "Bergamo",
                "misplaced": False,
                "outlier": True,
            }
        ],
    )
    mock_geocoder.geocode_venue.return_value = None
    assert client.post("/backfill", json={"max_venues": 5}).status_code == 202
    terminal = mock_reports_http.patch.call_args.kwargs["json"]
    assert terminal["stats"]["venues_flagged"] == 1
    query, params = next(
        (q, p) for q, p in session.queries if "SET v.geocode_checked_at" in q
    )
    assert "WHEN $misplaced OR $outlier THEN 'suspect'" in query
    assert params["outlier"] is True
    select = next(q for q, _ in session.queries if "v.location IS NULL" in q)
    assert "$outlier_m" in select and "ORDER BY misplaced DESC, outlier DESC" in select


# ── The review queue ────────────────────────────────────────────────────────


def test_reports_can_be_narrowed_to_the_queue(mock_reports_http):
    """A queue asks for what is still waiting; without a filter the client has
    to pull every report ever run and sort it out itself."""
    mock_reports_http.get.return_value = http_response(200, [])
    client.get("/reports?status=dry_run&city=Bergamo")
    params = mock_reports_http.get.call_args.kwargs["params"]
    assert params["status"] == "eq.dry_run"
    assert params["city"] == "eq.Bergamo"


def test_a_status_set_is_passed_as_a_set(mock_reports_http):
    mock_reports_http.get.return_value = http_response(200, [])
    client.get("/reports?status=dry_run,failed")
    assert mock_reports_http.get.call_args.kwargs["params"]["status"] == (
        "in.(dry_run,failed)"
    )


def test_no_filter_still_lists_everything(mock_reports_http):
    mock_reports_http.get.return_value = http_response(200, [])
    client.get("/reports")
    params = mock_reports_http.get.call_args.kwargs["params"]
    assert "status" not in params and "city" not in params


def test_the_listing_never_carries_the_candidates(mock_reports_http):
    """Twenty reports would mean twenty candidate arrays; the detail read is
    where those come from."""
    mock_reports_http.get.return_value = http_response(200, [])
    client.get("/reports")
    assert (
        "candidates" not in mock_reports_http.get.call_args.kwargs["params"]["select"]
    )


def test_the_listing_selects_only_columns_that_predate_every_migration():
    """Naming a column PostgREST does not have yet 400s the whole listing. That
    made reading the queue depend on being able to dismiss from it, which is
    exactly backwards for a screen whose job is to unblock a backlog."""
    from agent import reports as reports_module
    import inspect

    source = inspect.getsource(reports_module.list_reports)
    for late_column in ("reviewed_at", "reviewed_by", "review_note"):
        assert late_column not in source


def test_a_report_can_be_dismissed_without_writing_anything(
    mock_reports_http, mock_neo4j
):
    mock_reports_http.get.return_value = http_response(200, [stored_report()])
    response = client.post(f"/reports/{REPORT_ID}/dismiss", json={"note": "all junk"})
    assert response.status_code == 200
    assert response.json()["status"] == "dismissed"
    # The whole point: nothing reached the graph.
    assert not any("CREATE (e:Event" in q for q, _ in mock_neo4j.fake_session.queries)


def test_dismissing_records_who_and_why(mock_reports_http):
    mock_reports_http.get.return_value = http_response(200, [stored_report()])
    client.post(
        f"/reports/{REPORT_ID}/dismiss",
        json={"note": "listings site, no real events"},
        headers={"X-User-Id": "11111111-1111-1111-1111-111111111111"},
    )
    patched = mock_reports_http.patch.call_args
    assert patched.kwargs["json"]["status"] == "dismissed"
    assert patched.kwargs["json"]["review_note"] == "listings site, no real events"
    # reviewed_*, not approved_* -- "who cleared this" is a different question
    # from "who wrote these events".
    assert patched.kwargs["json"]["reviewed_by"] == (
        "11111111-1111-1111-1111-111111111111"
    )
    assert "approved_by" not in patched.kwargs["json"]


def test_dismiss_races_approve_and_only_one_wins(mock_reports_http):
    """Same compare-and-set as approve, so the second verb loses."""
    mock_reports_http.get.return_value = http_response(200, [stored_report()])
    mock_reports_http.patch.return_value = http_response(200, [])  # lost the CAS
    response = client.post(f"/reports/{REPORT_ID}/dismiss", json={})
    assert response.status_code == 409
    assert "not dismissable" in response.json()["detail"]


def test_dismissing_a_missing_report_is_404(mock_reports_http):
    mock_reports_http.get.return_value = http_response(200, [])
    assert client.post(f"/reports/{REPORT_ID}/dismiss", json={}).status_code == 404


def test_approve_whose_writes_all_fail_goes_back_to_the_queue(
    mock_reports_http, mock_neo4j, monkeypatch
):
    """Aura refused every write once (no WRITE server, 2026-10-15). The claim
    had already marked the report approved, so nothing could approve it again."""
    from laiive_shared.neo4j_writer import WriteResult

    from agent import graph

    monkeypatch.setattr(
        graph,
        "write_event",
        lambda draft, source_url="": WriteResult(
            status="error", message="Failed to obtain connection towards 'WRITE' server"
        ),
    )
    mock_reports_http.get.return_value = http_response(200, [stored_report()])
    response = client.post(f"/reports/{REPORT_ID}/approve", json={})
    assert response.status_code == 200
    assert response.json()["created"] == 0
    assert response.json()["warnings"]
    patch = mock_reports_http.patch.call_args_list[-1].kwargs["json"]
    assert patch["status"] == "dry_run"
    assert patch["approved_at"] is None
    assert patch["write_results"][0]["status"] == "error"


def test_a_restart_fails_the_reports_left_running(mock_reports_http):
    """A sweep runs in this process, so after a restart nothing is running. A
    report left "running" (the container was rebuilt mid-sweep, 2026-10-15)
    could never be dismissed or approved."""
    mock_reports_http.patch.return_value = http_response(
        200, [{"id": REPORT_ID, "status": "failed"}]
    )
    with TestClient(app):
        pass
    call = mock_reports_http.patch.call_args
    assert call.kwargs["params"] == {"status": "eq.running"}
    assert call.kwargs["json"]["status"] == "failed"
    assert call.kwargs["json"]["error"]
