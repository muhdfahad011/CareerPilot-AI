
import httpx
import pytest

from backend.app.services.job_board_verification import (
    JobBoardVerificationService,
)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("provider", "board_identifier"),
    [
        ("greenhouse", "stripe"),
        ("lever", "stripe"),
    ],
)
async def test_verify_board_success(
    monkeypatch,
    provider,
    board_identifier,
):
    async def mock_fetch_jobs(self, identifier):
        assert identifier == board_identifier
        return [{"id": "123"}, {"id": "456"}]

    if provider == "greenhouse":
        from backend.app.services.discovery.sources.greenhouse import (
            GreenhouseAdapter,
        )

        monkeypatch.setattr(
            GreenhouseAdapter,
            "fetch_jobs",
            mock_fetch_jobs,
        )
    else:
        from backend.app.services.discovery.sources.lever import (
            LeverAdapter,
        )

        monkeypatch.setattr(
            LeverAdapter,
            "fetch_jobs",
            mock_fetch_jobs,
        )

    service = JobBoardVerificationService()

    result = await service.verify_board(
        provider,
        board_identifier,
    )

    assert result["verified"] is True
    assert result["provider"] == provider
    assert result["board_identifier"] == board_identifier
    assert result["job_count"] == 2


@pytest.mark.anyio
async def test_verify_board_accepts_empty_job_list(monkeypatch):
    from backend.app.services.discovery.sources.greenhouse import (
        GreenhouseAdapter,
    )

    async def mock_fetch_jobs(self, identifier):
        return []

    monkeypatch.setattr(
        GreenhouseAdapter,
        "fetch_jobs",
        mock_fetch_jobs,
    )

    service = JobBoardVerificationService()

    result = await service.verify_board("greenhouse", "example")

    assert result["verified"] is True
    assert result["job_count"] == 0


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("provider", "adapter_class"),
    [
        ("greenhouse", "greenhouse"),
        ("lever", "lever"),
    ],
)
async def test_verify_board_not_found(
    monkeypatch,
    provider,
    adapter_class,
):
    if adapter_class == "greenhouse":
        from backend.app.services.discovery.sources.greenhouse import (
            GreenhouseAdapter,
        )

        target_adapter = GreenhouseAdapter
    else:
        from backend.app.services.discovery.sources.lever import (
            LeverAdapter,
        )

        target_adapter = LeverAdapter

    async def mock_fetch_jobs(self, identifier):
        request = httpx.Request(
            "GET",
            "https://example.com/jobs",
        )
        response = httpx.Response(404, request=request)

        raise httpx.HTTPStatusError(
            "Not found",
            request=request,
            response=response,
        )

    monkeypatch.setattr(
        target_adapter,
        "fetch_jobs",
        mock_fetch_jobs,
    )

    service = JobBoardVerificationService()

    result = await service.verify_board(
        provider,
        "missing-board",
    )

    assert result["verified"] is False
    assert result["job_count"] == 0
    assert "not found" in result["reason"].lower()


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("provider", "board_identifier"),
    [
        ("unsupported", "example"),
        ("greenhouse", ""),
        ("greenhouse", "../invalid"),
        ("lever", "invalid/path"),
        ("lever", "https://example.com"),
    ],
)
async def test_verify_board_rejects_invalid_input(
    provider,
    board_identifier,
):
    service = JobBoardVerificationService()

    with pytest.raises(ValueError):
        await service.verify_board(
            provider,
            board_identifier,
        )
