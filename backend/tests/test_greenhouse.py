import asyncio

import httpx
import pytest

from backend.app.services.discovery.sources.greenhouse import GreenhouseAdapter


class FakeAsyncClient:
    """Mock HTTP client for testing without network access."""

    def __init__(self, response=None, **kwargs):
        self.response = response
        self.timeout = kwargs.get("timeout")
        self.request_url = None
        self.request_params = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def get(self, url, params=None):
        self.request_url = url
        self.request_params = params
        return self.response


def test_fetch_jobs_returns_valid_jobs(monkeypatch):
    response = httpx.Response(
        200,
        json={
            "jobs": [
                {"id": 123, "title": "ML Engineer"},
                {"id": 456, "title": "Data Scientist"},
                "invalid-record",
            ]
        },
        request=httpx.Request("GET", "https://example.com"),
    )

    fake_client = FakeAsyncClient(response)

    monkeypatch.setattr(
        "backend.app.services.discovery.sources.greenhouse.httpx.AsyncClient",
        lambda **kwargs: fake_client,
    )

    adapter = GreenhouseAdapter()

    jobs = asyncio.run(adapter.fetch_jobs("stripe"))

    assert len(jobs) == 2
    assert jobs[0]["title"] == "ML Engineer"
    assert jobs[1]["title"] == "Data Scientist"

    assert fake_client.request_url.endswith("/stripe/jobs")
    assert fake_client.request_params == {"content": "true"}


def test_fetch_jobs_rejects_invalid_board_identifier():
    adapter = GreenhouseAdapter()

    with pytest.raises(ValueError, match="Invalid Greenhouse board"):
        asyncio.run(adapter.fetch_jobs("../invalid"))


def test_fetch_jobs_propagates_http_errors(monkeypatch):
    response = httpx.Response(
        500,
        request=httpx.Request(
            "GET",
            "https://boards-api.greenhouse.io/v1/boards/stripe/jobs",
        ),
    )

    fake_client = FakeAsyncClient(response)

    monkeypatch.setattr(
        "backend.app.services.discovery.sources.greenhouse.httpx.AsyncClient",
        lambda **kwargs: fake_client,
    )

    adapter = GreenhouseAdapter()

    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(adapter.fetch_jobs("stripe"))


def test_fetch_jobs_rejects_malformed_response(monkeypatch):
    response = httpx.Response(
        200,
        json={"unexpected": "response"},
        request=httpx.Request("GET", "https://example.com"),
    )

    fake_client = FakeAsyncClient(response)

    monkeypatch.setattr(
        "backend.app.services.discovery.sources.greenhouse.httpx.AsyncClient",
        lambda **kwargs: fake_client,
    )

    adapter = GreenhouseAdapter()

    with pytest.raises(ValueError, match="valid jobs list"):
        asyncio.run(adapter.fetch_jobs("stripe"))