import re
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from typing import Any


class DescriptionParser(HTMLParser):
    """Extract readable text from HTML job descriptions."""

    BLOCK_TAGS = {
        "p", "div", "br", "h1", "h2", "h3", "h4",
        "li", "ul", "ol", "section", "tr",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self) -> str:
        text = "".join(self.parts)
        lines = [
            re.sub(r"\s+", " ", line).strip()
            for line in text.splitlines()
        ]
        return "\n".join(line for line in lines if line)


def clean_description(value: Any) -> str | None:
    """Convert HTML or escaped HTML into readable plain text."""

    if not isinstance(value, str) or not value.strip():
        return None

    decoded = unescape(value)

    parser = DescriptionParser()
    parser.feed(decoded)
    parser.close()

    return parser.get_text() or None


def normalize_greenhouse_job(
    job: dict[str, Any],
) -> dict[str, Any]:
    """Convert a Greenhouse job record into CareerPilot's common format."""

    location_data = job.get("location") or {}
    departments = job.get("departments") or []

    department_names = [
        item.get("name")
        for item in departments
        if isinstance(item, dict) and item.get("name")
    ]

    return {
        "external_id": str(job.get("id", "")),
        "title": job.get("title"),
        "company": None,
        "location": location_data.get("name"),
        "department": ", ".join(department_names) or None,
        "description": clean_description(job.get("content")),
        "source": "greenhouse",
        "source_url": job.get("absolute_url"),
        "application_url": job.get("absolute_url"),
        "workplace_type": None,
        "employment_type": None,
        "source_timestamp": job.get("updated_at"),
        "raw_data": job,
    }


def normalize_lever_job(
    job: dict[str, Any],
) -> dict[str, Any]:
    """Convert a Lever job record into CareerPilot's common format."""

    categories = job.get("categories") or {}

    if not isinstance(categories, dict):
        categories = {}

    created_at = job.get("createdAt")
    source_timestamp = None

    if isinstance(created_at, (int, float)):
        source_timestamp = datetime.fromtimestamp(
            created_at / 1000,
            tz=timezone.utc,
        ).isoformat()

    return {
        "external_id": str(job.get("id", "")),
        "title": job.get("text"),
        "company": None,
        "location": categories.get("location"),
        "department": categories.get("team"),
        "description": clean_description(job.get("descriptionPlain")),
        "source": "lever",
        "source_url": job.get("hostedUrl"),
        "application_url": job.get("applyUrl") or job.get("hostedUrl"),
        "workplace_type": job.get("workplaceType"),
        "employment_type": categories.get("commitment"),
        "source_timestamp": source_timestamp,
        "raw_data": job,
    }