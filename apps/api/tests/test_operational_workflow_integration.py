import uuid

import httpx
import pytest

from app.main import app
from app.seed import seed


@pytest.mark.asyncio
async def test_database_backed_workflow_is_idempotent_private_and_transactional():
    await seed()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        login = await client.post(
            "/api/v1/auth/login",
            json={"email": "coordinator@reliefpulse.local", "password": "ReliefPulseDev!2026"},
        )
        assert login.status_code == 200
        authorization = {"Authorization": f"Bearer {login.json()['access_token']}"}
        report_key = str(uuid.uuid4())
        report_payload = {
            "head_name": "Integration Household",
            "household_size": 4,
            "vulnerable_count": 1,
            "district": "Sindh",
            "locality": "Integration Village",
            "summary": "Family needs clean water after flood damage",
            "source": "PUBLIC_WEB",
            "locale": "en",
            "contact": {
                "name": "Private Contact",
                "phone": "+923009990101",
                "preferred_language": "en",
            },
            "needs": [{"category": "Water", "description": "Clean water kits", "quantity": 2}],
        }
        first = await client.post(
            "/api/v1/reports", json=report_payload, headers={"Idempotency-Key": report_key}
        )
        repeated = await client.post(
            "/api/v1/reports", json=report_payload, headers={"Idempotency-Key": report_key}
        )
        assert first.status_code == 201
        assert repeated.json() == first.json()
        created = first.json()

        public = await client.get(f"/api/v1/reports/{created['tracking_code']}/status")
        assert public.status_code == 200
        assert "Private Contact" not in public.text
        assert "+923009990101" not in public.text

        detail = await client.get(f"/api/v1/cases/{created['case_id']}", headers=authorization)
        verify_key = str(uuid.uuid4())
        verified = await client.post(
            f"/api/v1/cases/{created['case_id']}/verify",
            headers={**authorization, "Idempotency-Key": verify_key},
            json={"version": detail.json()["version"], "reason": "Integration coordinator review"},
        )
        assert verified.status_code == 200
        assert verified.json()["status"] == "VERIFIED"

        matched = await client.post(
            f"/api/v1/cases/{created['case_id']}/match",
            headers={**authorization, "Idempotency-Key": str(uuid.uuid4())},
        )
        assert matched.status_code == 200
        assert matched.json()
        option = matched.json()[0]
        stock = await client.get("/api/v1/resources/availability", headers=authorization)
        versions = {
            item["inventory_item_id"]: item["version"]
            for item in stock.json()
            if item["center_id"] == option["center_id"]
        }
        refreshed = await client.get(f"/api/v1/cases/{created['case_id']}", headers=authorization)
        assigned = await client.post(
            "/api/v1/assignments",
            headers={**authorization, "Idempotency-Key": str(uuid.uuid4())},
            json={
                "case_id": created["case_id"],
                "center_id": option["center_id"],
                "team_id": option["team_id"],
                "case_version": refreshed.json()["version"],
                "inventory_versions": versions,
            },
        )
        assert assigned.status_code == 201
        assert assigned.json()["status"] == "ASSIGNED"

        assignment = assigned.json()
        for target in ("IN_PROGRESS", "DELIVERED", "CLOSED"):
            update = await client.post(
                f"/api/v1/assignments/{assignment['id']}/status",
                headers={**authorization, "Idempotency-Key": str(uuid.uuid4())},
                json={
                    "version": assignment["version"],
                    "status": target,
                    "reason": f"Integration transition to {target}",
                },
            )
            assert update.status_code == 200
            assignment = update.json()
        final_status = await client.get(f"/api/v1/reports/{created['tracking_code']}/status")
        assert final_status.json()["status"] == "CLOSED"
