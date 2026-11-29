from typing import Any

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.models import Job
from backend.app.schemas.job import JobCreate
from backend.app.services.discovery.normalizer import (
    normalize_greenhouse_job,
    normalize_lever_job,
)


def save_discovered_job(
    db: Session,
    job_data: JobCreate,
) -> tuple[Job, bool]:
    """Save a discovered job or return the existing record."""

    job_fields = job_data.model_dump(mode="json")
    job_fields["source_url"] = str(job_data.source_url)

    if job_data.application_url:
        job_fields["application_url"] = str(job_data.application_url)

    existing_job = (
        db.query(Job)
        .filter(Job.source_url == job_fields["source_url"])
        .first()
    )

    if existing_job:
        return existing_job, False

    job = Job(**job_fields)

    try:
        db.add(job)
        db.commit()
        db.refresh(job)
        return job, True

    except IntegrityError:
        db.rollback()

        existing_job = (
            db.query(Job)
            .filter(Job.source_url == job_fields["source_url"])
            .first()
        )

        if existing_job:
            return existing_job, False

        raise

    except SQLAlchemyError:
        db.rollback()
        raise


def save_provider_job(
    db: Session,
    raw_job: dict[str, Any],
    provider: str,
    company_name: str,
) -> tuple[Job, bool]:
    """Normalize a provider job and save it to the database."""

    if not company_name or not company_name.strip():
        raise ValueError("A verified company name is required.")

    if provider == "greenhouse":
        normalized = normalize_greenhouse_job(raw_job)

    elif provider == "lever":
        normalized = normalize_lever_job(raw_job)

    else:
        raise ValueError(f"Unsupported job provider: {provider}")

    normalized["company"] = company_name.strip()

    # Map the normalizer's raw_data field to the schema's source_data field.
    normalized["source_data"] = normalized.pop("raw_data")

    job_data = JobCreate.model_validate(normalized)

    return save_discovered_job(db, job_data)