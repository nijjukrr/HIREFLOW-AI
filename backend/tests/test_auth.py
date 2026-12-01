def test_register_and_read_profile(client):
    registered = client.post(
        "/api/v1/auth/register",
        json={
            "email": "recruiter@example.com",
            "password": "correct-horse-battery-staple",
            "full_name": "Reese Morgan",
            "organization_name": "Northstar Labs",
        },
    )
    assert registered.status_code == 201
    token = registered.json()["access_token"]
    profile = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert profile.status_code == 200
    assert profile.json()["organization_name"] == "Northstar Labs"
    assert profile.json()["role"] == "owner"


def test_duplicate_email_is_rejected(client):
    payload = {
        "email": "same@example.com",
        "password": "correct-horse-battery-staple",
        "full_name": "Jamie Lee",
        "organization_name": "One Org",
    }
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    payload["organization_name"] = "Another Org"
    assert client.post("/api/v1/auth/register", json=payload).status_code == 409


def test_invalid_password_is_rejected(client):
    response = client.post(
        "/api/v1/auth/login", json={"email": "nobody@example.com", "password": "wrong"}
    )
    assert response.status_code == 401

