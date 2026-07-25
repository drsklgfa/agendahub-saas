from tests.conftest import auth_headers, create_scheduling_fixture, register_tenant


def test_transactional_conflict_idempotency_availability_and_cancel(client):
    tokens = register_tenant(client)
    headers = auth_headers(tokens)
    data = create_scheduling_fixture(client, tokens)

    payload = {
        "professional_id": data["professional"]["id"],
        "service_id": data["service"]["id"],
        "customer_id": data["customer"]["id"],
        "start_at": data["start"].isoformat(),
        "notes": "Primeiro agendamento",
        "idempotency_key": "appointment-test-0001",
    }
    first = client.post("/api/appointments", headers=headers, json=payload)
    assert first.status_code == 201, first.text
    appointment_id = first.json()["id"]

    repeated = client.post("/api/appointments", headers=headers, json=payload)
    assert repeated.status_code == 201
    assert repeated.json()["id"] == appointment_id

    conflicting_payload = {**payload, "idempotency_key": "appointment-test-0002"}
    conflict = client.post("/api/appointments", headers=headers, json=conflicting_payload)
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "schedule_conflict"

    availability = client.get(
        "/api/appointments/availability",
        headers=headers,
        params={
            "professional_id": data["professional"]["id"],
            "service_id": data["service"]["id"],
            "date": data["start"].date().isoformat(),
        },
    )
    assert availability.status_code == 200
    available_starts = {slot["start_at"] for slot in availability.json()["slots"]}
    assert first.json()["start_at"] not in available_starts

    cancel = client.post(
        f"/api/appointments/{appointment_id}/cancel",
        headers=headers,
        json={"reason": "Teste de cancelamento"},
    )
    assert cancel.status_code == 200
    assert cancel.json()["status"] == "cancelled"

    after_cancel = client.post(
        "/api/appointments",
        headers=headers,
        json={**payload, "idempotency_key": "appointment-test-0003"},
    )
    assert after_cancel.status_code == 201, after_cancel.text
    assert after_cancel.json()["id"] != appointment_id


def test_status_transitions(client):
    tokens = register_tenant(client)
    headers = auth_headers(tokens)
    data = create_scheduling_fixture(client, tokens)
    response = client.post(
        "/api/appointments",
        headers=headers,
        json={
            "professional_id": data["professional"]["id"],
            "service_id": data["service"]["id"],
            "customer_id": data["customer"]["id"],
            "start_at": data["start"].isoformat(),
            "idempotency_key": "status-test-0001",
        },
    )
    appointment_id = response.json()["id"]

    confirm = client.patch(
        f"/api/appointments/{appointment_id}/status",
        headers=headers,
        json={"status": "confirmed"},
    )
    assert confirm.status_code == 200
    assert confirm.json()["status"] == "confirmed"

    complete = client.patch(
        f"/api/appointments/{appointment_id}/status",
        headers=headers,
        json={"status": "completed"},
    )
    assert complete.status_code == 200
    assert complete.json()["status"] == "completed"

    invalid = client.patch(
        f"/api/appointments/{appointment_id}/status",
        headers=headers,
        json={"status": "confirmed"},
    )
    assert invalid.status_code == 400
    assert invalid.json()["code"] == "invalid_status_transition"
