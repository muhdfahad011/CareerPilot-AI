from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class CandidateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=1, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    current_location: str | None = Field(default=None, max_length=255)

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

    @field_validator("full_name", mode="before")
    @classmethod
    def reject_null_full_name(cls, value):
        if value is None:
            raise ValueError("Full name cannot be null.")

        return value