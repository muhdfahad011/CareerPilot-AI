from datetime import datetime

from pydantic import BaseModel, ConfigDict


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    company: str
    location: str | None = None
    country: str | None = None
    description: str | None = None
    source_url: str
    source: str | None = None
    employment_type: str | None = None
    experience_level: str | None = None
    visa_sponsorship: str | None = None
    status: str
    discovered_at: datetime