
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class CompanyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=255)
    website_url: HttpUrl | None = None
    careers_url: HttpUrl | None = None
    headquarters_country: str | None = Field(default=None, max_length=100)


class CompanyUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=255)
    website_url: HttpUrl | None = None
    careers_url: HttpUrl | None = None
    headquarters_country: str | None = Field(default=None, max_length=100)
    is_active: bool | None = None


class CompanyBoardCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Literal["greenhouse", "lever"]
    board_identifier: str = Field(min_length=1, max_length=255)
    board_url: HttpUrl | None = None


class CompanyBoardResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_id: int
    provider: str
    board_identifier: str
    board_url: str | None = None
    discovery_status: str
    last_checked_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class CompanyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    website_url: str | None = None
    careers_url: str | None = None
    headquarters_country: str | None = None
    is_active: bool
    boards: list[CompanyBoardResponse] = []
    created_at: datetime
    updated_at: datetime


class CompanyDiscoveryRequest(BaseModel):
    """Validate a request to discover potential companies."""

    model_config = ConfigDict(extra="forbid")

    source: Literal["wikidata", "gleif", "all"] = "wikidata"
    query: str = Field(min_length=1, max_length=255)
    limit: int = Field(default=20, ge=1, le=50)


class CompanyDiscoveryCandidate(BaseModel):
    """Represent a potential company returned by a discovery source."""

    name: str
    website_url: HttpUrl | None = None
    headquarters_country: str | None = None
    external_id: str
    source: str
    entity_status: str | None = None
    registration_status: str | None = None


class CompanyDiscoveryResponse(BaseModel):
    """Summarize a company discovery search."""

    source: str
    query: str
    results_count: int
    companies: list[CompanyDiscoveryCandidate]
