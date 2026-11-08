"""The gateway's id is adopted; a direct call gets its own.

Two lines of behaviour, but they are the join key for every telemetry table, so
they get pinned in the shared package rather than in whichever service happened
to implement them — which is exactly how the pusher and the retriever came to
disagree about this in the first place.
"""

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from laiive_shared import request_id_from, session_id_from

app = FastAPI()


@app.get("/echo")
def echo(raw: Request):
    return {"request_id": request_id_from(raw), "session_id": session_id_from(raw)}


client = TestClient(app)


def test_the_gateways_header_wins():
    body = client.get("/echo", headers={"x-request-id": "from-the-gateway"}).json()
    assert body["request_id"] == "from-the-gateway"


def test_header_lookup_is_case_insensitive():
    """Starlette lowercases, but the contract is HTTP's, not Starlette's."""
    body = client.get("/echo", headers={"X-Request-ID": "shouty"}).json()
    assert body["request_id"] == "shouty"


def test_no_header_mints_one():
    first = client.get("/echo").json()["request_id"]
    second = client.get("/echo").json()["request_id"]
    assert first and second and first != second


def test_an_empty_header_is_not_adopted():
    """`or` rather than a presence check: an empty id joins nothing and would
    collide with every other empty one."""
    body = client.get("/echo", headers={"x-request-id": ""}).json()
    assert body["request_id"]


def test_the_gateways_session_id_is_adopted():
    session = "0b6f9a52-3c1e-4d7a-9b2f-5e8c1a4d7f30"
    assert (
        client.get("/echo", headers={"x-session-id": session}).json()["session_id"]
        == session
    )


def test_no_session_header_is_no_session():
    """Unlike the request id, nothing is minted: a direct call is no conversation."""
    first = client.get("/echo").json()["session_id"]
    second = client.get("/echo").json()["session_id"]
    assert first == second == ""
