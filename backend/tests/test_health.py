def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"
    assert data["application"] == "CareerPilot AI"
    assert data["version"] == "0.1.0"


def test_jobs_endpoint_returns_empty_list(client):
    response = client.get("/jobs/")

    assert response.status_code == 200
    assert response.json() == []


def test_candidate_not_found(client):
    response = client.get("/candidates/")

    assert response.status_code == 404
    assert response.json()["detail"] == "Candidate profile not found."