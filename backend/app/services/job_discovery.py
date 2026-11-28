from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.models import Job
from backend.app.schemas.job import JobCreate


def save_discovered_job(
    db: Session,
    job_data: JobCreate,
) -> tuple[Job, bool]:
    """
    Save a discovered job or return the existing record.

    Returns:
        (job, True) if a new job was created.
        (existing_job, False) if the URL already exists.
    """

    job_fields = job_data.model_dump(mode="json")
    job_fields["source_url"] = str(job_data.source_url)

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