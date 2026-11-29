"""Every error is RFC 9457 problem+json, and requests carry an X-Request-ID."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from astra_api.core.errors import ConflictError, NotFoundError
from astra_api.main import create_app


@pytest.fixture
def client() -> TestClient:
    app: FastAPI = create_app()

    @app.get("/_test/missing")
    def missing() -> None:
        raise NotFoundError("thing 42 not found")

    @app.get("/_test/conflict")
    def conflict() -> None:
        raise ConflictError("already exists")

    @app.get("/_test/boom")
    def boom() -> None:
        raise RuntimeError("kaboom")

    @app.get("/_test/typed")
    def typed(n: int) -> int:
        return n

    return TestClient(app, raise_server_exceptions=False)


def _assert_problem(resp, status: int) -> dict:  # type: ignore[no-untyped-def]
    assert resp.status_code == status
    assert resp.headers["content-type"].startswith("application/problem+json")
    body = resp.json()
    assert body["status"] == status
    assert {"type", "title"} <= body.keys()
    return body


def test_unknown_route_is_problem_json(client: TestClient) -> None:
    body = _assert_problem(client.get("/api/v1/nope"), 404)
    assert body["type"] == "about:blank"


def test_domain_not_found(client: TestClient) -> None:
    body = _assert_problem(client.get("/_test/missing"), 404)
    assert body["type"] == "/problems/not-found"
    assert body["detail"] == "thing 42 not found"


def test_domain_conflict(client: TestClient) -> None:
    _assert_problem(client.get("/_test/conflict"), 409)


def test_validation_error_lists_errors(client: TestClient) -> None:
    body = _assert_problem(client.get("/_test/typed", params={"n": "x"}), 422)
    assert body["errors"][0]["loc"] == ["query", "n"]


def test_unhandled_error_hides_details(client: TestClient) -> None:
    body = _assert_problem(client.get("/_test/boom"), 500)
    assert "kaboom" not in body["detail"]


def test_request_id_generated_and_echoed(client: TestClient) -> None:
    generated = client.get("/api/v1/nope").headers["x-request-id"]
    assert len(generated) == 32
    echoed = client.get("/api/v1/nope", headers={"X-Request-ID": "abc-123"})
    assert echoed.headers["x-request-id"] == "abc-123"


def test_malformed_request_id_replaced(client: TestClient) -> None:
    resp = client.get("/api/v1/nope", headers={"X-Request-ID": "bad id with spaces"})
    assert resp.headers["x-request-id"] != "bad id with spaces"


def test_openapi_declares_problem_json() -> None:
    spec = create_app().openapi()  # the real app, without this file's test-only routes
    responses = spec["paths"]["/api/v1/locations"]["post"]["responses"]
    for code in ("404", "409", "422"):
        assert list(responses[code]["content"]) == ["application/problem+json"]
    assert "HTTPValidationError" not in spec["components"]["schemas"]
