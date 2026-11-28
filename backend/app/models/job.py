from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, Text

from backend.app.core.database import Base


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False, index=True)
    company = Column(String(255), nullable=False, index=True)
    location = Column(String(255), nullable=True)
    country = Column(String(100), nullable=True, index=True)
    description = Column(Text, nullable=True)
    source_url = Column(String(2048), nullable=False, unique=True)
    source = Column(String(100), nullable=True)
    employment_type = Column(String(100), nullable=True)
    experience_level = Column(String(100), nullable=True)
    visa_sponsorship = Column(String(100), nullable=True)
    status = Column(String(50), nullable=False, default="discovered")
    discovered_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
