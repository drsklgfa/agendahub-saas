from tests.conftest import auth_headers, register_tenant


def test_role_permissions_and_public_customer_registration(client):
    owner_tokens = register_tenant(client)
    owner_headers = auth_headers(owner_tokens)

    customer = client.post(
        "/api/public/empresa-teste/customers",
        json={
            "full_name": "Cliente Público",
            "email": "public@example.com",
            "password": "Public@123",
            "phone": "11999990000",
        },
    )
    assert customer.status_code == 201
    assert customer.json()["role"] == "customer"

    customer_login = client.post(
        "/api/auth/login",
        json={"tenant_slug": "empresa-teste", "email": "public@example.com", "password": "Public@123"},
    )
    assert customer_login.status_code == 200
    customer_headers = auth_headers(customer_login.json())

    forbidden = client.post(
        "/api/services",
        headers=customer_headers,
        json={
            "name": "Não permitido",
            "duration_minutes": 30,
            "buffer_minutes": 0,
            "price_cents": 1000,
            "cancellation_window_hours": 24,
        },
    )
    assert forbidden.status_code == 403
    assert forbidden.json()["code"] == "forbidden"

    allowed = client.post(
        "/api/services",
        headers=owner_headers,
        json={
            "name": "Permitido",
            "duration_minutes": 30,
            "buffer_minutes": 0,
            "price_cents": 1000,
            "cancellation_window_hours": 24,
        },
    )
    assert allowed.status_code == 201
