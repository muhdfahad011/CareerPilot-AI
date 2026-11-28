from backend.app.schemas.job import JobCreate
from backend.app.services.job_discovery import save_discovered_job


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