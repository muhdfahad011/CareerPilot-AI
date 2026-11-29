
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int

    # Job identity
    external_id: str | None = None
    title: str
    company: str
    department: str | None = None

    # Location and work arrangement
    location: str | None = None
    country: str | None = None
    workplace_type: str | None = None

    # Job details
    description: str | None = None
    employment_type: str | None = None
    experience_level: str | None = None

    # Application information
    source_url: str
    application_url: str | None = None
    source: str | None = None
    visa_sponsorship: str | None = None

    # Source metadata
    source_timestamp: str | None = None
    source_data: dict[str, Any] | None = None

    # Tracking
    status: str
    discovered_at: datetime


class JobDiscoveryResponse(BaseModel):
    """Summarize the result of a job discovery operation."""

    provider: str
    company_name: str
    fetched_count: int
    created_count: int
    duplicate_count: int
    jobs: list[JobResponse]
