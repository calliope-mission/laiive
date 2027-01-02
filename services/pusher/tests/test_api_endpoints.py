"""Pusher API endpoint tests — OpenAI, Neo4j, and Nominatim all mocked."""

import io
import json
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from openai import APITimeoutError

from agent import conversation, converters, graph
from agent.api import app
from tests.test_conversation import COMPLETE, set_extraction

# As the service builds them: the fixtures replace them in every test.
REAL_CLIENTS = {
    "chat": conversation._client,
    "reading": converters._client,
    "embeddings": graph._openai,
}
TOO_SLOW = APITimeoutError(httpx.Request("POST", "https://api.openai.com"))


@pytest.fixture
def client():
    return TestClient(app)


def _frames(body: str) -> list[tuple[str, str]]:
    """[(event name, raw data line)] from a v2 stream, in arrival order."""
    frames = []
    for block in body.split("\n\n"):
        lines = block.strip().split("\n")
        if len(lines) == 2 and lines[0].startswith("event: "):
            frames.append((lines[0][len("event: ") :], lines[1]))
    return frames


def _pdf(*pages: str) -> bytes:
    """A small PDF with one line of text on each page, written by hand: pypdf
    reads PDFs, it has no call that draws text."""
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica"
        b" /Encoding /WinAnsiEncoding >>",
    ]
    for i, line in enumerate(pages):
        stream = f"BT /F1 12 Tf 20 100 Td ({line}) Tj ET".encode("cp1252")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200]"
            f" /Resources << /Font << /F1 3 0 R >> >>"
            f" /Contents {5 + 2 * i} 0 R >>".encode()
        )
        objects.append(
            f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream"
        )
    out, offsets = b"%PDF-1.4\n", []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    size = len(objects) + 1
    table = "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    return (
        out
        + f"xref\n0 {size}\n0000000000 65535 f \n{table}".encode()
        + f"trailer\n<< /Size {size} /Root 1 0 R >>\n".encode()
        + f"startxref\n{len(out)}\n%%EOF\n".encode()
    )


class TestHealthEndpoints:
    def test_health(self, client, mock_neo4j):
        data = client.get("/health").json()
        assert data["status"] == "ok"
        assert data["checks"] == {"api": "ok", "neo4j": "ok"}
        # telemetry is reported beside the checks, never as one of them
        assert data["telemetry"]["push_records_writes_failed"] == 0

    def test_health_neo4j_down(self, client, mock_neo4j):
        mock_neo4j.verify_connectivity.side_effect = Exception("down")
        data = client.get("/health").json()
        assert data["status"] == "degraded"


class TestChatStreamRequests:
    def test_empty_messages_400(self, client):
        assert client.post("/chat/stream", json={"messages": []}).status_code == 400

    def test_invalid_role_422(self, client):
        response = client.post(
            "/chat/stream", json={"messages": [{"role": "bad", "content": "x"}]}
        )
        assert response.status_code == 422

    def test_what_one_request_may_hold(self, client, mock_openai):
        said = {"role": "user", "content": "x"}

        def status(messages, drafts=1):
            walk = {"drafts": [COMPLETE] * drafts, "cursor": 0}
            body = {"messages": messages, "walk": walk}
            return client.post("/chat/stream", json=body).status_code

        assert status([said] * 200, drafts=25) == 200
        assert status([said] * 201) == 422
        assert status([said], drafts=26) == 422
        assert status([{"role": "system", "content": "x"}, said]) == 422


