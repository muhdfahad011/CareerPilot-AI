def test_create_job(client):
    payload = {
        "title": "Machine Learning Engineer",
        "company": "Example Technologies",
        "location": "Berlin",
        "country": "Germany",
        "description": "An example ML engineering role.",
        "source_url": "https://example.com/jobs/ml-engineer",
        "source": "Company Website",
        "employment_type": "Full-time",
        "experience_level": "Entry-level",
        "visa_sponsorship": "Unknown",
    }

    response = client.post("/jobs/", json=payload)

    assert response.status_code == 200

    data = response.json()

    assert data["title"] == payload["title"]
    assert data["company"] == payload["company"]
    assert data["country"] == payload["country"]
    assert data["source_url"] == payload["source_url"]


def test_duplicate_job_url_is_rejected(client):
    payload = {
        "title": "Machine Learning Engineer",
        "company": "Example Technologies",
        "source_url": "https://example.com/jobs/duplicate-test",
    }

    first_response = client.post("/jobs/", json=payload)
    second_response = client.post("/jobs/", json=payload)

    assert first_response.status_code == 200
    assert second_response.status_code == 409
    assert second_response.json()["detail"] == "This job URL already exists."



def test_create_job_rejects_missing_required_fields(client):
    payload = {
        "company": "Example Technologies",
        "source_url": "https://example.com/jobs/test",
    }

    response = client.post("/jobs/", json=payload)

    assert response.status_code == 422


def test_create_job_rejects_invalid_url(client):
    payload = {
        "title": "Machine Learning Engineer",
        "company": "Example Technologies",
        "source_url": "not-a-valid-url",
    }

    response = client.post("/jobs/", json=payload)

    assert response.status_code == 422