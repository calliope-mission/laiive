"""Shared fixtures for search tests.

Module-level clients that must be patched here (any NEW module with its own
module-level client gets added to this list or tests hit the real API):
  agent.tavily._http       — Tavily search
  agent.page_reader._client — OpenAI extraction
  agent.address_lookup._client — OpenAI venue-address lookup
  agent.reports._http      — Supabase PostgREST
  agent.stats._prefect     — Prefect Cloud (scheduler panel)
  agent.learning._http     — Supabase PostgREST (source + query ranking)
  agent.pipeline.store._http — Supabase PostgREST + Storage (the pipeline's tables)
  agent.pipeline.providers._http — SerpApi, Apify and the image CDN
  agent.pipeline.extract._anthropic — Claude, the shared flyer agent's client
  agent.browser.render     — headless Chromium (never launched in tests)

The Tavily fake dispatches on the endpoint: /search and /extract have different
response shapes and different billing, so a test that conflates them measures
nothing.
  agent.graph._openai      — embeddings
  agent.graph._driver      — Neo4j driver
  agent.graph._geocoder    — Nominatim
"""

import json
import os
from unittest.mock import MagicMock, patch

import httpx
import pytest
from laiive_shared.testing import FakeSession

# The root .env carries a real INTERNAL_API_KEY and the middleware installs at
# import time of agent.api — blank it before any test module imports the app.
# Enforcement itself is covered in shared's test_internal_auth.py.
os.environ["INTERNAL_API_KEY"] = ""
# The real Tavily key rides in the Authorization header of every (mocked) call,
# and pytest prints a failing assertion's call arguments — so a red test on a
# dev box put part of a live key into the terminal and into whatever read it.
# Same dummy CI uses. An environment variable outranks the .env file.
os.environ["TAVILY_API_KEY"] = "tvly-ci-dummy"  # pragma: allowlist secret

EXTRACTION_JSON = json.dumps(
    {
        "events": [
            {
                "name": "Test Night",
                "artists": ["Test Artist"],
                "start_at": "2027-04-01T21:00:00",
                "venue": "Test Venue",
                "city": "Berlin",
                "price_min": 15,
            }
        ]
    }
)

TAVILY_PAYLOAD = {
    "results": [
        {
            "url": "https://example.com/agenda",
            "title": "Agenda",
            "content": "snippet",
            "raw_content": "Test Artist plays Test Venue on 2027-04-01, 15 EUR",
            "score": 0.9,
        }
    ]
}


def http_response(status_code=200, payload=None, text=""):
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = payload
    response.text = text or json.dumps(payload or {})
    return response


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    """What a run keeps on disk (flyers, page texts) goes to a throwaway folder."""
    from config import settings

    monkeypatch.setattr(settings, "data_dir", str(tmp_path))
    return tmp_path


@pytest.fixture(autouse=True)
def mock_address_lookup():
    """No OpenAI call from the venue-address fallback.

    Returns no address by default, so the geocode path under test is the
    ordinary one; a test that wants the fallback sets the reply itself.
    """
    client = MagicMock()
    reply = MagicMock()
    reply.choices = [MagicMock()]
    reply.choices[0].message.content = '{"address": null}'
    client.chat.completions.create.return_value = reply
    with patch("agent.address_lookup._client", client):
        yield client


# What /extract answers with. A distinct URL from TAVILY_PAYLOAD's, because the
# two endpoints reaching the same page would hide a dedup bug rather than
# exercise one.
TAVILY_EXTRACT_PAYLOAD = {
    "results": [
        {
            "url": "https://www.dastebergamo.com/eventi/",
            # Dated, as a listing is: a vouched page with no dates in its
            # text is not read at all (page_reader._dated).
            "raw_content": "DASTE eventi - Test Night at Test Venue, sab 19 set",
        }
    ],
    "failed_results": [],
}


@pytest.fixture(autouse=True)
def mock_tavily():
    """Dispatches on the endpoint: /search and /extract are different calls
    with different response shapes and different billing."""
    http = MagicMock()
    http.post.return_value = http_response(payload=TAVILY_PAYLOAD)

    def post(url, *args, **kwargs):
        if "extract" in url:
            # Only the pages that were asked for, as the real endpoint does. A
            # sweep makes one extract call per depth, and answering each of
            # them with the same page would have that page read twice.
            asked = kwargs.get("json", {}).get("urls", [])
            return http_response(
                payload={
                    **TAVILY_EXTRACT_PAYLOAD,
                    "results": [
                        result
                        for result in TAVILY_EXTRACT_PAYLOAD["results"]
                        if result["url"] in asked
                    ],
                }
            )
        # Deferred rather than captured, so the established idiom still works:
        # a test that sets post.return_value is changing the *search* answer,
        # and side_effect would otherwise silently outrank it.
        return http.post.return_value

    http.post.side_effect = post
    with patch("agent.tavily._http", http):
        yield http


@pytest.fixture(autouse=True)
def mock_browser():
    """No Chromium from tests: reads nothing unless a test says what it reads."""
    render = MagicMock(return_value=[])
    with patch("agent.browser.render", render):
        yield render


@pytest.fixture(autouse=True)
def mock_openai():
    mock_client = MagicMock()

    mock_response = MagicMock()
    mock_response.choices = [MagicMock()]
    mock_response.choices[0].message.content = EXTRACTION_JSON
    mock_client.chat.completions.create.return_value = mock_response

    mock_embed = MagicMock()
    mock_embed.data = [MagicMock()]
    mock_embed.data[0].embedding = [0.1] * 1536
    mock_client.embeddings.create.return_value = mock_embed

    with (
        patch("agent.page_reader._client", mock_client),
        patch("agent.graph._openai", mock_client),
    ):
        yield mock_client


