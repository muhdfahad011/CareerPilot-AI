
import re
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from typing import Any

import pycountry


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


def extract_country(location: Any) -> str | None:
    """
    Extract a country only when its name, alias or an
    unambiguous ISO code appears explicitly as a location component.

    Supports official country names containing commas.
    Ambiguous two-letter codes are deliberately not accepted.
    City-only and remote locations remain unresolved.
    """

    if not isinstance(location, str) or not location.strip():
        return None

    parts = [
        part.strip()
        for part in re.split(r"[,|]", location)
        if part.strip()
    ]

    aliases = {
        "uk": "United Kingdom",
        "u.k.": "United Kingdom",
        "britain": "United Kingdom",
        "great britain": "United Kingdom",
        "uae": "United Arab Emirates",
        "u.a.e.": "United Arab Emirates",
        "south korea": "Korea, Republic of",
        "north korea": "Korea, Democratic People's Republic of",
    }

    ambiguous_alpha_2 = {
        "al", "ak", "az", "ar", "ca", "co", "ct",
        "fl", "ga", "hi", "id", "il", "in", "ia", "ks",
        "ky", "la", "me", "md", "ma", "mi", "mn", "ms",
        "mo", "mt", "ne", "nv", "nh", "nj", "nm", "ny",
        "nc", "nd", "oh", "ok", "or", "pa", "ri", "sc",
        "sd", "tn", "tx", "ut", "vt", "va", "wa", "wv",
        "wi", "wy",
    }

    countries = list(pycountry.countries)

    # Check country components from right to left.
    # Try progressively longer suffixes to support names
    # such as "Korea, Republic of".
    for start in range(len(parts) - 1, -1, -1):
        normalized = ", ".join(parts[start:]).casefold()

        if normalized in aliases:
            return aliases[normalized]

        for country in countries:
            names = {
                country.name.casefold(),
                getattr(country, "official_name", "").casefold(),
                getattr(country, "common_name", "").casefold(),
            }

            names.discard("")

            if normalized in names:
                return country.name

            alpha_2 = getattr(country, "alpha_2", "").casefold()
            alpha_3 = getattr(country, "alpha_3", "").casefold()

            if normalized == alpha_3:
                return country.name

            if (
                normalized == alpha_2
                and normalized not in ambiguous_alpha_2
            ):
                return country.name

    return None


def normalize_greenhouse_job(
    job: dict[str, Any],
) -> dict[str, Any]:
    """Convert a Greenhouse job record into CareerPilot's common format."""

    location_data = job.get("location") or {}
    departments = job.get("departments") or []

    if not isinstance(location_data, dict):
        location_data = {}

    department_names = [
        item.get("name")
        for item in departments
        if isinstance(item, dict) and item.get("name")
    ]

    location = location_data.get("name")

    return {
        "external_id": str(job.get("id", "")),
        "title": job.get("title"),
        "company": None,
        "location": location,
        "country": extract_country(location),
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

    location = categories.get("location")

    return {
        "external_id": str(job.get("id", "")),
        "title": job.get("text"),
        "company": None,
        "location": location,
        "country": extract_country(location),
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
