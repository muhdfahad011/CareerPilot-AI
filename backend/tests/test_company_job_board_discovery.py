
import httpx
import pytest

from backend.app.models import Company, CompanyBoard
from backend.app.services.company_job_board_discovery import (
    CompanyJobBoardDiscoveryService,
)


@pytest.fixture
def anyio_backend():
    return "asyncio"


def create_company(db_session, **overrides):
    fields = {
        "name": "Example Company",
        "website_url": "https://example.com",
        "careers_url": "https://example.com/careers",
        "headquarters_country": "United States",
        "is_active": True,
    }

    fields.update(overrides)

    company = Company(**fields)
    db_session.add(company)
    db_session.commit()
    db_session.refresh(company)

    return company


def configure_service(
    service,
    job_board_urls=None,
    identified_boards=None,
    verification_results=None,
    final_url=None,
):
    job_board_urls = job_board_urls or []
    identified_boards = identified_boards or []
    verification_results = verification_results or {}

    class FakeCrawler:
        async def crawl(self, careers_url):
            return {
                "careers_url": careers_url,
                "final_url": final_url or careers_url,
                "links_found": len(job_board_urls),
                "job_board_urls": job_board_urls,
            }

    class FakeIdentifier:
        def identify_boards(self, urls):
            return identified_boards

    class FakeVerifier:
        async def verify_board(self, provider, board_identifier):
            result = verification_results.get(
                (provider, board_identifier)
            )

            if isinstance(result, Exception):
                raise result

            return result

    service.crawler = FakeCrawler()
    service.identifier = FakeIdentifier()
    service.verifier = FakeVerifier()


@pytest.mark.anyio
async def test_discovery_registers_verified_boards(db_session):
    company = create_company(db_session)

    service = CompanyJobBoardDiscoveryService()

    configure_service(
        service,
        job_board_urls=[
            "https://boards.greenhouse.io/example",
            "https://jobs.lever.co/example",
        ],
        identified_boards=[
            {
                "provider": "greenhouse",
                "board_identifier": "example",
                "board_url": "https://boards.greenhouse.io/example",
            },
            {
                "provider": "lever",
                "board_identifier": "example",
                "board_url": "https://jobs.lever.co/example",
            },
        ],
        verification_results={
            ("greenhouse", "example"): {
                "verified": True,
                "provider": "greenhouse",
                "board_identifier": "example",
                "job_count": 10,
                "reason": "API responded successfully.",
            },
            ("lever", "example"): {
                "verified": True,
                "provider": "lever",
                "board_identifier": "example",
                "job_count": 5,
                "reason": "API responded successfully.",
            },
        },
    )

    result = await service.discover_and_register(
        db_session,
        company,
    )

    boards = (
        db_session.query(CompanyBoard)
        .filter(CompanyBoard.company_id == company.id)
        .all()
    )

    assert result["identified_count"] == 2
    assert result["registered_count"] == 2
    assert result["duplicate_count"] == 0
    assert result["rejected_count"] == 0
    assert len(boards) == 2
    assert result["careers_page_discovered"] is False


@pytest.mark.anyio
async def test_discovery_skips_already_registered_board(db_session):
    company = create_company(db_session)

    existing_board = CompanyBoard(
        company_id=company.id,
        provider="greenhouse",
        board_identifier="example",
        board_url="https://boards.greenhouse.io/example",
        discovery_status="verified",
    )

    db_session.add(existing_board)
    db_session.commit()

    service = CompanyJobBoardDiscoveryService()

    configure_service(
        service,
        job_board_urls=[
            "https://boards.greenhouse.io/example",
        ],
        identified_boards=[
            {
                "provider": "greenhouse",
                "board_identifier": "example",
                "board_url": "https://boards.greenhouse.io/example",
            },
        ],
        verification_results={
            ("greenhouse", "example"): {
                "verified": True,
                "provider": "greenhouse",
                "board_identifier": "example",
                "job_count": 10,
                "reason": "API responded successfully.",
            },
        },
    )

    result = await service.discover_and_register(
        db_session,
        company,
    )

    assert result["registered_count"] == 0
    assert result["duplicate_count"] == 1

    board_count = (
        db_session.query(CompanyBoard)
        .filter(CompanyBoard.company_id == company.id)
        .count()
    )

    assert board_count == 1


