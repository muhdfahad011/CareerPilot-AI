from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text

from backend.app.core.database import Base


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False, index=True)

    status = Column(String(50), nullable=False, default="prepared", index=True)
    application_url = Column(String(2048), nullable=True)

    cv_version = Column(String(255), nullable=True)
    cover_letter_version = Column(String(255), nullable=True)

    submitted_at = Column(DateTime(timezone=True), nullable=True)
    confirmation_reference = Column(String(255), nullable=True)
    outcome = Column(String(100), nullable=True)
    notes = Column(Text, nullable=True)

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
