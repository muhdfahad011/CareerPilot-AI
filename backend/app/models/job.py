from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, Text
from sqlalchemy.types import JSON

from backend.app.core.database import Base


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)

    # Job identity
    external_id = Column(String(255), nullable=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    company = Column(String(255), nullable=False, index=True)
    department = Column(String(255), nullable=True)

    # Location and work arrangement
    location = Column(String(255), nullable=True)
    country = Column(String(100), nullable=True, index=True)
    workplace_type = Column(String(50), nullable=True)

    # Job details
    description = Column(Text, nullable=True)
    employment_type = Column(String(100), nullable=True)
    experience_level = Column(String(100), nullable=True)

    # Application information
    source_url = Column(String(2048), nullable=False, unique=True)
    application_url = Column(String(2048), nullable=True)
    source = Column(String(100), nullable=True)
    visa_sponsorship = Column(String(100), nullable=True)

    # Source metadata
    source_timestamp = Column(String(100), nullable=True)
    source_data = Column(JSON, nullable=True)

    # Tracking
    status = Column(
        String(50),
        nullable=False,
        default="discovered",
    )

    discovered_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )