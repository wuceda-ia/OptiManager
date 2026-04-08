# -*- coding: utf-8 -*-
from __future__ import annotations

import pytest

pytest.importorskip("fastapi", reason="pip install -r requirements-api.txt")
pytest.importorskip("httpx", reason="pip install httpx (TestClient)")

from fastapi.testclient import TestClient

from mantenimiento_saas.api import main as api_main


@pytest.fixture
def client() -> TestClient:
    return TestClient(api_main.app)


@pytest.fixture
def client_auth() -> TestClient:
    api_main.app.dependency_overrides[api_main.get_current_user] = lambda: {
        "username": "test",
        "name": "Test",
        "role": "admin",
    }
    try:
        yield TestClient(api_main.app)
    finally:
        api_main.app.dependency_overrides.clear()


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_calibraciones_requires_auth(client: TestClient) -> None:
    r = client.get("/api/calibraciones?dias=30")
    assert r.status_code == 401


def test_calibraciones_shape(client_auth: TestClient) -> None:
    r = client_auth.get("/api/calibraciones?dias=30")
    assert r.status_code == 200
    body = r.json()
    assert "count" in body
    assert "dias" in body
    assert "rows" in body
    assert "aprobaciones" in body
    assert isinstance(body["aprobaciones"], dict)
    assert body["dias"] == 30
    assert isinstance(body["rows"], list)


def test_calibracion_formato_html_requires_auth(client: TestClient) -> None:
    r = client.get(
        "/api/calibraciones/formato.html",
        params={
            "dias": 30,
            "fundo": "X",
            "parcela": "Y",
            "fc_serie": "Z",
            "fecha": "2020-01-01",
        },
    )
    assert r.status_code == 401


def test_calibracion_formato_pdf_requires_auth(client: TestClient) -> None:
    r = client.get(
        "/api/calibraciones/formato.pdf",
        params={
            "dias": 30,
            "fundo": "X",
            "parcela": "Y",
            "fc_serie": "Z",
            "fecha": "2020-01-01",
        },
    )
    assert r.status_code == 401


def test_calibracion_formato_post_html_requires_auth(client: TestClient) -> None:
    r = client.post(
        "/api/calibraciones/formato.html",
        json={
            "dias": 30,
            "fundo": "X",
            "parcela": "",
            "fc_serie": "",
            "fecha": "2020-01-01",
        },
    )
    assert r.status_code == 401


def test_calibracion_formato_post_pdf_requires_auth(client: TestClient) -> None:
    r = client.post(
        "/api/calibraciones/formato.pdf",
        json={
            "dias": 30,
            "fundo": "X",
            "parcela": "",
            "fc_serie": "",
            "fecha": "2020-01-01",
        },
    )
    assert r.status_code == 401


def test_calibracion_aprobar_requires_auth(client: TestClient) -> None:
    r = client.post(
        "/api/calibraciones/aprobar",
        json={
            "fundo": "X",
            "parcela": "",
            "fc_serie": "",
            "fecha": "2020-01-01",
        },
    )
    assert r.status_code == 401


def test_me_unauthorized(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401


def test_login_invalid(client: TestClient) -> None:
    r = client.post("/api/auth/login", json={"username": "___nope___", "password": "bad"})
    assert r.status_code == 401
