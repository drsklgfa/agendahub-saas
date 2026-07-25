from tests.conftest import auth_headers, register_tenant


def test_register_login_refresh_rotation_and_logout(client):
    tokens = register_tenant(client)
    me = client.get("/api/auth/me", headers=auth_headers(tokens))
    assert me.status_code == 200
    assert me.json()["user"]["role"] == "owner"
    assert me.json()["tenant"]["slug"] == "empresa-teste"

    bad_login = client.post(
        "/api/auth/login",
        json={"tenant_slug": "empresa-teste", "email": "owner@example.com", "password": "wrong"},
    )
    assert bad_login.status_code == 401
    assert bad_login.json()["code"] == "unauthorized"

    login = client.post(
        "/api/auth/login",
        json={"tenant_slug": "empresa-teste", "email": "owner@example.com", "password": "Strong@123"},
    )
    assert login.status_code == 200

    old_refresh = login.json()["refresh_token"]
    rotated = client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
    assert rotated.status_code == 200
    assert rotated.json()["refresh_token"] != old_refresh

    reused = client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
    assert reused.status_code == 401

    logout = client.post("/api/auth/logout", json={"refresh_token": rotated.json()["refresh_token"]})
    assert logout.status_code == 204
    after_logout = client.post("/api/auth/refresh", json={"refresh_token": rotated.json()["refresh_token"]})
    assert after_logout.status_code == 401


def test_duplicate_slug_and_validation_problem_details(client):
    register_tenant(client)
    duplicate = client.post(
        "/api/auth/register-tenant",
        json={
            "company_name": "Outra",
            "slug": "empresa-teste",
            "timezone": "America/Sao_Paulo",
            "owner_name": "Outro Owner",
            "email": "other@example.com",
            "password": "Strong@123",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "tenant_slug_taken"
    assert duplicate.json()["traceId"]

    invalid = client.post(
        "/api/auth/register-tenant",
        json={"company_name": "X", "slug": "INVALID SLUG", "owner_name": "A", "email": "bad", "password": "123"},
    )
    assert invalid.status_code == 400
    assert invalid.json()["code"] == "validation_error"
    assert isinstance(invalid.json()["errors"], list)