@pytest.fixture(autouse=True)
def mock_reports_http():
    http = MagicMock()
    http.post.return_value = http_response(
        201, [{"id": "00000000-0000-0000-0000-000000000001"}]
    )
    http.get.return_value = http_response(200, [])
    # A non-empty representation = the claim won the race (see reports.claim_report).
    http.patch.return_value = http_response(
        200, [{"id": "00000000-0000-0000-0000-000000000001", "status": "approved"}]
    )
    with patch("agent.reports._http", http):
        yield http


@pytest.fixture(autouse=True)
def mock_prefect_http():
    """No Prefect Cloud from tests, whatever lands in the root .env."""
    http = MagicMock()
    http.post.return_value = http_response(200, [])
    with patch("agent.stats._prefect", http):
        yield http


@pytest.fixture(autouse=True)
def mock_learning_http():
    """An empty store: nothing learned yet, which is also the first-run state.

    GET returns [] so the sweep falls back to the file's templates and applies
    no domain filters; POST accepts the upsert. A test that wants a populated
    ranking sets http.get.return_value itself.
    """
    http = MagicMock()
    http.get.return_value = http_response(200, [])
    http.post.return_value = http_response(201, [])
    with patch("agent.learning._http", http):
        yield http


@pytest.fixture(autouse=True)
def mock_store_http():
    """The pipeline's tables, empty: GET answers [], writes are accepted.

    An insert answers one row with the id a test can predict; a patch answers
    the row it would have updated. A test that wants stored rows sets
    http.get.return_value (or side_effect by table) itself.
    """
    http = MagicMock()
    http.get.return_value = http_response(200, [])
    http.post.return_value = http_response(
        201, [{"id": "00000000-0000-0000-0000-00000000aaaa", "status": "running"}]
    )
    http.patch.return_value = http_response(
        200, [{"id": "00000000-0000-0000-0000-00000000aaaa"}]
    )
    with patch("agent.pipeline.store._http", http):
        yield http


NOT_A_POSTER = {
    "is_event_poster": False,
    "event_name": {"value": None, "confidence": 0},
    "artists": [],
    "venue": {"value": None, "confidence": 0},
    "address": {"value": None, "confidence": 0},
    "city": {"value": None, "confidence": 0},
    "dates": [],
    "times": [],
    "price": {
        "printed": None,
        "min": None,
        "max": None,
        "currency": None,
        "confidence": 0,
    },
    "ticket_url": {"value": None, "confidence": 0},
    "organizer": {"value": None, "confidence": 0},
    "lineup_by_day": [],
    "genre_words": [],
    "other_text": "",
}


def flyer_response(payload=None, *, stop_reason="end_turn", tokens=(4000, 400)):
    """What the Anthropic client answers: one text block of schema JSON."""
    block = MagicMock()
    block.type = "text"
    block.text = json.dumps(payload if payload is not None else NOT_A_POSTER)
    response = MagicMock()
    response.content = [block]
    response.stop_reason = stop_reason
    response.stop_details = ""
    response.usage.input_tokens, response.usage.output_tokens = tokens
    return response


@pytest.fixture(autouse=True)
def mock_anthropic():
    """No Claude from tests: every image reads as "not a poster" unless a test
    sets messages.create.return_value = flyer_response(payload)."""
    client = MagicMock()
    client.messages.create.return_value = flyer_response()
    with patch("agent.pipeline.extract._anthropic", client):
        yield client


def site_answer(body=b"", status_code=200, **headers):
    """A site's answer as it comes over the wire, not unpacked: for http.site."""
    names = {name.replace("_", "-"): value for name, value in headers.items()}
    return lambda request: httpx.Response(
        status_code, headers=names, stream=httpx.ByteStream(body)
    )


@pytest.fixture(autouse=True)
def mock_providers_http():
    """No SerpApi, Apify or CDN from tests. Answers nothing: a test that wants
    places or posts sets http.get / http.post itself. A page or an image is
    streamed through a real httpx client, and http.site answers its request."""
    http = MagicMock()
    http.site = MagicMock(side_effect=site_answer())
    http.stream.side_effect = httpx.Client(
        transport=httpx.MockTransport(http.site)
    ).stream
    http.get.return_value = http_response(200, {})
    http.post.return_value = http_response(201, {"data": {}})
    with patch("agent.pipeline.providers._http", http):
        yield http


@pytest.fixture(autouse=True)
def mock_geocoder():
    from laiive_shared.geocode import GeocodeResult

    geocoder = MagicMock()
    city = GeocodeResult(
        lat=52.52, lng=13.405, country_code="DE", display_name="Berlin"
    )
    # Both are stubbed: the write path and the backfill geocode the city with
    # geocode() and the venue with geocode_venue(). A MagicMock left to
    # autospec geocode_venue returns a mock whose .lat flows into the Cypher.
    # The venue answer is deliberately a different point from the city: when
    # the two coincide the backfill treats it as a centroid fallback, which is
    # its own case and has its own test.
    venue = GeocodeResult(
        lat=52.5111, lng=13.4433, country_code="DE", display_name="Berghain, Berlin"
    )
    geocoder.geocode.return_value = city
    geocoder.geocode_city.return_value = city
    geocoder.geocode_venue.return_value = venue
    with patch("agent.graph._geocoder", geocoder):
        yield geocoder


@pytest.fixture(autouse=True)
def mock_neo4j():
    driver = MagicMock()
    session = FakeSession()
    driver.session.return_value = session
    driver.fake_session = session
    with patch("agent.graph._driver", driver):
        yield driver