class TestSlowOrEndlessAnswers:
    def test_each_client_has_its_time_limit(self):
        limits = {k: (c.timeout, c.max_retries) for k, c in REAL_CLIENTS.items()}
        assert limits == {"chat": (20, 1), "reading": (60, 1), "embeddings": (20, 1)}

    def _turn(self, client) -> list[tuple[str, str]]:
        response = client.post(
            "/chat/stream",
            json={
                "messages": [{"role": "user", "content": "at 22:00"}],
                "walk": {"drafts": [COMPLETE], "cursor": 0},
            },
        )
        return _frames(response.text)

    def test_a_slow_model_is_an_error_the_page_can_word(self, client, mock_openai):
        mock_openai.chat.completions.create.side_effect = TOO_SLOW
        frames = self._turn(client)
        # No form frame: the page keeps the one it has.
        assert [name for name, _ in frames] == ["status", "error", "done"]
        assert '"code":"timeout"' in frames[1][1].replace(" ", "")

    def test_a_reply_that_fails_does_not_lose_what_was_read(self, client, mock_openai):
        create = mock_openai.chat.completions.create

        def slow_reply(**kwargs):
            if kwargs["max_completion_tokens"] == 300:
                raise TOO_SLOW
            return create.return_value

        create.side_effect = slow_reply
        set_extraction(mock_openai, {"changes": {"price_min": 18}})
        frames = self._turn(client)
        # No message.delta: the page says a line of its own.
        assert [name for name, _ in frames] == ["status", "form.extracted", "done"]
        assert '"price_min":18' in frames[1][1].replace(" ", "")

        # A first message with a gap is answered by a question. Without one, the
        # form asks.
        set_extraction(mock_openai, {**COMPLETE, "price_min": None})
        said = {"messages": [{"role": "user", "content": "Jazz on Friday at 21:00"}]}
        frames = _frames(client.post("/chat/stream", json=said).text)
        assert [name for name, _ in frames] == ["status", "form.extracted", "done"]
        assert '"missing":["price_min"]' in frames[1][1].replace(" ", "")

    def test_an_unreadable_extraction_opens_no_blank_form(self, client, mock_openai):
        set_extraction(mock_openai, "not json")
        said = [
            {"role": "user", "content": "Ana Beck at the Apolo on Friday"},
            {"role": "assistant", "content": "At what time?"},
            {"role": "user", "content": "at 21:00"},
        ]
        frames = _frames(client.post("/chat/stream", json={"messages": said}).text)
        assert [name for name, _ in frames] == ["status", "error", "done"]

    def test_an_answer_cut_at_its_limit_changes_nothing(self, client, mock_openai):
        set_extraction(mock_openai, '{"changes": {"venue": "Hal')
        choice = mock_openai.chat.completions.create.return_value.choices[0]
        choice.finish_reason = "length"
        frames = self._turn(client)
        assert [name for name, _ in frames] == ["status", "error", "done"]
        assert '"code":"too_long"' in frames[1][1].replace(" ", "")

    def test_a_slow_photo_is_a_504(self, client, mock_openai):
        mock_openai.chat.completions.create.side_effect = TOO_SLOW
        files = {"file": ("flyer.png", io.BytesIO(b"x"), "image/png")}
        assert client.post("/ingest", files=files).status_code == 504

    def test_every_answer_has_a_longest_length(self, client, mock_openai):
        self._turn(client)
        files = {"file": ("flyer.png", io.BytesIO(b"x"), "image/png")}
        client.post("/ingest", files=files)
        client.post("/translate", json={"text": "hola", "to": "en"})
        calls = mock_openai.chat.completions.create.call_args_list
        lengths = [call.kwargs["max_completion_tokens"] for call in calls]
        # The reading, the language, the reply, the photo, the translation.
        assert lengths == [8000, 5, 300, 8000, 8000]