@pytest.mark.anyio
async def test_discovery_rejects_unverified_board(db_session):
    company = create_company(db_session)

    service = CompanyJobBoardDiscoveryService()

    configure_service(
        service,
        job_board_urls=[
            "https://boards.greenhouse.io/missing",
        ],
        identified_boards=[
            {
                "provider": "greenhouse",
                "board_identifier": "missing",
                "board_url": "https://boards.greenhouse.io/missing",
            },
        ],
        verification_results={
            ("greenhouse", "missing"): {
                "verified": False,
                "provider": "greenhouse",
                "board_identifier": "missing",
                "job_count": 0,
                "reason": "Board not found.",
            },
        },
    )

    result = await service.discover_and_register(
        db_session,
        company,
    )

    assert result["registered_count"] == 0
    assert result["rejected_count"] == 1

    assert (
        db_session.query(CompanyBoard)
        .filter(CompanyBoard.company_id == company.id)
        .count()
        == 0
    )


@pytest.mark.anyio
async def test_discovery_handles_verification_exception(db_session):
    company = create_company(db_session)

    service = CompanyJobBoardDiscoveryService()

    request = httpx.Request(
        "GET",
        "https://example.com/jobs",
    )

    configure_service(
        service,
        job_board_urls=[
            "https://jobs.lever.co/example",
        ],
        identified_boards=[
            {
                "provider": "lever",
                "board_identifier": "example",
                "board_url": "https://jobs.lever.co/example",
            },
        ],
        verification_results={
            ("lever", "example"): httpx.ConnectError(
                "Connection failed",
                request=request,
            ),
        },
    )

    result = await service.discover_and_register(
        db_session,
        company,
    )

    assert result["registered_count"] == 0
    assert result["rejected_count"] == 1
    assert result["boards"][0]["verified"] is False


@pytest.mark.anyio
async def test_discovery_rejects_inactive_company(db_session):
    company = create_company(
        db_session,
        is_active=False,
    )

    service = CompanyJobBoardDiscoveryService()

    with pytest.raises(ValueError, match="inactive company"):
        await service.discover_and_register(
            db_session,
            company,
        )


@pytest.mark.anyio
async def test_discovery_automatically_discovers_careers_url(db_session):
    company = create_company(
        db_session,
        careers_url=None,
    )

    service = CompanyJobBoardDiscoveryService()

    class FakeCareersDiscovery:
        async def discover_careers_page(self, official_website_url):
            assert official_website_url == "https://example.com"

            return {
                "found": True,
                "careers_url": "https://example.com/careers",
                "links_found": 1,
                "job_board_urls": [
                    "https://boards.greenhouse.io/example"
                ],
            }

    service.careers_discovery = FakeCareersDiscovery()

    configure_service(
        service,
        identified_boards=[
            {
                "provider": "greenhouse",
                "board_identifier": "example",
                "board_url": "https://boards.greenhouse.io/example",
            },
        ],
        verification_results={
            ("greenhouse", "example"): {
                "verified": True,
                "provider": "greenhouse",
                "board_identifier": "example",
                "job_count": 10,
                "reason": "API responded successfully.",
            },
        },
    )

    result = await service.discover_and_register(
        db_session,
        company,
    )

    db_session.refresh(company)

    assert result["careers_page_discovered"] is True
    assert result["careers_url"] == "https://example.com/careers"
    assert result["registered_count"] == 1
    assert company.careers_url == "https://example.com/careers"

    assert (
        db_session.query(CompanyBoard)
        .filter(CompanyBoard.company_id == company.id)
        .count()
        == 1
    )


@pytest.mark.anyio
async def test_discovery_handles_careers_page_not_found(db_session):
    company = create_company(
        db_session,
        careers_url=None,
    )

    service = CompanyJobBoardDiscoveryService()

    class FakeCareersDiscovery:
        async def discover_careers_page(self, official_website_url):
            return {
                "found": False,
                "careers_url": None,
                "links_found": 0,
                "job_board_urls": [],
            }

    service.careers_discovery = FakeCareersDiscovery()

    with pytest.raises(
        ValueError,
        match="Could not automatically discover",
    ):
        await service.discover_and_register(
            db_session,
            company,
        )

    db_session.refresh(company)

    assert company.careers_url is None


