from tests.conftest import auth_headers, register_tenant


def test_tenant_data_isolation(client):
    tenant_a = register_tenant(client, slug="empresa-a", email="owner-a@example.com", company_name="Empresa A")
    tenant_b = register_tenant(client, slug="empresa-b", email="owner-b@example.com", company_name="Empresa B")

    created = client.post(
        "/api/services",
        headers=auth_headers(tenant_a),
        json={
            "name": "Serviço privado A",
            "duration_minutes": 45,
            "buffer_minutes": 5,
            "price_cents": 5000,
            "cancellation_window_hours": 24,
        },
    )
    assert created.status_code == 201
    service_id = created.json()["id"]

    list_b = client.get("/api/services", headers=auth_headers(tenant_b))
    assert list_b.status_code == 200
    assert list_b.json() == []

    get_b = client.get(f"/api/services/{service_id}", headers=auth_headers(tenant_b))
    assert get_b.status_code == 404

    get_a = client.get(f"/api/services/{service_id}", headers=auth_headers(tenant_a))
    assert get_a.status_code == 200