class TestRequestIdIsTheGateways:
    """The id this service reports must be the one the gateway logged under.

    It used to mint its own uuid4 per turn, so `conversation_logs` held the
    gateway's id while the pusher's stdout and its done frame held a different
    one, and no query could join them. Nothing failed when that was true, which
    is why it stayed true — hence these two.
    """

    def test_gateway_header_is_adopted(self, client, mock_openai):
        response = client.post(
            "/chat/stream",
            json={"messages": [{"role": "user", "content": "full event info"}]},
            headers={"x-request-id": "gateway-minted-id"},
        )
        assert response.headers["x-request-id"] == "gateway-minted-id"
        done = [
            line
            for line in response.text.splitlines()
            if line.startswith("data: ") and "gateway-minted-id" in line
        ]
        assert done, "the done frame must carry the gateway's id, not a local one"

    def test_direct_call_still_gets_an_id(self, client, mock_openai):
        """No gateway, no header — a curl at 8003 must not 500."""
        response = client.post(
            "/chat/stream",
            json={"messages": [{"role": "user", "content": "full event info"}]},
        )
        assert response.status_code == 200
        assert response.headers["x-request-id"]


class TestChatStreamV2:
    def test_form_extracted_frame(self, client, mock_openai):
        body = client.post(
            "/chat/stream",
            json={
                "messages": [{"role": "user", "content": "full event info"}],
            },
        ).text
        assert "event: form.extracted" in body
        assert "event: message.delta" in body
        assert "event: done" in body
        assert "__EVENT_EXTRACTED__" not in body

    def test_one_round_then_form_with_missing(self, client, mock_openai):
        set_extraction(mock_openai, {"artists": ["X"], "city": "Berlin"})
        first = client.post(
            "/chat/stream",
            json={
                "messages": [{"role": "user", "content": "gig by X"}],
            },
        ).text
        assert "event: form.extracted" not in first  # round 1: ask naturally

        second = client.post(
            "/chat/stream",
            json={
                "messages": [
                    {"role": "user", "content": "gig by X"},
                    {"role": "assistant", "content": "when and where?"},
                    {"role": "user", "content": "dunno"},
                ],
            },
        ).text
        assert "event: form.extracted" in second  # round 2: form, gaps marked
        frame_data = [line for line in second.splitlines() if line.startswith("data: ")]
        form_payload = json.loads(frame_data[1][len("data: ") :])
        assert "start_at" in form_payload["missing"]

    def test_many_events_start_a_walk(self, client, mock_openai):
        """A spreadsheet-shaped conversation: walk.state carries the set,
        the one form is event 1."""
        set_extraction(
            mock_openai,
            {
                "events": [
                    {**COMPLETE, "venue": "First Venue"},
                    {**COMPLETE, "venue": "Second Venue"},
                    {**COMPLETE, "venue": "Third Venue"},
                ]
            },
        )
        body = client.post(
            "/chat/stream",
            json={
                "messages": [{"role": "user", "content": "three gigs in a csv"}],
            },
        ).text

        frames = dict(_frames(body))
        walk = json.loads(frames["walk.state"][len("data: ") :])
        assert [d["venue"] for d in walk["drafts"]] == [
            "First Venue",
            "Second Venue",
            "Third Venue",
        ]
        assert (walk["cursor"], walk["total"]) == (0, 3)

        forms = [
            json.loads(payload[len("data: ") :])
            for name, payload in _frames(body)
            if name == "form.extracted"
        ]
        assert len(forms) == 1  # one event per turn — that is the walk
        assert forms[0]["draft"]["venue"] == "First Venue"
        assert (forms[0]["index"], forms[0]["total"]) == (0, 3)

    def test_walk_turn_refines_only_the_cursor(self, client, mock_openai):
        """Echoed walk state: no re-extraction, the cursor's draft refined."""
        set_extraction(mock_openai, {"changes": {"venue": "Second Venue"}})
        body = client.post(
            "/chat/stream",
            json={
                "messages": [
                    {"role": "user", "content": "three gigs in a csv"},
                    {"role": "assistant", "content": "event 1 of 3 …"},
                    {"role": "user", "content": 'Published "x" (event 1 of 3).'},
                ],
                "walk": {
                    "drafts": [
                        {**COMPLETE, "venue": "First Venue"},
                        {"artists": ["Y"]},
                        {**COMPLETE, "venue": "Third Venue"},
                    ],
                    "cursor": 1,
                },
            },
        ).text

        frames = dict(_frames(body))
        walk = json.loads(frames["walk.state"][len("data: ") :])
        assert (walk["cursor"], walk["total"]) == (1, 3)
        # untouched neighbours survive verbatim
        assert walk["drafts"][0]["venue"] == "First Venue"
        assert walk["drafts"][2]["venue"] == "Third Venue"

        form = json.loads(frames["form.extracted"][len("data: ") :])
        assert (form["index"], form["total"]) == (1, 3)
        assert form["draft"]["venue"] == "Second Venue"  # the refined cursor

    def test_one_open_form_comes_back_as_the_page_sent_it(self, client, mock_openai):
        """A single event the promoter edited: no walk.state, and only the field
        the message speaks of moves."""
        set_extraction(mock_openai, {"changes": {"price_min": 12}})
        edited = {**COMPLETE, "venue": "la casa di alex", "price_min": None}
        body = client.post(
            "/chat/stream",
            json={
                "messages": [
                    {"role": "user", "content": "a gig"},
                    {"role": "assistant", "content": "how much is it?"},
                    {"role": "user", "content": "12"},
                ],
                "walk": {"drafts": [edited], "cursor": 0},
            },
        ).text

        frames = dict(_frames(body))
        assert "walk.state" not in frames
        form = json.loads(frames["form.extracted"][len("data: ") :])
        assert (form["index"], form["total"]) == (0, 1)
        assert form["draft"]["venue"] == "la casa di alex"
        assert form["draft"]["price_min"] == 12.0


