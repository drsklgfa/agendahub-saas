from __future__ import annotations

from collections.abc import Generator
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def client(tmp_path) -> Generator[TestClient]:
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        auto_create_db=True,
        seed_demo=False,
        jwt_secret="test-secret-" * 8,
        rate_limit_per_minute=10_000,
        auth_rate_limit_per_minute=10_000,
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


def register_tenant(
    client: TestClient,
    *,
    slug: str = "empresa-teste",
    email: str = "owner@example.com",
    password: str = "Strong@123",
    company_name: str = "Empresa Teste",
) -> dict:
    response = client.post(
        "/api/auth/register-tenant",
        json={
            "company_name": company_name,
            "slug": slug,
            "timezone": "America/Sao_Paulo",
            "owner_name": "Owner Teste",
            "email": email,
            "password": password,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def auth_headers(tokens: dict) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens['access_token']}"}


def next_business_start(hour: int = 10) -> datetime:
    zone = ZoneInfo("America/Sao_Paulo")
    target = datetime.now(zone) + timedelta(days=2)
    while target.weekday() >= 5:
        target += timedelta(days=1)
    return target.replace(hour=hour, minute=0, second=0, microsecond=0)


def create_scheduling_fixture(client: TestClient, tokens: dict) -> dict:
    headers = auth_headers(tokens)
    customer_response = client.post(
        "/api/users",
        headers=headers,
        json={
            "full_name": "Cliente Teste",
            "email": "customer@example.com",
            "password": "Customer@123",
            "phone": "11999999999",
            "role": "customer",
        },
    )
    assert customer_response.status_code == 201, customer_response.text
    customer = customer_response.json()

    service_response = client.post(
        "/api/services",
        headers=headers,
        json={
            "name": "Consulta",
            "description": "Consulta de teste",
            "duration_minutes": 60,
            "buffer_minutes": 15,
            "price_cents": 15000,
            "cancellation_window_hours": 24,
        },
    )
    assert service_response.status_code == 201, service_response.text
    service = service_response.json()

    start = next_business_start()
    professional_response = client.post(
        "/api/professionals",
        headers=headers,
        json={
            "full_name": "Profissional Teste",
            "email": "professional@example.com",
            "password": "Professional@123",
            "bio": "Teste",
            "service_ids": [service["id"]],
            "working_hours": [
                {
                    "day_of_week": start.weekday(),
                    "start_time": "08:00:00",
                    "end_time": "18:00:00",
                }
            ],
        },
    )
    assert professional_response.status_code == 201, professional_response.text
    professional = professional_response.json()

    return {
        "customer": customer,
        "service": service,
        "professional": professional,
        "start": start,
    }
