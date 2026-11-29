from sqlalchemy.orm import Session

from backend.app.models import CompanyBoard, Job
from backend.app.services.discovery.sources.greenhouse import (
    GreenhouseAdapter,
)
from backend.app.services.discovery.sources.lever import (
    LeverAdapter,
)
from backend.app.services.job_discovery import save_provider_job


async def discover_registered_board(
    db: Session,
    board: CompanyBoard,
) -> dict:
    """Discover and save jobs from a registered company board."""

    if board.provider == "greenhouse":
        adapter = GreenhouseAdapter()

    elif board.provider == "lever":
        adapter = LeverAdapter()

    else:
        raise ValueError(
            f"Unsupported job board provider: {board.provider}"
        )

    if not board.company:
        raise ValueError("The job board has no associated company.")

    company_name = board.company.name

    raw_jobs = await adapter.fetch_jobs(board.board_identifier)

    created_count = 0
    duplicate_count = 0
    saved_jobs: list[Job] = []

    for raw_job in raw_jobs:
        job, created = save_provider_job(
            db=db,
            raw_job=raw_job,
            provider=board.provider,
            company_name=company_name,
        )

        saved_jobs.append(job)

        if created:
            created_count += 1
        else:
            duplicate_count += 1

    return {
        "provider": board.provider,
        "company_name": company_name,
        "board_identifier": board.board_identifier,
        "fetched_count": len(raw_jobs),
        "created_count": created_count,
        "duplicate_count": duplicate_count,
        "jobs": saved_jobs,
    }