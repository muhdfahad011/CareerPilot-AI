from datetime import datetime

from pydantic import BaseModel, ConfigDict


class CandidateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str | None = None
    phone: str | None = None
    current_location: str | None = None

    professional_summary: str | None = None
    education: list[dict] | None = None
    skills: list[str] | None = None
    experience: list[dict] | None = None
    projects: list[dict] | None = None
    certifications: list[dict] | None = None

    target_roles: list[str] | None = None
    preferred_countries: list[str] | None = None
    excluded_countries: list[str] | None = None
    work_arrangements: list[str] | None = None
    visa_requirements: str | None = None

    profile_status: str
    created_at: datetime
    updated_at: datetime