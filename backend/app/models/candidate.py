from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Column,
    DateTime,
    Integer,
    JSON,
    String,
    Text,
)

from backend.app.core.database import Base


class Candidate(Base):
    __tablename__ = "candidates"

    __table_args__ = (
        CheckConstraint(
            "profile_key = 1",
            name="ck_candidates_single_profile_key",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    profile_key = Column(
        Integer,
        nullable=False,
        unique=True,
        default=1,
        server_default="1",
    )

    # Basic candidate information
    full_name = Column(String(255), nullable=False)
    email = Column(String(320), nullable=True)
    phone = Column(String(50), nullable=True)
    current_location = Column(String(255), nullable=True)

    # Professional information
    professional_summary = Column(Text, nullable=True)
    education = Column(JSON, nullable=True)
    skills = Column(JSON, nullable=True)
    experience = Column(JSON, nullable=True)
    projects = Column(JSON, nullable=True)
    certifications = Column(JSON, nullable=True)

    # Job search preferences
    target_roles = Column(JSON, nullable=True)
    preferred_countries = Column(JSON, nullable=True)
    excluded_countries = Column(JSON, nullable=True)
    work_arrangements = Column(JSON, nullable=True)
    visa_requirements = Column(Text, nullable=True)

    # Profile management
    profile_status = Column(
        String(50),
        nullable=False,
        default="incomplete",
    )

    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )