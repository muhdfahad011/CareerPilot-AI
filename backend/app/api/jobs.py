import httpx

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models import Job
from backend.app.schemas.job import JobCreate, JobDiscoveryRequest
from backend.app.schemas.job_response import (
    JobDiscoveryResponse,
    JobResponse,
)
from backend.app.schemas.global_job_discovery import (
    GlobalJobDiscoveryResponse,
)
from backend.app.services.discovery.sources.greenhouse import GreenhouseAdapter
from backend.app.services.discovery.sources.lever import LeverAdapter
from backend.app.services.job_discovery import save_provider_job
from backend.app.services.global_job_discovery import discover_all_jobs


router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.get("/", response_model=list[JobResponse])
def list_jobs(db: Session = Depends(get_db)):
    return db.query(Job).order_by(Job.discovered_at.desc()).all()


@router.post("/", response_model=JobResponse)
def create_job(job_data: JobCreate, db: Session = Depends(get_db)):
    job_fields = job_data.model_dump(mode="json")
    job_fields["source_url"] = str(job_data.source_url)

    if job_data.application_url:
        job_fields["application_url"] = str(job_data.application_url)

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


@router.post(
    "/discover",
    response_model=JobDiscoveryResponse,
)
async def discover_jobs(
    request: JobDiscoveryRequest,
    db: Session = Depends(get_db),
):
    """Discover and save jobs from a supported company job board."""

    if request.provider == "greenhouse":
        adapter = GreenhouseAdapter()
    else:
        adapter = LeverAdapter()

    try:
        raw_jobs = await adapter.fetch_jobs(request.board_identifier)

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from None

    except httpx.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Could not retrieve jobs from the provider.",
        ) from None

    except RuntimeError as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        ) from None

    created_count = 0
    duplicate_count = 0
    saved_jobs = []

    try:
        for raw_job in raw_jobs:
            job, created = save_provider_job(
                db=db,
                raw_job=raw_job,
                provider=request.provider,
                company_name=request.company_name,
            )

            saved_jobs.append(job)

            if created:
                created_count += 1
            else:
                duplicate_count += 1

    except (SQLAlchemyError, ValueError):
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Job discovery succeeded, but saving the results failed.",
        ) from None

    return JobDiscoveryResponse(
        provider=request.provider,
        company_name=request.company_name,
        fetched_count=len(raw_jobs),
        created_count=created_count,
        duplicate_count=duplicate_count,
        jobs=saved_jobs,
    )


@router.post(
    "/discover-all",
    response_model=GlobalJobDiscoveryResponse,
)
async def discover_all_registered_jobs(
    db: Session = Depends(get_db),
):
    """Discover jobs across all active companies with verified job boards."""

    try:
        return await discover_all_jobs(db)

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Global job discovery encountered a database error.",
        ) from None