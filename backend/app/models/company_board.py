
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from backend.app.core.database import Base


class CompanyBoard(Base):
    __tablename__ = "company_boards"

    __table_args__ = (
        UniqueConstraint(
            "provider",
            "board_identifier",
            name="uq_company_boards_provider_identifier",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    # Company relationship
    company_id = Column(
        Integer,
        ForeignKey("companies.id"),
        nullable=False,
        index=True,
    )

    company = relationship(
        "Company",
        back_populates="boards",
    )

    # Job board identity
    provider = Column(String(50), nullable=False, index=True)
    board_identifier = Column(String(255), nullable=False)
    board_url = Column(String(2048), nullable=True)

    # Discovery tracking
    discovery_status = Column(
        String(50),
        nullable=False,
        default="pending",
    )

    last_checked_at = Column(DateTime(timezone=True), nullable=True)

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