class TestSupersededEndpointsAreGone:
    """`/ingest` + `/chat/stream` replaced all of these: every modality becomes
    text, and extraction happens once over the whole conversation."""

    @pytest.mark.parametrize(
        "path",
        [
            "/transcribe-audio",
            "/extract-event-from-text",
            "/extract-event-from-url",
            "/extract-event-details",
        ],
    )
    def test_gone(self, client, path):
        assert client.post(path, json={}).status_code == 404


class TestTranslate:
    """The admin console's review boxes: the owner's own language in, the set's
    language out (docs/plans/admin-reviews.md, part 2)."""

    def test_answers_the_text_in_the_asked_language(self, client, mock_openai):
        set_extraction(mock_openai, "It should say it has no events for this artist.")
        response = client.post(
            "/translate",
            json={
                "text": "Debería decir que no tiene eventos de este artista.",
                "to": "en",
            },
        )
        assert response.status_code == 200
        assert response.json() == {
            "text": "It should say it has no events for this artist."
        }
        prompt = mock_openai.chat.completions.create.call_args.kwargs["messages"][0][
            "content"
        ]
        assert "English (en)" in prompt
        assert "Debería decir" in prompt

    def test_an_empty_text_is_refused(self, client):
        response = client.post("/translate", json={"text": "", "to": "en"})
        assert response.status_code == 422

    def test_a_failed_model_call_is_a_502(self, client, mock_openai):
        mock_openai.chat.completions.create.side_effect = RuntimeError("down")
        response = client.post("/translate", json={"text": "hola", "to": "en"})
        assert response.status_code == 502


