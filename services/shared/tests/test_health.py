"""Liveness must never depend on anything."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from laiive_shared.health import register_health


def test_livez_answers_with_the_service_name():
    app = FastAPI()
    register_health(app, service="test")
    response = TestClient(app).get("/livez")
    assert response.status_code == 200
    assert response.json()["service"] == "test"
