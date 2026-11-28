from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class JobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=255)
    company: str = Field(min_length=1, max_length=255)
    location: str | None = None
    country: str | None = None
    description: str | None = None
    source_url: HttpUrl
    source: str | None = None
    employment_type: str | None = None
    experience_level: str | None = None
    visa_sponsorship: str | None = "Unknown"