class TestAddExtractionCase:
    """The console's Add button (docs/plans/admin-reviews.md, part 2, step 10):
    one file in, read by the pusher's own reader, kept in the bucket, its row
    waiting for a label. The two Supabase calls are patched and the row read."""

    TEXT = b"Saturday: Test Artist at Test Venue, Berlin."

    def _add(self, client, name="programme.txt", **fields):
        data = {"language": "en", "source": "a programme from the venue", **fields}
        return client.post(
            "/extraction-cases",
            files={"file": (name, io.BytesIO(self.TEXT), "text/plain")},
            data=data,
        )

    def test_a_document_becomes_a_waiting_case(self, client, mock_openai):
        set_extraction(mock_openai, COMPLETE)
        with (
            patch(
                "agent.scripts.extraction_cases.upload", return_value="text/plain"
            ) as upload,
            patch("agent.scripts.extraction_cases.upsert") as upsert,
        ):
            response = self._add(client, today="2026-11-18")
        assert response.status_code == 201, response.text
        assert response.json() == {
            "id": "en-programme",
            "kind": "document",
            "drafts": 1,
            "text": self.TEXT.decode(),
        }
        row = upsert.call_args.args[1]
        assert row["id"] == "en-programme"
        assert row["language"] == "en"
        assert row["source"] == "a programme from the venue"
        assert row["today"] == "2026-11-18"
        assert row["media_path"] == "en-programme/programme.txt"
        assert row["media_type"] == "text/plain"
        assert row["drafts"][0]["venue"] == "Test Venue"
        assert row["expect"] is None
        # The bytes went to the bucket as they came, under the case's folder.
        assert upload.call_args.args[1:] == (
            self.TEXT,
            "programme.txt",
            "en-programme/programme.txt",
        )

    def test_a_wrong_day_is_refused(self, client):
        response = self._add(client, today="yesterday")
        assert response.status_code == 422

    def test_without_a_supabase_key_it_says_so(self, client, mock_openai):
        # conftest blanks SUPABASE_URL: nothing can be written from here.
        set_extraction(mock_openai, COMPLETE)
        response = self._add(client)
        assert response.status_code == 503
        assert "SUPABASE_URL" in response.json()["detail"]


class TestIngest:
    """Every modality reduces to text here.

    /ingest deliberately does not extract fields: the client appends the text
    to the conversation and the normal turn extracts over the whole history, so
    a flyer that supplies the venue and a sentence that supplies the price
    merge into one draft with no client-side merge rules.
    """

    def _upload(self, client, name, content_type, body=b"data"):
        return client.post(
            "/ingest", files={"file": (name, io.BytesIO(body), content_type)}
        )

    @pytest.mark.parametrize(
        "name, kind",
        [("note.webm", "audio/webm"), ("note.mp3", "application/octet-stream")],
    )
    def test_a_recording_is_refused(self, client, mock_openai, name, kind):
        """`/api/transcribe` reads it, and pays for its first 90 seconds only."""
        response = self._upload(client, name, kind)
        assert response.status_code == 415
        mock_openai.audio.transcriptions.create.assert_not_called()

    def test_image_returns_vision_text(self, client, mock_openai):
        mock_openai.chat.completions.create.return_value.choices[
            0
        ].message.content = "Poster: Ana Beck at Quasimodo, Berlin"
        data = self._upload(client, "flyer.png", "image/png").json()
        assert data["kind"] == "image"
        assert "Quasimodo" in data["text"]

    def test_plain_text_document(self, client):
        data = self._upload(
            client, "event.txt", "text/plain", b"Ana Beck at Quasimodo"
        ).json()
        assert data["kind"] == "document"
        assert data["text"] == "Ana Beck at Quasimodo"

    def test_no_extraction_happens_here(self, client):
        """The response is text, not a draft — extraction belongs to the turn."""
        data = self._upload(client, "event.txt", "text/plain", b"Ana Beck").json()
        assert set(data) == {"kind", "source", "text"}

    def test_pdf_with_a_text_layer_is_read(self, client):
        from pypdf import PdfWriter

        buffer = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        writer.write(buffer)
        response = self._upload(
            client, "flyer.pdf", "application/pdf", buffer.getvalue()
        )
        # A blank page has no text layer — the scanned-flyer branch.
        assert response.status_code == 400
        assert "image" in response.json()["detail"].lower()

    def test_pdf_text_is_read_from_every_page(self, client):
        pdf = _pdf("Ana Beck Quartet, Café Central", "Friday 21:00, 15 EUR")
        response = self._upload(client, "flyer.pdf", "application/pdf", pdf)
        assert response.status_code == 200
        text = response.json()["text"]
        assert text.splitlines() == [
            "Ana Beck Quartet, Café Central",
            "Friday 21:00, 15 EUR",
        ]

    def test_corrupt_pdf_is_a_client_error_not_a_502(self, client):
        pdf = b"%PDF-1.4\nnot really a pdf"
        response = self._upload(client, "flyer.pdf", "application/pdf", pdf)
        assert response.status_code == 400

    def test_unsupported_type_is_400(self, client):
        response = self._upload(client, "song.xyz", "application/octet-stream")
        assert response.status_code == 400

    def test_empty_result_is_422(self, client):
        response = self._upload(client, "blank.txt", "text/plain", b"   ")
        assert response.status_code == 422

    def test_a_form_with_thousands_of_fields_is_refused(self, client):
        """Starlette before 1.3.1 read such a form with no limit, and it took
        the memory of the whole machine (GHSA-82w8-qh3p-5jfq)."""
        response = client.post(
            "/ingest",
            content=b"a&" * 5000,
            headers={"content-type": "application/x-www-form-urlencoded"},
        )
        assert response.status_code == 400
        assert "fields" in response.json()["detail"].lower()

    def test_requires_a_file_or_url(self, client):
        assert client.post("/ingest").status_code == 400


