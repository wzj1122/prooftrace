from fastapi.testclient import TestClient


def test_health(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_checks_database_and_storage(client: TestClient):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert set(response.json()["checks"]) == {"database", "storage"}


def test_request_id_and_standard_error_envelope(client: TestClient):
    response = client.get("/v1/projects")
    assert response.status_code == 401
    assert response.headers["x-request-id"]
    body = response.json()
    assert body["code"] == "UNAUTHORIZED"
    assert body["trace_id"] == response.headers["x-request-id"]


def test_ready_reports_unwritable_storage(client: TestClient, monkeypatch, tmp_path):
    from app.routers import health

    monkeypatch.setattr(health, "storage_ready", lambda: False)
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["checks"]["storage"] is False
