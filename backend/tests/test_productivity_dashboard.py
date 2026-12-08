import pytest

pytestmark = pytest.mark.integration


def test_dashboard_summary_groups_monthly_applications(client):
    session = client.get("/api/v1/session")
    assert session.status_code == 200
    headers = {"X-CSRF-Token": session.json()["csrf_token"]}

    created = client.post(
        "/api/v1/applications",
        json={
            "idempotency_key": "dashboard-monthly-entry",
            "role_title": "Sample analyst",
            "company": "Example employer",
        },
        headers=headers,
    )
    assert created.status_code == 201

    response = client.get("/api/v1/dashboard")
    assert response.status_code == 200
    summary = response.json()
    assert summary["saved_opportunities"] == 1
    assert sum(month["count"] for month in summary["monthly_opportunities"]) == 1
