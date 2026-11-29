import pytest

from backend.app.schemas.job import JobCreate
from backend.app.services.job_discovery import (
    save_discovered_job,
    save_provider_job,
)


def test_save_discovered_job_creates_new_job(db_session):
    job_data = JobCreate(
        title="Machine Learning Engineer",
        company="Example Technologies",
        source_url="https://example.com/jobs/discovery-test",
    )

    job, created = save_discovered_job(db_session, job_data)

    assert created is True
    assert job.title == "Machine Learning Engineer"
    assert job.company == "Example Technologies"


def test_save_discovered_job_returns_existing_job(db_session):
    job_data = JobCreate(
        title="Machine Learning Engineer",
        company="Example Technologies",
        source_url="https://example.com/jobs/discovery-duplicate",
    )

    first_job, first_created = save_discovered_job(
        db_session,
        job_data,
    )

    second_job, second_created = save_discovered_job(
        db_session,
        job_data,
    )

    assert first_created is True
    assert second_created is False
    assert first_job.id == second_job.id


def test_save_provider_job_from_greenhouse(db_session):
    raw_job = {
        "id": 12345,
        "title": "ML Engineer",
        "location": {"name": "Berlin, Germany"},
        "departments": [{"name": "AI Research"}],
        "content": "<p>Build machine learning systems.</p>",
        "absolute_url": "https://example.com/jobs/greenhouse-12345",
        "updated_at": "2026-11-20T10:00:00Z",
    }

    job, created = save_provider_job(
        db_session,
        raw_job,
        "greenhouse",
        "Example Technologies",
    )

    assert created is True
    assert job.external_id == "12345"
    assert job.title == "ML Engineer"
    assert job.company == "Example Technologies"
    assert job.location == "Berlin, Germany"
    assert job.department == "AI Research"
    assert job.description == "Build machine learning systems."
    assert job.source == "greenhouse"
    assert job.source_data["id"] == 12345


def test_save_provider_job_from_lever(db_session):
    raw_job = {
        "id": "lever-123",
        "text": "Data Scientist",
        "categories": {
            "location": "Amsterdam, Netherlands",
            "team": "Data",
            "commitment": "Full-time",
        },
        "descriptionPlain": "Analyse complex datasets.",
        "hostedUrl": "https://jobs.lever.co/example/lever-123",
        "applyUrl": "https://jobs.lever.co/example/lever-123/apply",
        "workplaceType": "hybrid",
        "createdAt": 1786469891368,
    }

    job, created = save_provider_job(
        db_session,
        raw_job,
        "lever",
        "Example Technologies",
    )

    assert created is True
    assert job.external_id == "lever-123"
    assert job.title == "Data Scientist"
    assert job.company == "Example Technologies"
    assert job.location == "Amsterdam, Netherlands"
    assert job.department == "Data"
    assert job.workplace_type == "hybrid"
    assert job.employment_type == "Full-time"
    assert job.application_url.endswith("/apply")
    assert job.source == "lever"


def test_save_provider_job_rejects_missing_company(db_session):
    with pytest.raises(ValueError, match="verified company name"):
        save_provider_job(
            db_session,
            {"id": "123"},
            "greenhouse",
            "",
        )


def test_save_provider_job_rejects_unsupported_provider(db_session):
    with pytest.raises(ValueError, match="Unsupported job provider"):
        save_provider_job(
            db_session,
            {"id": "123"},
            "unsupported",
            "Example Technologies",
        )