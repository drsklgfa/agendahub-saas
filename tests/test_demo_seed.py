from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_demo_seed_creates_portfolio_ready_dataset(tmp_path):
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'demo.db'}",
        auto_create_db=True,
        seed_demo=True,
        jwt_secret="seed-test-secret-" * 4,
        rate_limit_per_minute=10_000,
        auth_rate_limit_per_minute=10_000,
    )
    app = create_app(settings)

    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login",
            json={
                "tenant_slug": "clinica-demo",
                "email": "owner@demo.com",
                "password": "Demo@123",
            },
        )
        assert login.status_code == 200, login.text
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        summary = client.get("/api/dashboard/summary", headers=headers)
        assert summary.status_code == 200, summary.text
        assert summary.json()["total_services"] == 4
        assert summary.json()["total_professionals"] == 2
        assert summary.json()["total_customers"] == 5
        assert summary.json()["upcoming_appointments"] >= 7

        public_company = client.get("/api/public/clinica-demo")
        assert public_company.status_code == 200
        assert len(public_company.json()["services"]) == 4
        assert len(public_company.json()["professionals"]) == 2

        appointments = client.get("/api/appointments", headers=headers)
        assert appointments.status_code == 200
        assert appointments.json()["total"] == 10
