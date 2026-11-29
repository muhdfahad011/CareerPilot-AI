
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Integer, String
from sqlalchemy.orm import relationship

from backend.app.core.database import Base


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, index=True)

    # Company identity
    name = Column(String(255), nullable=False, unique=True, index=True)
    website_url = Column(String(2048), nullable=True)
    careers_url = Column(String(2048), nullable=True)

    # Company location
    headquarters_country = Column(String(100), nullable=True)

    # Registry status
    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
    )

    # Relationship with registered job boards
    boards = relationship(
        "CompanyBoard",
        back_populates="company",
        cascade="all, delete-orphan",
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
