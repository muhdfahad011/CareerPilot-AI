
import logging
from datetime import datetime, timezone

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.models import Company, CompanyBoard
from backend.app.schemas.global_job_discovery import (
    BoardDiscoveryResult,
    GlobalJobDiscoveryResponse,
)
from backend.app.services.discovery.sources.greenhouse import GreenhouseAdapter
from backend.app.services.discovery.sources.lever import LeverAdapter
from backend.app.services.job_discovery import save_provider_job


logger = logging.getLogger(__name__)

SUPPORTED_PROVIDERS = {"greenhouse", "lever"}


async def discover_all_jobs(
    db: Session,
) -> GlobalJobDiscoveryResponse:
    """
    Discover jobs across all active companies with verified job boards.

    Failures on individual boards or jobs are isolated so that
    remaining discovery operations can continue.
    """

    boards = (
        db.query(CompanyBoard)
        .join(Company, CompanyBoard.company_id == Company.id)
        .filter(
            Company.is_active.is_(True),
            CompanyBoard.discovery_status == "verified",
            CompanyBoard.provider.in_(SUPPORTED_PROVIDERS),
        )
        .order_by(Company.name.asc(), CompanyBoard.id.asc())
        .all()
    )

    results: list[BoardDiscoveryResult] = []

    companies_checked = len({
        board.company_id for board in boards
    })

    boards_succeeded = 0
    boards_failed = 0

    jobs_fetched = 0
    jobs_created = 0
    jobs_duplicated = 0
    jobs_failed = 0

    for board in boards:
        # Preserve values before rollback or commit can expire ORM objects.
        board_id = board.id
        company_id = board.company_id
        company_name = board.company.name
        provider = board.provider
        board_identifier = board.board_identifier

        result = BoardDiscoveryResult(
            company_id=company_id,
            company_name=company_name,
            board_id=board_id,
            provider=provider,
            board_identifier=board_identifier,
            status="pending",
        )

        try:
            if provider == "greenhouse":
                adapter = GreenhouseAdapter()
            elif provider == "lever":
                adapter = LeverAdapter()
            else:
                raise ValueError("Unsupported job provider.")

            raw_jobs = await adapter.fetch_jobs(board_identifier)

            result.fetched_count = len(raw_jobs)
            jobs_fetched += len(raw_jobs)

            for raw_job in raw_jobs:
                try:
                    _, created = save_provider_job(
                        db=db,
                        raw_job=raw_job,
                        provider=provider,
                        company_name=company_name,
                    )

                    if created:
                        result.created_count += 1
                        jobs_created += 1
                    else:
                        result.duplicate_count += 1
                        jobs_duplicated += 1

                except Exception:
                    db.rollback()

                    logger.exception(
                        "Failed to process a job from board %s.",
                        board_id,
                    )

                    result.failed_count += 1
                    jobs_failed += 1

            result.status = (
                "partial" if result.failed_count else "success"
            )

        except Exception:
            db.rollback()

            logger.exception(
                "Global discovery failed for board %s.",
                board_id,
            )

            result.status = "failed"
            result.error = (
                "Could not retrieve or process jobs from this board."
            )

        # Record the attempt without changing verification status.
        try:
            db.query(CompanyBoard).filter(
                CompanyBoard.id == board_id
            ).update(
                {
                    CompanyBoard.last_checked_at:
                        datetime.now(timezone.utc)
                },
                synchronize_session=False,
            )

            db.commit()

        except SQLAlchemyError:
            db.rollback()

            logger.exception(
                "Could not update the discovery timestamp for board %s.",
                board_id,
            )

            result.status = "failed"
            result.error = (
                "Discovery results could not be fully recorded."
            )

        # Count each board exactly once, after all operations finish.
        if result.status == "failed":
            boards_failed += 1
        else:
            boards_succeeded += 1

        results.append(result)

    if not boards:
        overall_status = "no_verified_boards"
    elif boards_failed == len(boards):
        overall_status = "failed"
    elif boards_failed or jobs_failed:
        overall_status = "partial"
    else:
        overall_status = "success"

    return GlobalJobDiscoveryResponse(
        status=overall_status,
        companies_checked=companies_checked,
        boards_checked=len(boards),
        boards_succeeded=boards_succeeded,
        boards_failed=boards_failed,
        jobs_fetched=jobs_fetched,
        jobs_created=jobs_created,
        jobs_duplicated=jobs_duplicated,
        jobs_failed=jobs_failed,
        results=results,
    )
