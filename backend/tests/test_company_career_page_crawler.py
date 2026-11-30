
import pytest

from backend.app.services.company_career_page_crawler import (
    CompanyCareerPageCrawler,
)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_crawler_extracts_greenhouse_and_lever_links(monkeypatch):
    crawler = CompanyCareerPageCrawler()

    html = """
    <html>
        <body>
            <a href="https://boards.greenhouse.io/stripe">
                Greenhouse
            </a>
            <a href="https://jobs.lever.co/netflix">
                Lever
            </a>
        </body>
    </html>
    """

    async def mock_fetch_page(url):
        return url, html

    monkeypatch.setattr(crawler, "_fetch_page", mock_fetch_page)

    result = await crawler.crawl("https://example.com/careers")

    assert result["links_found"] == 2
    assert "https://boards.greenhouse.io/stripe" in result["job_board_urls"]
    assert "https://jobs.lever.co/netflix" in result["job_board_urls"]


@pytest.mark.anyio
async def test_crawler_ignores_unsupported_links(monkeypatch):
    crawler = CompanyCareerPageCrawler()

    html = """
    <html>
        <body>
            <a href="https://example.com/jobs">Example</a>
            <a href="mailto:jobs@example.com">Email</a>
            <a href="https://boards.greenhouse.io/stripe">Greenhouse</a>
        </body>
    </html>
    """

    async def mock_fetch_page(url):
        return url, html

    monkeypatch.setattr(crawler, "_fetch_page", mock_fetch_page)

    result = await crawler.crawl("https://example.com/careers")

    assert result["links_found"] == 1
    assert result["job_board_urls"] == [
        "https://boards.greenhouse.io/stripe"
    ]


@pytest.mark.anyio
async def test_crawler_removes_duplicate_links(monkeypatch):
    crawler = CompanyCareerPageCrawler()

    html = """
    <html>
        <body>
            <a href="https://boards.greenhouse.io/stripe">First</a>
            <a href="https://boards.greenhouse.io/stripe">Second</a>
        </body>
    </html>
    """

    async def mock_fetch_page(url):
        return url, html

    monkeypatch.setattr(crawler, "_fetch_page", mock_fetch_page)

    result = await crawler.crawl("https://example.com/careers")

    assert result["links_found"] == 1


@pytest.mark.anyio
async def test_crawler_resolves_relative_links(monkeypatch):
    crawler = CompanyCareerPageCrawler()

    html = """
    <html>
        <body>
            <a href="/careers">Internal</a>
            <a href="https://jobs.lever.co/company">Lever</a>
        </body>
    </html>
    """

    async def mock_fetch_page(url):
        return "https://example.com/careers", html

    monkeypatch.setattr(crawler, "_fetch_page", mock_fetch_page)

    result = await crawler.crawl("https://example.com/careers")

    assert result["job_board_urls"] == [
        "https://jobs.lever.co/company"
    ]


@pytest.mark.anyio
async def test_crawler_returns_empty_list_when_no_supported_links(monkeypatch):
    crawler = CompanyCareerPageCrawler()

    html = """
    <html>
        <body>
            <a href="https://example.com/about">About</a>
        </body>
    </html>
    """

    async def mock_fetch_page(url):
        return url, html

    monkeypatch.setattr(crawler, "_fetch_page", mock_fetch_page)

    result = await crawler.crawl("https://example.com/careers")

    assert result["links_found"] == 0
    assert result["job_board_urls"] == []


@pytest.mark.parametrize(
    "url",
    [
        "",
        "not-a-url",
        "ftp://example.com/careers",
        "http://localhost/careers",
        "http://127.0.0.1/careers",
        "http://192.168.1.10/careers",
        "https://user:password@example.com/careers",
    ],
)
def test_crawler_rejects_invalid_or_unsafe_urls(url):
    with pytest.raises(ValueError):
        CompanyCareerPageCrawler._validate_url(url)


def test_crawler_accepts_valid_https_url():
    url = "https://example.com/careers"

    result = CompanyCareerPageCrawler._validate_url(url)

    assert result == url


def test_crawler_rejects_non_global_ip_addresses():
    with pytest.raises(ValueError):
        CompanyCareerPageCrawler._validate_url(
            "http://10.0.0.1/careers"
        )


@pytest.mark.anyio
async def test_crawler_uses_final_url_for_relative_links(monkeypatch):
    crawler = CompanyCareerPageCrawler()

    html = """
    <html>
        <body>
            <a href="https://boards.greenhouse.io/company">
                Careers
            </a>
        </body>
    </html>
    """

    async def mock_fetch_page(url):
        return "https://company.com/careers/", html

    monkeypatch.setattr(crawler, "_fetch_page", mock_fetch_page)

    result = await crawler.crawl("https://company.com")

    assert result["final_url"] == "https://company.com/careers/"
    assert result["links_found"] == 1
