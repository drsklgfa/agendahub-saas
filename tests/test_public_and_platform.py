from tests.conftest import auth_headers, create_scheduling_fixture, register_tenant


def test_platform_endpoints_and_frontend(client):
    assert client.get("/").status_code == 200
    assert "AgendaHub" in client.get("/").text
    public_page = client.get("/agendar/empresa-teste")
    assert public_page.status_code == 200
    assert 'id="public-booking-view"' in public_page.text
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/api/health/live").json() == {"status": "ok"}
    assert client.get("/api/health/ready").json() == {"status": "ready"}
    missing_api = client.get("/api/does-not-exist")
    assert missing_api.status_code == 404
    assert missing_api.json()["detail"] == "Endpoint not found"
    assert "agendahub_requests_total" in client.get("/metrics").text


def test_public_professional_response_hides_private_contact_data(client):
    tokens = register_tenant(client)
    data = create_scheduling_fixture(client, tokens)

    response = client.get("/api/public/empresa-teste")
    assert response.status_code == 200, response.text
    professional = next(item for item in response.json()["professionals"] if item["id"] == data["professional"]["id"])
    assert professional["full_name"] == "Profissional Teste"
    assert "email" not in professional
    assert "phone" not in professional
    assert "user_id" not in professional
    assert "tenant_id" not in professional


def test_professional_must_be_created_through_professional_endpoint(client):
    tokens = register_tenant(client)
    response = client.post(
        "/api/users",
        headers=auth_headers(tokens),
        json={
            "full_name": "Profissional Incorreto",
            "email": "wrong-professional@example.com",
            "password": "Strong@123",
            "role": "professional",
        },
    )
    assert response.status_code == 400
    assert response.json()["code"] == "use_professional_endpoint"


def test_schedule_block_requires_timezone(client):
    tokens = register_tenant(client)
    data = create_scheduling_fixture(client, tokens)
    response = client.post(
        f"/api/professionals/{data['professional']['id']}/blocks",
        headers=auth_headers(tokens),
        json={
            "start_at": "2030-01-10T10:00:00",
            "end_at": "2030-01-10T11:00:00",
            "reason": "Fuso ausente",
        },
    )
    assert response.status_code == 400
    assert response.json()["code"] == "validation_error"
