
import pytest

from backend.app.services.job_board_identification import (
    JobBoardIdentificationService,
)


@pytest.fixture
def detector():
    return JobBoardIdentificationService()


def test_identifies_greenhouse_board(detector):
    result = detector.identify_board(
        "https://boards.greenhouse.io/stripe"
    )

    assert result == {
        "provider": "greenhouse",
        "board_identifier": "stripe",
        "board_url": "https://boards.greenhouse.io/stripe",
    }


def test_identifies_lever_board(detector):
    result = detector.identify_board(
        "https://jobs.lever.co/netflix"
    )

    assert result == {
        "provider": "lever",
        "board_identifier": "netflix",
        "board_url": "https://jobs.lever.co/netflix",
    }


def test_identifies_greenhouse_job_url(detector):
    result = detector.identify_board(
        "https://boards.greenhouse.io/stripe/jobs/12345"
    )

    assert result["provider"] == "greenhouse"
    assert result["board_identifier"] == "stripe"


def test_identifies_lever_job_url(detector):
    result = detector.identify_board(
        "https://jobs.lever.co/netflix/12345"
    )

    assert result["provider"] == "lever"
    assert result["board_identifier"] == "netflix"


@pytest.mark.parametrize(
    "url",
    [
        "",
        "not-a-url",
        "ftp://boards.greenhouse.io/stripe",
        "https://example.com/careers",
        "https://boards.greenhouse.io.evil.com/stripe",
        "https://jobs.lever.co.evil.com/netflix",
        "https://boards.greenhouse.io",
        "https://jobs.lever.co",
        "https://boards.greenhouse.io/invalid%20board",
        "https://user:password@boards.greenhouse.io/stripe",
    ],
)
def test_rejects_unsupported_or_invalid_urls(detector, url):
    assert detector.identify_board(url) is None


def test_identifies_unique_boards_from_multiple_urls(detector):
    urls = [
        "https://boards.greenhouse.io/stripe",
        "https://boards.greenhouse.io/stripe/jobs/123",
        "https://jobs.lever.co/netflix",
        "https://example.com/careers",
    ]

    results = detector.identify_boards(urls)

    assert len(results) == 2

    assert results[0]["provider"] == "greenhouse"
    assert results[0]["board_identifier"] == "stripe"

    assert results[1]["provider"] == "lever"
    assert results[1]["board_identifier"] == "netflix"


def test_deduplicates_board_identifiers_case_insensitively(detector):
    urls = [
        "https://boards.greenhouse.io/Stripe",
        "https://boards.greenhouse.io/stripe",
    ]

    results = detector.identify_boards(urls)

    assert len(results) == 1


def test_rejects_non_list_input(detector):
    with pytest.raises(ValueError, match="list"):
        detector.identify_boards("https://boards.greenhouse.io/stripe")
