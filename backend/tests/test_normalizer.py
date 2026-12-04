
import pytest

from backend.app.services.discovery.normalizer import (
    clean_description,
    normalize_greenhouse_job,
    normalize_lever_job,
    extract_country,
)


def test_clean_description_removes_html():
    result = clean_description(
        "&lt;h2&gt;About Us&lt;/h2&gt;"
        "&lt;p&gt;Building useful software.&lt;/p&gt;"
    )

    assert result == "About Us\nBuilding useful software."
    assert "<h2>" not in result
    assert "&lt;" not in result


def test_clean_description_handles_plain_text():
    result = clean_description("A plain text description.")

    assert result == "A plain text description."


def test_clean_description_handles_empty_values():
    assert clean_description(None) is None
    assert clean_description("") is None


def test_normalize_greenhouse_job():
    raw_job = {
        "id": 123,
        "title": "ML Engineer",
        "location": {"name": "Berlin, Germany"},
        "departments": [{"name": "AI Research"}],
        "content": "<p>Build ML systems.</p>",
        "absolute_url": "https://example.com/jobs/123",
        "updated_at": "2026-11-20T10:00:00Z",
    }

    result = normalize_greenhouse_job(raw_job)

    assert result["external_id"] == "123"
    assert result["title"] == "ML Engineer"
    assert result["location"] == "Berlin, Germany"
    assert result["country"] == "Germany"
    assert result["department"] == "AI Research"
    assert result["description"] == "Build ML systems."
    assert result["source"] == "greenhouse"
    assert result["source_timestamp"] == "2026-11-20T10:00:00Z"
    assert result["raw_data"] is raw_job


def test_normalize_greenhouse_job_unknown_country():
    raw_job = {
        "id": 456,
        "title": "Remote Engineer",
        "location": {"name": "Remote"},
        "absolute_url": "https://example.com/jobs/456",
    }

    result = normalize_greenhouse_job(raw_job)

    assert result["country"] is None


def test_normalize_lever_job():
    raw_job = {
        "id": "abc-123",
        "text": "Data Scientist",
        "categories": {
            "location": "Amsterdam, Netherlands",
            "team": "Data",
            "commitment": "Full-time",
        },
        "descriptionPlain": "Analyse complex datasets.",
        "hostedUrl": "https://jobs.lever.co/example/abc-123",
        "applyUrl": "https://jobs.lever.co/example/abc-123/apply",
        "workplaceType": "hybrid",
        "createdAt": 1786469891368,
    }

    result = normalize_lever_job(raw_job)

    assert result["external_id"] == "abc-123"
    assert result["title"] == "Data Scientist"
    assert result["location"] == "Amsterdam, Netherlands"
    assert result["country"] == "Netherlands"
    assert result["department"] == "Data"
    assert result["description"] == "Analyse complex datasets."
    assert result["source"] == "lever"
    assert result["application_url"].endswith("/apply")
    assert result["workplace_type"] == "hybrid"
    assert result["employment_type"] == "Full-time"
    assert result["source_timestamp"] is not None
    assert result["raw_data"] is raw_job


def test_normalize_lever_job_unknown_country():
    raw_job = {
        "id": "remote-123",
        "text": "AI Engineer",
        "categories": {
            "location": "Remote",
        },
        "hostedUrl": "https://jobs.lever.co/example/remote-123",
    }

    result = normalize_lever_job(raw_job)

    assert result["country"] is None


@pytest.mark.parametrize(
    ("location", "expected"),
    [
        ("London, UK", "United Kingdom"),
        ("London, U.K.", "United Kingdom"),
        ("Dubai, UAE", "United Arab Emirates"),
        ("Dubai, U.A.E.", "United Arab Emirates"),
        ("New York, USA", "United States"),
        ("Seoul, South Korea", "Korea, Republic of"),
        ("Seoul, Korea, Republic of", "Korea, Republic of"),
        ("Berlin, Germany", "Germany"),
        ("Berlin, DE", "Germany"),
        ("Tokyo, JPN", "Japan"),
        ("Toronto, CAN", "Canada"),
        ("San Francisco, CA", None),
        ("California, USA", "United States"),
        ("Remote - Europe", None),
        ("Remote", None),
        ("Amsterdam", None),
    ],
)
def test_extract_country_aliases(location, expected):
    assert extract_country(location) == expected
