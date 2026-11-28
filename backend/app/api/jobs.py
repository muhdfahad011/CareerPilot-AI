from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models import Job
from backend.app.schemas.job import JobCreate
from backend.app.schemas.job_response import JobResponse

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.get("/", response_model=list[JobResponse])
def list_jobs(db: Session = Depends(get_db)):
    return db.query(Job).order_by(Job.discovered_at.desc()).all()


@router.post("/", response_model=JobResponse)
def create_job(job_data: JobCreate, db: Session = Depends(get_db)):
    job_fields = job_data.model_dump(mode="json")
    job_fields["source_url"] = str(job_data.source_url)

    existing_job = db.query(Job).filter(
        Job.source_url == job_fields["source_url"]
    ).first()

    if existing_job:
        raise HTTPException(
            status_code=409,
            detail="This job URL already exists.",
        )

    job = Job(**job_fields)

    try:
        db.add(job)
        db.commit()
        db.refresh(job)

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not create job due to a database error.",
        ) from None

    return job