
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class JobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Job identity
    external_id: str | None = None
    title: str = Field(min_length=1, max_length=255)
    company: str = Field(min_length=1, max_length=255)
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
    source_url: HttpUrl
    application_url: HttpUrl | None = None
    source: str | None = None
    visa_sponsorship: str | None = "Unknown"

    # Source metadata
    source_timestamp: str | None = None
    source_data: dict[str, Any] | None = None


class JobDiscoveryRequest(BaseModel):
    """Validate a request to discover jobs from a supported provider."""

    model_config = ConfigDict(extra="forbid")

    provider: Literal["greenhouse", "lever"]
    board_identifier: str = Field(min_length=1, max_length=255)
    company_name: str = Field(min_length=1, max_length=255)