class TestValidateEventDraft:
    """The form sends the whole draft — genre, venue_type, address and price
    ranges included. The flat payload that dropped all of that is gone."""

    DRAFT = {
        "name": "Jazz Night",
        "artists": ["Ana Beck Quartet"],
        "start_at": "2026-09-01T20:00:00",
        "venue": "Quasimodo",
        "address": "Kantstrasse 12a",
        "city": "Berlin",
        "price_min": 22,
        "price_max": 28,
        "price_currency": "EUR",
        "genre": "jazz",
        "venue_type": "club",
    }

    def test_draft_payload_writes(self, client, mock_neo4j):
        response = client.post("/validate-event", json={"draft": self.DRAFT})
        assert response.status_code == 200
        assert response.json()["success"] is True

    def test_draft_keeps_the_fields_a_flat_form_would_drop(self, client, mock_neo4j):
        client.post("/validate-event", json={"draft": self.DRAFT})
        write_params = mock_neo4j.fake_session.queries[1][1]
        assert write_params["genre"] == "jazz"
        assert write_params["price_max"] == 28
        assert write_params["venue_type"] == "club"

    def test_no_draft_is_422(self, client):
        assert client.post("/validate-event", json={}).status_code == 422

    def test_edit_route_updates_and_returns_the_delta(self, client, mock_neo4j):
        mock_neo4j.fake_session.update_node = {
            "cur_name": "Jazz Night",
            "cur_start_at": "2026-09-01T20:00:00+02:00",
            "cur_timezone": "Europe/Berlin",
            "cur_price_min": 22.0,
            "cur_price_max": 28.0,
            "cur_price_currency": "EUR",
            "cur_description": "",
            "cur_ticket_url": "",
            "cur_status": "scheduled",
            "cur_venue_norm": "quasimodo",
            "cur_venue_lat": 52.52,
            "cur_venue_lng": 13.405,
            "cur_genres": [],
        }
        response = client.patch("/events/e-1", json={"fields": {"price_min": 10}})
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "updated"
        assert body["changed"] == {"price_min": {"old": 22.0, "new": 10.0}}

    def test_edit_route_404s_a_missing_node(self, client, mock_neo4j):
        response = client.patch("/venues/v-404", json={"fields": {"capacity": 100}})
        assert response.status_code == 404

    def test_edit_route_409s_a_night_that_already_exists(self, client, monkeypatch):
        from laiive_shared.neo4j_writer import UpdateResult

        from agent import graph

        monkeypatch.setattr(
            graph,
            "update_event",
            lambda *a, **k: UpdateResult(status="duplicate", message="Already there."),
        )
        response = client.patch("/events/e-1", json={"fields": {"name": "Jazz"}})
        assert response.status_code == 409
        assert response.json()["detail"] == "Already there."

    def test_edit_route_422s_an_uneditable_field(self, client, mock_neo4j):
        response = client.patch("/artists/a-1", json={"fields": {"name": "New Name"}})
        assert response.status_code == 422

    def test_edit_route_maps_transient_outage_to_503(self, client, monkeypatch):
        from laiive_shared.neo4j_writer import UpdateResult

        from agent import graph

        monkeypatch.setattr(
            graph,
            "update_event",
            lambda *a, **k: UpdateResult(
                status="error",
                message="Unable to retrieve routing information",
            ),
        )
        response = client.patch("/events/e-1", json={"fields": {"price_min": 5}})
        assert response.status_code == 503
        assert "try again" in response.json()["detail"]

    def test_a_transient_graph_outage_is_a_503_with_a_human_message(
        self, client, monkeypatch
    ):
        """A waking Aura must reach the promoter as "try again in a moment",
        not as a bare 500 — which is what 2026-09-12's flap produced."""
        from laiive_shared.neo4j_writer import WriteResult

        from agent import graph

        monkeypatch.setattr(
            graph,
            "write_event",
            lambda *a, **k: WriteResult(
                status="error",
                message="Unable to retrieve routing information",
            ),
        )
        response = client.post("/validate-event", json={"draft": self.DRAFT})
        assert response.status_code == 503
        assert "try again" in response.json()["detail"]

    def test_response_names_the_event(self, client, mock_neo4j):
        data = client.post("/validate-event", json={"draft": self.DRAFT}).json()
        assert data["event_name"] == "Jazz Night"
        assert data["artist"] == "Ana Beck Quartet"

    def test_write_carries_owner_and_provenance(self, client, mock_neo4j):
        client.post(
            "/validate-event",
            json={"draft": self.DRAFT},
            headers={"X-User-Id": "user-42"},
        )
        write_params = mock_neo4j.fake_session.queries[1][1]
        assert write_params["owner_id"] == "user-42"
        assert write_params["source"] == "pro_submission"
        assert write_params["country_code"] == "DE"  # geocoded
        assert write_params["venue_lat"] == 52.52

    def test_a_picked_venue_uid_reaches_the_writer(self, client, mock_neo4j):
        """venue_uid rides beside the draft, never on it: the write matches the
        node and the graph's own name wins over the typed spelling."""
        mock_neo4j.fake_session.venue_node = {
            "name": "Quasimodo",
            "name_norm": "quasimodo",
            "address": "Kantstr. 12a",
            "lat": 52.5058,
            "lng": 13.323,
            "city": "Berlin",
            "country_code": "DE",
        }
        draft = dict(self.DRAFT)
        draft.pop("address", None)
        response = client.post(
            "/validate-event", json={"draft": draft, "venue_uid": "v-77"}
        )
        assert response.status_code == 200
        write_query, write_params = mock_neo4j.fake_session.queries[2]
        assert "MATCH (v:Venue {uid: $picked_uid})" in write_query
        assert write_params["picked_uid"] == "v-77"
        assert write_params["venue"] == "Quasimodo"

    def test_somebody_elses_event_is_409(self, client, mock_neo4j):
        mock_neo4j.fake_session.dedup_hit = {
            "uid": "dup-1",
            "name": "Jazz Night",
            "owner_id": "someone-else",
        }
        response = client.post("/validate-event", json={"draft": self.DRAFT})
        assert response.status_code == 409
        assert response.json()["detail"] == (
            "That event is already published by its promoter."
        )

    def test_their_own_published_event_says_so(self, client, mock_neo4j):
        mock_neo4j.fake_session.dedup_hit = {
            "uid": "e-1",
            "name": "Jazz Night",
            "owner_id": "me",
        }
        response = client.post(
            "/validate-event", json={"draft": self.DRAFT}, headers={"X-User-Id": "me"}
        )
        assert response.status_code == 409
        assert response.json()["detail"]["code"] == "own_event"

    def test_a_date_without_an_hour_is_422(self, client, mock_neo4j):
        draft = {**self.DRAFT, "start_at": "2026-09-01"}
        response = client.post("/validate-event", json={"draft": draft})
        assert response.status_code == 422
        assert "start_at" in response.json()["detail"]

    def test_publishing_over_an_unowned_listing_adopts_it(self, client, mock_neo4j):
        # The sweep's guess had no promoter behind it. Refusing here left that
        # guess standing as the only version of a night its own promoter was
        # trying to correct, so the publish takes the node over instead.
        mock_neo4j.fake_session.dedup_hit = {
            "uid": "swept-1",
            "name": "Jazz Night",
            "owner_id": None,
        }
        response = client.post("/validate-event", json={"draft": self.DRAFT})
        assert response.status_code == 200
        # Same uid, so the gateway records ownership against the node people
        # have already saved.
        assert response.json()["event_id"] == "swept-1"

    def test_free_event_price_zero(self, client, mock_neo4j):
        draft = dict(self.DRAFT, price_min=0.0, price_max=None)
        assert client.post("/validate-event", json={"draft": draft}).json()["success"]

    def test_unknown_payload_shape_is_422(self, client):
        response = client.post("/validate-event", json={"event": {"name": "X"}})
        assert response.status_code == 422

    def test_embedding_backfill_is_scoped_to_this_write(self, client, mock_neo4j):
        """A submission must not pay for a full-graph scan of un-embedded nodes.

        Unscoped, the cost of publishing one event grew with the size of the
        graph and two writers duplicated each other's embedding spend. The
        nightly backfill flow is the only caller allowed to sweep everything.
        """
        client.post("/validate-event", json={"draft": self.DRAFT})
        backfill = [
            (q, p)
            for q, p in mock_neo4j.fake_session.queries
            if "embedding IS NULL" in q
        ]
        assert backfill, "the write should still embed what it created"
        for query, params in backfill:
            assert "uid IN $uids" in query
            assert params["uids"]

    def test_the_write_does_not_block_the_event_loop(self, mock_neo4j):
        """/validate-event is async but the write beneath it is not.

        Called directly it would stall every other request on this process for
        the duration of a dedup probe, two geocodes and a MERGE — on the one
        service that owns the write path. Needs a single shared event loop to
        observe, which TestClient does not give (it runs one loop per request).
        """
        import asyncio
        import threading
        import time

        import httpx

        from agent import api as pusher_api

        original = pusher_api._write_or_raise
        started = threading.Event()

        def slow_write(draft, owner_id, venue_uid=None, request_id=""):
            started.set()
            time.sleep(0.3)
            return original(draft, owner_id, venue_uid, request_id)

        async def exercise():
            # Watch how long the loop goes without getting a turn. A handler that
            # blocks shows up here as a gap the length of the whole write; timing
            # a probe *after* the write would measure nothing, because the probe
            # cannot even be issued while the loop is stuck.
            stop = asyncio.Event()
            gaps: list[float] = []

            async def monitor():
                last = time.monotonic()
                while not stop.is_set():
                    await asyncio.sleep(0.02)
                    now = time.monotonic()
                    gaps.append(now - last)
                    last = now

            transport = httpx.ASGITransport(app=pusher_api.app)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test"
            ) as ac:
                watcher = asyncio.create_task(monitor())
                write = asyncio.create_task(
                    ac.post("/validate-event", json={"draft": self.DRAFT})
                )
                assert await asyncio.to_thread(started.wait, 2)
                assert (await write).status_code == 200
                stop.set()
                await watcher

            assert max(gaps) < 0.15, (
                f"the event loop stalled for {max(gaps):.2f}s during the write"
            )

        pusher_api._write_or_raise = slow_write
        try:
            asyncio.run(exercise())
        finally:
            pusher_api._write_or_raise = original
