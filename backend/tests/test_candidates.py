def test_create_candidate(client):
    payload = {
        "full_name": "Test Candidate",
        "email": "test@example.com",
        "current_location": "India",
        "skills": ["Python", "PyTorch"],
        "target_roles": ["Machine Learning Engineer"],
    }

    response = client.post("/candidates/", json=payload)

    assert response.status_code == 200

    data = response.json()

    assert data["full_name"] == payload["full_name"]
    assert data["email"] == payload["email"]
    assert data["skills"] == payload["skills"]


def test_get_candidate(client):
    payload = {
        "full_name": "Test Candidate",
        "email": "test@example.com",
    }

    client.post("/candidates/", json=payload)

    response = client.get("/candidates/")

    assert response.status_code == 200
    assert response.json()["full_name"] == "Test Candidate"


def test_duplicate_candidate_is_rejected(client):
    payload = {
        "full_name": "Test Candidate",
        "email": "test@example.com",
    }

    first_response = client.post("/candidates/", json=payload)
    second_response = client.post("/candidates/", json=payload)

    assert first_response.status_code == 200
    assert second_response.status_code == 409


def test_update_candidate(client):
    payload = {
        "full_name": "Test Candidate",
        "email": "test@example.com",
    }

    client.post("/candidates/", json=payload)

    response = client.put(
        "/candidates/",
        json={"current_location": "Berlin, Germany"},
    )

    assert response.status_code == 200
    assert response.json()["current_location"] == "Berlin, Germany"
    assert response.json()["full_name"] == "Test Candidate"


def test_create_candidate_rejects_missing_name(client):
    payload = {
        "email": "test@example.com",
    }

    response = client.post("/candidates/", json=payload)

    assert response.status_code == 422


def test_create_candidate_rejects_invalid_email(client):
    payload = {
        "full_name": "Test Candidate",
        "email": "not-an-email",
    }

    response = client.post("/candidates/", json=payload)

    assert response.status_code == 422

def test_update_candidate_rejects_null_name(client):
    payload = {
        "full_name": "Test Candidate",
        "email": "test@example.com",
    }

    client.post("/candidates/", json=payload)

    response = client.put(
        "/candidates/",
        json={"full_name": None},
    )

    assert response.status_code == 422

    profile_response = client.get("/candidates/")

    assert profile_response.status_code == 200
    assert profile_response.json()["full_name"] == "Test Candidate"