@pytest.mark.anyio
async def test_discovery_rejects_external_discovered_careers_url(
    db_session,
):
    company = create_company(
        db_session,
        careers_url=None,
    )

    service = CompanyJobBoardDiscoveryService()

    class FakeCareersDiscovery:
        async def discover_careers_page(self, official_website_url):
            return {
                "found": True,
                "careers_url": "https://external.example.org/careers",
                "links_found": 0,
                "job_board_urls": [],
            }

    service.careers_discovery = FakeCareersDiscovery()

    with pytest.raises(
        ValueError,
        match="official website domain",
    ):
        await service.discover_and_register(
            db_session,
            company,
        )

    db_session.refresh(company)

    assert company.careers_url is None


@pytest.mark.anyio
async def test_discovery_rejects_missing_company(db_session):
    service = CompanyJobBoardDiscoveryService()

    with pytest.raises(ValueError, match="valid company"):
        await service.discover_and_register(
            db_session,
            None,
        )


@pytest.mark.anyio
async def test_discovery_returns_zero_when_no_boards_found(db_session):
    company = create_company(db_session)

    service = CompanyJobBoardDiscoveryService()

    configure_service(service)

    result = await service.discover_and_register(
        db_session,
        company,
    )

    assert result["identified_count"] == 0
    assert result["registered_count"] == 0
    assert result["duplicate_count"] == 0
    assert result["rejected_count"] == 0
    assert result["boards"] == []


@pytest.mark.anyio
async def test_discovery_rejects_careers_url_on_another_domain(db_session):
    company = create_company(
        db_session,
        careers_url="https://unrelated.example.org/careers",
    )

    service = CompanyJobBoardDiscoveryService()

    with pytest.raises(ValueError, match="official website domain"):
        await service.discover_and_register(
            db_session,
            company,
        )


@pytest.mark.anyio
async def test_discovery_rejects_redirect_outside_official_domain(db_session):
    company = create_company(db_session)

    service = CompanyJobBoardDiscoveryService()

    configure_service(
        service,
        final_url="https://unrelated.example.org/careers",
    )

    with pytest.raises(ValueError, match="redirected outside"):
        await service.discover_and_register(
            db_session,
            company,
        )


@pytest.mark.anyio
async def test_discovery_requires_official_website_url(db_session):
    company = create_company(
        db_session,
        website_url=None,
    )

    service = CompanyJobBoardDiscoveryService()

    with pytest.raises(ValueError, match="official website URL"):
        await service.discover_and_register(
            db_session,
            company,
        )


@pytest.mark.anyio
async def test_discovery_rejects_similar_but_unrelated_domain(db_session):
    company = create_company(
        db_session,
        website_url="https://example.com",
        careers_url="https://example.com.evil.org/careers",
    )

    service = CompanyJobBoardDiscoveryService()

    with pytest.raises(ValueError, match="official website domain"):
        await service.discover_and_register(
            db_session,
            company,
        )


@pytest.mark.anyio
async def test_discovery_rejects_board_already_owned_by_another_company(
    db_session,
):
    company = create_company(db_session)

    another_company = create_company(
        db_session,
        name="Another Company",
        website_url="https://another.example",
        careers_url="https://another.example/careers",
    )

    existing_board = CompanyBoard(
        company_id=another_company.id,
        provider="greenhouse",
        board_identifier="example",
        board_url="https://boards.greenhouse.io/example",
        discovery_status="verified",
    )

    db_session.add(existing_board)
    db_session.commit()

    service = CompanyJobBoardDiscoveryService()

    configure_service(
        service,
        job_board_urls=[
            "https://boards.greenhouse.io/example",
        ],
        identified_boards=[
            {
                "provider": "greenhouse",
                "board_identifier": "example",
                "board_url": "https://boards.greenhouse.io/example",
            },
        ],
        verification_results={
            ("greenhouse", "example"): {
                "verified": True,
                "provider": "greenhouse",
                "board_identifier": "example",
                "job_count": 10,
                "reason": "API responded successfully.",
            },
        },
    )

    result = await service.discover_and_register(
        db_session,
        company,
    )

    assert result["registered_count"] == 0
    assert result["duplicate_count"] == 1
    assert "another company" in result["boards"][0]["reason"].lower()

    board = (
        db_session.query(CompanyBoard)
        .filter(
            CompanyBoard.provider == "greenhouse",
            CompanyBoard.board_identifier == "example",
        )
        .one()
    )

    assert board.company_id == another_company.id
