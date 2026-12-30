from importlib.metadata import version

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from industrial_inspection.api import Settings, create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(Settings(environment="test")))


def test_health_contract(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "status": "ok",
        "version": version("industrial-inspection"),
        "environment": "test",
    }


def test_environment_is_read_at_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("INSPECTION_ENVIRONMENT", "production")
    app = create_app()
    monkeypatch.setenv("INSPECTION_ENVIRONMENT", "typo")
    assert TestClient(app).get("/api/v1/health").json()["environment"] == "production"
    with pytest.raises(ValidationError, match="environment"):
        create_app()


def test_unknown_route(client: TestClient) -> None:
    response = client.get("/api/v1/missing")
    assert response.status_code == 404
    assert response.json() == {"status": 404, "message": "Not Found"}


def test_method_error_preserves_allowed_methods(client: TestClient) -> None:
    response = client.post("/api/v1/health")
    assert response.status_code == 405
    assert "GET" in response.headers["allow"]
    assert response.json() == {"status": 405, "message": "Method Not Allowed"}
