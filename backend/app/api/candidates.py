from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models import Candidate
from backend.app.schemas.candidate import CandidateCreate
from backend.app.schemas.candidate_response import CandidateResponse
from backend.app.schemas.candidate_update import CandidateUpdate

router = APIRouter(prefix="/candidates", tags=["Candidates"])


@router.post("/", response_model=CandidateResponse)
def create_candidate(
    candidate_data: CandidateCreate,
    db: Session = Depends(get_db),
):
    existing_candidate = db.query(Candidate).first()

    if existing_candidate:
        raise HTTPException(
            status_code=409,
            detail="A candidate profile already exists.",
        )

    candidate = Candidate(**candidate_data.model_dump())

    try:
        db.add(candidate)
        db.commit()
        db.refresh(candidate)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="A candidate profile already exists.",
        ) from None

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not create candidate profile due to a database error.",
        ) from None

    return candidate


@router.get("/", response_model=CandidateResponse)
def get_candidate(db: Session = Depends(get_db)):
    candidate = db.query(Candidate).first()

    if not candidate:
        raise HTTPException(
            status_code=404,
            detail="Candidate profile not found.",
        )

    return candidate


@router.put("/", response_model=CandidateResponse)
def update_candidate(
    candidate_data: CandidateUpdate,
    db: Session = Depends(get_db),
):
    candidate = db.query(Candidate).first()

    if not candidate:
        raise HTTPException(
            status_code=404,
            detail="Candidate profile not found.",
        )

    update_fields = candidate_data.model_dump(exclude_unset=True)

    for field, value in update_fields.items():
        setattr(candidate, field, value)

    try:
        db.commit()
        db.refresh(candidate)

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Could not update candidate profile due to a database error.",
        ) from None

    return candidate