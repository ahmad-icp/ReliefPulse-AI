from fastapi.testclient import TestClient

from app.core.database import get_session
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
    assert "/api/v1/cases/{case_id}/triage" in paths
    assert "/api/v1/cases/{case_id}/match" in paths
    assert "/api/v1/resources/availability" in paths
    assert "/api/v1/assignments" in paths
    assert "/api/v1/assignments/{assignment_id}/status" in paths


def test_coordinator_endpoint_rejects_public_access():
    response = TestClient(app).get("/api/v1/cases")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"


def test_readiness_reports_database_failure_without_internal_details():
    class UnavailableSession:
        async def execute(self, _statement):
            raise OSError("private database host details")

    async def unavailable_session():
        yield UnavailableSession()

    app.dependency_overrides[get_session] = unavailable_session
    try:
        response = TestClient(app).get("/api/v1/health/ready")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
    assert "private database" not in response.text
