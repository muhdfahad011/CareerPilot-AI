
import httpx
import pytest

from backend.app.services.company_careers_discovery import (
    CompanyCareersDiscoveryService,
)


def test_extract_candidates_prioritizes_careers_links():
    service = CompanyCareersDiscoveryService()

    homepage_html = """
    <html>
        <body>
            <a href="/about">About us</a>
            <a href="/careers">Careers</a>
            <a href="/jobs">Open positions</a>
            <a href="https://example.com/careers">Careers</a>
            <a href="https://external.com/jobs">Jobs</a>
        </body>
    </html>
    """

    candidates = service._extract_candidates(
        "https://example.com",
        homepage_html,
    )

    assert candidates[0] == "https://example.com/careers"
    assert "https://example.com/jobs" in candidates
    assert all("external.com" not in url for url in candidates)
    assert len(candidates) == 2


def test_extract_candidates_removes_duplicate_links():
    service = CompanyCareersDiscoveryService()

    homepage_html = """
    <html>
        <body>
            <a href="/careers">Careers</a>
            <a href="/careers/">Jobs</a>
        </body>
    </html>
    """

    candidates = service._extract_candidates(
        "https://example.com",
        homepage_html,
    )

    assert len(candidates) == 1


def test_extract_candidates_ignores_non_careers_links():
    service = CompanyCareersDiscoveryService()

    homepage_html = """
    <html>
        <body>
            <a href="/about">About us</a>
            <a href="/contact">Contact</a>
            <a href="mailto:jobs@example.com">Email us</a>
            <a href="#section">Section</a>
        </body>
    </html>
    """

    candidates = service._extract_candidates(
        "https://example.com",
        homepage_html,
    )

    assert candidates == []


def test_official_domain_validation():
    service = CompanyCareersDiscoveryService()

    assert service._belongs_to_official_domain(
        "https://www.example.com/careers",
        "https://example.com",
    )

    assert service._belongs_to_official_domain(
        "https://careers.example.com",
        "https://example.com",
    )

    assert not service._belongs_to_official_domain(
        "https://example.com.evil.org/careers",
        "https://example.com",
    )

    assert not service._belongs_to_official_domain(
        "https://evil-example.com/careers",
        "https://example.com",
    )


def test_careers_keyword_matching():
    service = CompanyCareersDiscoveryService()

    assert service._contains_careers_keyword("/company/careers")
    assert service._contains_careers_keyword("Join our team")
    assert service._contains_careers_keyword("/open-positions")

    assert not service._contains_careers_keyword("/about")
    assert not service._contains_careers_keyword("/careeristic")


@pytest.mark.anyio
async def test_discover_careers_page_from_homepage_link(monkeypatch):
    service = CompanyCareersDiscoveryService()

    async def fake_fetch_page(url):
        return (
            "https://example.com/",
            '<a href="/careers">Careers</a>',
        )

    async def fake_crawl(url):
        assert url == "https://example.com/careers"

        return {
            "final_url": url,
            "links_found": 1,
            "job_board_urls": [
                "https://boards.greenhouse.io/example"
            ],
        }

    monkeypatch.setattr(
        service.crawler,
        "_fetch_page",
        fake_fetch_page,
    )

    monkeypatch.setattr(
        service.crawler,
        "crawl",
        fake_crawl,
    )

    result = await service.discover_careers_page(
        "https://example.com"
    )

    assert result["found"] is True
    assert result["careers_url"] == "https://example.com/careers"
    assert result["links_found"] == 1
    assert result["job_board_urls"] == [
        "https://boards.greenhouse.io/example"
    ]


@pytest.mark.anyio
async def test_discover_careers_page_uses_website_root_fallback(
    monkeypatch,
):
    service = CompanyCareersDiscoveryService()
    attempted_urls = []

    async def fake_fetch_page(url):
        return (
            "https://example.com/en/",
            "<html><body>Company homepage</body></html>",
        )

    async def fake_crawl(url):
        attempted_urls.append(url)

        if url == "https://example.com/careers":
            return {
                "final_url": url,
                "links_found": 0,
                "job_board_urls": [],
            }

        raise httpx.ConnectError(
            "Page unavailable",
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(
        service.crawler,
        "_fetch_page",
        fake_fetch_page,
    )

    monkeypatch.setattr(
        service.crawler,
        "crawl",
        fake_crawl,
    )

    result = await service.discover_careers_page(
        "https://example.com"
    )

    assert result["found"] is True
    assert result["careers_url"] == "https://example.com/careers"
    assert attempted_urls[0] == "https://example.com/careers"


@pytest.mark.anyio
async def test_discover_careers_page_rejects_external_homepage_redirect(
    monkeypatch,
):
    service = CompanyCareersDiscoveryService()

    async def fake_fetch_page(url):
        return (
            "https://external.com/",
            "<html></html>",
        )

    monkeypatch.setattr(
        service.crawler,
        "_fetch_page",
        fake_fetch_page,
    )

    with pytest.raises(ValueError, match="redirected outside"):
        await service.discover_careers_page(
            "https://example.com"
        )


@pytest.mark.anyio
async def test_discover_careers_page_rejects_invalid_website():
    service = CompanyCareersDiscoveryService()

    with pytest.raises(ValueError):
        await service.discover_careers_page(
            "not-a-valid-url"
        )


@pytest.mark.anyio
async def test_discover_careers_page_returns_not_found(
    monkeypatch,
):
    service = CompanyCareersDiscoveryService()

    async def fake_fetch_page(url):
        return (
            "https://example.com/",
            "<html><body>No careers links</body></html>",
        )

    async def fake_crawl(url):
        raise httpx.ConnectError(
            "Page unavailable",
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(
        service.crawler,
        "_fetch_page",
        fake_fetch_page,
    )

    monkeypatch.setattr(
        service.crawler,
        "crawl",
        fake_crawl,
    )

    result = await service.discover_careers_page(
        "https://example.com"
    )

    assert result["found"] is False
    assert result["careers_url"] is None
    assert result["job_board_urls"] == []
