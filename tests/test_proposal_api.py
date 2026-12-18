
from uuid import uuid4


def register_and_login_analyst(client):

    username = f"proposal_analyst_{uuid4().hex[:8]}"
    password = "SecurePassword2026!"

    registration = client.post(
        "/auth/register",
        json={
            "username": username,
            "password": password,
            "full_name": "Proposal Analyst",
        },
    )

    assert registration.status_code == 201

    login = client.post(
        "/auth/login",
        json={
            "username": username,
            "password": password,
        },
    )

    assert login.status_code == 200

    return {
        "Authorization": f"Bearer {login.json()['access_token']}"
    }


def test_proposal_list_requires_authentication(client):

    response = client.get("/proposals")

    assert response.status_code == 401


def test_proposal_creation_requires_authentication(client):

    response = client.post(
        "/proposals",
        json={},
    )

    assert response.status_code == 401


def test_proposal_list_returns_empty_list(client):

    headers = register_and_login_analyst(client)

    response = client.get(
        "/proposals",
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json() == []


def test_proposal_list_rejects_invalid_status(client):

    headers = register_and_login_analyst(client)

    response = client.get(
        "/proposals?status=executed",
        headers=headers,
    )

    assert response.status_code == 422


def test_approve_endpoint_requires_authentication(client):

    response = client.post(
        f"/proposals/{uuid4()}/approve",
        json={},
    )

    assert response.status_code == 401


def test_reject_endpoint_requires_authentication(client):

    response = client.post(
        f"/proposals/{uuid4()}/reject",
        json={
            "decision_note": "Not required anymore."
        },
    )

    assert response.status_code == 401

def test_generate_proposal_requires_authentication(client):

    response = client.post(
        "/proposals/generate",
        json={
            "instruction": "Prepare a follow-up call.",
            "account_id": 1,
            "owner_id": 2,
        },
    )

    assert response.status_code == 401

def test_generate_proposal_rejects_extra_fields(client):

    headers = register_and_login_analyst(client)

    response = client.post(
        "/proposals/generate",
        headers=headers,
        json={
            "instruction": "Prepare a follow-up call.",
            "account_id": 1,
            "owner_id": 2,
            "status": "approved",
        },
    )

    assert response.status_code == 422