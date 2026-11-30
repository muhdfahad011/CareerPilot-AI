
from datetime import datetime, timezone

import httpx

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models import Company, CompanyBoard
from backend.app.schemas.company import (
    CompanyBoardCreate,
    CompanyBoardResponse,
    CompanyCreate,
    CompanyResponse,
    CompanyUpdate,
    CompanyDiscoveryRequest,
    CompanyDiscoveryCandidate,
    CompanyDiscoveryResponse,
)
from backend.app.services.company_discovery import (
    discover_registered_board,
)
from backend.app.services.company_source_discovery import (
    discover_companies,
)
from backend.app.services.company_job_board_discovery import (
    CompanyJobBoardDiscoveryService,
)

router = APIRouter(prefix="/companies", tags=["Companies"])


@router.post(
    "/discover",
    response_model=CompanyDiscoveryResponse,
)
async def search_companies(
    request: CompanyDiscoveryRequest,
):
    """Discover potential companies without registering them."""

    try:
        companies = await discover_companies(
            query=request.query,
            source=request.source,
            limit=request.limit,
        )

        return CompanyDiscoveryResponse(
            source=request.source,
            query=request.query,
            results_count=len(companies),
            companies=companies,
        )

    except (httpx.HTTPError, ValueError, RuntimeError):
        raise HTTPException(
            status_code=502,
            detail="Company discovery failed for the selected source.",
        ) from None


@router.post("/", response_model=CompanyResponse, status_code=201)
def create_company(
    company_data: CompanyCreate,
    db: Session = Depends(get_db),
):
    company_fields = company_data.model_dump(mode="json")

    existing_company = (
        db.query(Company)
        .filter(Company.name == company_fields["name"])
        .first()
    )

    if existing_company:
        raise HTTPException(
            status_code=409,
            detail="A company with this name already exists.",
        )

    company = Company(**company_fields)

    try:
        db.add(company)
        db.commit()
        db.refresh(company)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A company with this name already exists.",
        ) from None

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not create company due to a database error.",
        ) from None

    return company


@router.get("/", response_model=list[CompanyResponse])
def list_companies(db: Session = Depends(get_db)):
    return (
        db.query(Company)
        .order_by(Company.name.asc())
        .all()
    )


@router.get("/{company_id}", response_model=CompanyResponse)
def get_company(
    company_id: int,
    db: Session = Depends(get_db),
):
    company = db.query(Company).filter(
        Company.id == company_id
    ).first()

    if not company:
        raise HTTPException(
            status_code=404,
            detail="Company not found.",
        )

    return company


@router.put("/{company_id}", response_model=CompanyResponse)
def update_company(
    company_id: int,
    company_data: CompanyUpdate,
    db: Session = Depends(get_db),
):
    company = db.query(Company).filter(
        Company.id == company_id
    ).first()

    if not company:
        raise HTTPException(
            status_code=404,
            detail="Company not found.",
        )

    update_fields = company_data.model_dump(
        exclude_unset=True,
        mode="json",
    )

    for field, value in update_fields.items():
        setattr(company, field, value)

    try:
        db.commit()
        db.refresh(company)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A company with this name already exists.",
        ) from None

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not update company due to a database error.",
        ) from None

    return company


@router.post(
    "/{company_id}/discover-boards",
)
async def discover_company_job_boards(
    company_id: int,
    db: Session = Depends(get_db),
):
    """Automatically discover and register a company's supported job boards."""

    company = (
        db.query(Company)
        .filter(Company.id == company_id)
        .first()
    )

    if not company:
        raise HTTPException(
            status_code=404,
            detail="Company not found.",
        )

    if not company.is_active:
        raise HTTPException(
            status_code=409,
            detail="Cannot discover boards for an inactive company.",
        )

    service = CompanyJobBoardDiscoveryService()

    try:
        result = await service.discover_and_register(
            db=db,
            company=company,
        )

        return result

    except ValueError as exc:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from None

    except (httpx.HTTPError, RuntimeError):
        db.rollback()

        raise HTTPException(
            status_code=502,
            detail="Could not retrieve or verify the company's job boards.",
        ) from None

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not save discovered job boards.",
        ) from None


@router.post(
    "/{company_id}/boards",
    response_model=CompanyBoardResponse,
    status_code=201,
)
def add_company_board(
    company_id: int,
    board_data: CompanyBoardCreate,
    db: Session = Depends(get_db),
):
    company = db.query(Company).filter(
        Company.id == company_id
    ).first()

    if not company:
        raise HTTPException(
            status_code=404,
            detail="Company not found.",
        )

    board_fields = board_data.model_dump(mode="json")

    existing_board = (
        db.query(CompanyBoard)
        .filter(
            CompanyBoard.provider == board_fields["provider"],
            CompanyBoard.board_identifier == board_fields["board_identifier"],
        )
        .first()
    )

    if existing_board:
        raise HTTPException(
            status_code=409,
            detail="This job board is already registered.",
        )

    board = CompanyBoard(
        company_id=company_id,
        **board_fields,
    )

    try:
        db.add(board)
        db.commit()
        db.refresh(board)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This job board is already registered.",
        ) from None

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Could not register job board due to a database error.",
        ) from None

    return board


@router.post("/{company_id}/boards/{board_id}/discover")
async def discover_company_board(
    company_id: int,
    board_id: int,
    db: Session = Depends(get_db),
):
    """Discover jobs through a company's registered job board."""

    company = db.query(Company).filter(
        Company.id == company_id
    ).first()

    if not company:
        raise HTTPException(
            status_code=404,
            detail="Company not found.",
        )

    if not company.is_active:
        raise HTTPException(
            status_code=409,
            detail="Cannot discover jobs for an inactive company.",
        )

    board = (
        db.query(CompanyBoard)
        .filter(
            CompanyBoard.id == board_id,
            CompanyBoard.company_id == company_id,
        )
        .first()
    )

    if not board:
        raise HTTPException(
            status_code=404,
            detail="Registered job board not found.",
        )

    try:
        result = await discover_registered_board(
            db=db,
            board=board,
        )

        board.discovery_status = "completed"
        board.last_checked_at = datetime.now(timezone.utc)

        db.commit()

        result["board_id"] = board.id
        result["discovery_status"] = board.discovery_status

        return result

    except (httpx.HTTPError, ValueError, RuntimeError):
        db.rollback()

        board.discovery_status = "failed"
        board.last_checked_at = datetime.now(timezone.utc)

        try:
            db.commit()
        except SQLAlchemyError:
            db.rollback()

        raise HTTPException(
            status_code=502,
            detail="Job discovery failed for the registered board.",
        ) from None

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not save discovered jobs due to a database error.",
        ) from None
