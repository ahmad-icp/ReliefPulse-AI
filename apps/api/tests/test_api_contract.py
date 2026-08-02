from fastapi.testclient import TestClient

from app.main import app


def test_liveness_and_request_id():
    response = TestClient(app).get("/api/v1/health/live", headers={"X-Request-ID": "test-request"})
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}
    assert response.headers["X-Request-ID"] == "test-request"


def test_openapi_contains_phase_one_routes():
    paths = TestClient(app).get("/openapi.json").json()["paths"]
    assert "/api/v1/reports" in paths
    assert "/api/v1/cases/{case_id}/verify" in paths
    assert "/api/v1/cases/{case_id}/duplicate-candidates" in paths
    assert "/api/v1/cases/{case_id}/duplicate-decision" in paths
