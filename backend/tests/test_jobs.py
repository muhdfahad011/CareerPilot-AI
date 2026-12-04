import httpx
from sqlalchemy.exc import SQLAlchemyError


def test_create_job(client):
    payload = {
        "external_id": "gh-12345",
        "title": "Machine Learning Engineer",
        "company": "Example Technologies",
        "department": "AI Research",
        "location": "Berlin",
        "country": "Germany",
        "workplace_type": "Hybrid",
        "description": "An example ML engineering role.",
        "source_url": "https://example.com/jobs/ml-engineer",
        "application_url": "https://example.com/apply/ml-engineer",
        "source": "greenhouse",
        "employment_type": "Full-time",
        "experience_level": "Entry-level",
        "visa_sponsorship": "Unknown",
        "source_timestamp": "2026-11-20T10:00:00Z",
        "source_data": {
            "id": 12345,
            "title": "Machine Learning Engineer",
        },
    }

    response = client.post("/jobs/", json=payload)

    assert response.status_code == 200

    data = response.json()

    for field in payload:
        assert data[field] == payload[field]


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


def test_discover_greenhouse_jobs(client, monkeypatch):
    from backend.app.services.discovery.sources.greenhouse import (
        GreenhouseAdapter,
    )

    async def mock_fetch_jobs(self, board_identifier):
        assert board_identifier == "example"

        return [
            {
                "id": 12345,
                "title": "Machine Learning Engineer",
                "location": {"name": "Berlin, Germany"},
                "departments": [{"name": "AI Research"}],
                "content": "<p>Build machine learning systems.</p>",
                "absolute_url": "https://example.com/jobs/greenhouse-12345",
                "updated_at": "2026-11-20T10:00:00Z",
            }
        ]

    monkeypatch.setattr(
        GreenhouseAdapter,
        "fetch_jobs",
        mock_fetch_jobs,
    )

    response = client.post(
        "/jobs/discover",
        json={
            "provider": "greenhouse",
            "board_identifier": "example",
            "company_name": "Example Technologies",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["provider"] == "greenhouse"
    assert data["company_name"] == "Example Technologies"
    assert data["fetched_count"] == 1
    assert data["created_count"] == 1
    assert data["duplicate_count"] == 0
    assert len(data["jobs"]) == 1

    job = data["jobs"][0]

    assert job["title"] == "Machine Learning Engineer"
    assert job["company"] == "Example Technologies"
    assert job["location"] == "Berlin, Germany"
    assert job["source"] == "greenhouse"


def test_discover_greenhouse_skips_duplicate_jobs(client, monkeypatch):
    from backend.app.services.discovery.sources.greenhouse import (
        GreenhouseAdapter,
    )

    async def mock_fetch_jobs(self, board_identifier):
        return [
            {
                "id": 12345,
                "title": "Machine Learning Engineer",
                "location": {"name": "Berlin, Germany"},
                "departments": [{"name": "AI Research"}],
                "content": "<p>Build machine learning systems.</p>",
                "absolute_url": "https://example.com/jobs/greenhouse-duplicate",
                "updated_at": "2026-11-20T10:00:00Z",
            }
        ]

    monkeypatch.setattr(
        GreenhouseAdapter,
        "fetch_jobs",
        mock_fetch_jobs,
    )

    payload = {
        "provider": "greenhouse",
        "board_identifier": "example",
        "company_name": "Example Technologies",
    }

    first_response = client.post("/jobs/discover", json=payload)
    second_response = client.post("/jobs/discover", json=payload)

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    first_data = first_response.json()
    second_data = second_response.json()

    assert first_data["created_count"] == 1
    assert first_data["duplicate_count"] == 0
    assert second_data["created_count"] == 0
    assert second_data["duplicate_count"] == 1


def test_discover_jobs_handles_provider_connection_error(
    client,
    monkeypatch,
):
    from backend.app.services.discovery.sources.greenhouse import (
        GreenhouseAdapter,
    )

    async def mock_fetch_jobs(self, board_identifier):
        raise httpx.ConnectError("Provider unavailable")

    monkeypatch.setattr(
        GreenhouseAdapter,
        "fetch_jobs",
        mock_fetch_jobs,
    )

    response = client.post(
        "/jobs/discover",
        json={
            "provider": "greenhouse",
            "board_identifier": "example",
            "company_name": "Example Technologies",
        },
    )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "Could not retrieve jobs from the provider."
    )


def test_discover_lever_jobs(client, monkeypatch):
    from backend.app.services.discovery.sources.lever import (
        LeverAdapter,
    )

    async def mock_fetch_jobs(self, board_identifier):
        assert board_identifier == "example"

        return [
            {
                "id": "lever-123",
                "text": "Data Scientist",
                "categories": {
                    "location": "Amsterdam, Netherlands",
                    "team": "Data Science",
                    "commitment": "Full-time",
                },
                "descriptionPlain": "Analyse complex datasets.",
                "hostedUrl": "https://jobs.lever.co/example/lever-123",
                "applyUrl": "https://jobs.lever.co/example/lever-123/apply",
                "workplaceType": "hybrid",
                "createdAt": 1786469891368,
            }
        ]

    monkeypatch.setattr(
        LeverAdapter,
        "fetch_jobs",
        mock_fetch_jobs,
    )

    response = client.post(
        "/jobs/discover",
        json={
            "provider": "lever",
            "board_identifier": "example",
            "company_name": "Example Technologies",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["provider"] == "lever"
    assert data["company_name"] == "Example Technologies"
    assert data["fetched_count"] == 1
    assert data["created_count"] == 1
    assert data["duplicate_count"] == 0

    job = data["jobs"][0]

    assert job["external_id"] == "lever-123"
    assert job["title"] == "Data Scientist"
    assert job["company"] == "Example Technologies"
    assert job["location"] == "Amsterdam, Netherlands"
    assert job["department"] == "Data Science"
    assert job["workplace_type"] == "hybrid"
    assert job["employment_type"] == "Full-time"
    assert job["application_url"].endswith("/apply")
    assert job["source"] == "lever"


def test_discover_all_registered_jobs(client, monkeypatch):
    from backend.app.api import jobs as jobs_api

    async def mock_discover_all_jobs(db):
        return {
            "status": "success",
            "companies_checked": 2,
            "boards_checked": 3,
            "boards_succeeded": 3,
            "boards_failed": 0,
            "jobs_fetched": 25,
            "jobs_created": 18,
            "jobs_duplicated": 7,
            "jobs_failed": 0,
            "results": [
                {
                    "company_id": 1,
                    "company_name": "Example Technologies",
                    "board_id": 1,
                    "provider": "greenhouse",
                    "board_identifier": "example",
                    "status": "success",
                    "fetched_count": 15,
                    "created_count": 12,
                    "duplicate_count": 3,
                    "failed_count": 0,
                    "error": None,
                },
                {
                    "company_id": 2,
                    "company_name": "Another Technologies",
                    "board_id": 2,
                    "provider": "lever",
                    "board_identifier": "another",
                    "status": "success",
                    "fetched_count": 5,
                    "created_count": 4,
                    "duplicate_count": 1,
                    "failed_count": 0,
                    "error": None,
                },
                {
                    "company_id": 2,
                    "company_name": "Another Technologies",
                    "board_id": 3,
                    "provider": "greenhouse",
                    "board_identifier": "another-ai",
                    "status": "success",
                    "fetched_count": 5,
                    "created_count": 2,
                    "duplicate_count": 3,
                    "failed_count": 0,
                    "error": None,
                },
            ],
        }

    monkeypatch.setattr(
        jobs_api,
        "discover_all_jobs",
        mock_discover_all_jobs,
    )

    response = client.post("/jobs/discover-all")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "success"
    assert data["companies_checked"] == 2
    assert data["boards_checked"] == 3
    assert data["boards_succeeded"] == 3
    assert data["boards_failed"] == 0
    assert data["jobs_fetched"] == 25
    assert data["jobs_created"] == 18
    assert data["jobs_duplicated"] == 7
    assert data["jobs_failed"] == 0

    assert len(data["results"]) == 3
    assert data["results"][0]["company_name"] == "Example Technologies"
    assert data["results"][0]["provider"] == "greenhouse"


def test_discover_all_registered_jobs_handles_database_error(
    client,
    db_session,
    monkeypatch,
):
    from backend.app.api import jobs as jobs_api

    rollback_called = False
    original_rollback = db_session.rollback

    def track_rollback():
        nonlocal rollback_called
        rollback_called = True
        original_rollback()

    monkeypatch.setattr(
        db_session,
        "rollback",
        track_rollback,
    )

    async def mock_discover_all_jobs(db):
        raise SQLAlchemyError("Internal database details")

    monkeypatch.setattr(
        jobs_api,
        "discover_all_jobs",
        mock_discover_all_jobs,
    )

    response = client.post("/jobs/discover-all")

    assert response.status_code == 500
    assert response.json()["detail"] == (
        "Global job discovery encountered a database error."
    )
    assert rollback_called is True