import asyncio

import httpx
import pytest

from backend.app.services.discovery.sources.lever import LeverAdapter


class FakeAsyncClient:
    """Mock HTTP client for testing without network access."""

    def __init__(self, responses=None, **kwargs):
        self.responses = responses or []
        self.timeout = kwargs.get("timeout")
        self.requests = []
        self.response_index = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    async def get(self, url, params=None):
        self.requests.append({
            "url": url,
            "params": params,
        })

        response = self.responses[self.response_index]
        self.response_index += 1

        return response


def test_fetch_jobs_returns_valid_jobs(monkeypatch):
    response = httpx.Response(
        200,
        json=[
            {"id": "123", "text": "ML Engineer"},
            {"id": "456", "text": "Data Scientist"},
            "invalid-record",
        ],
        request=httpx.Request("GET", "https://example.com"),
    )

    fake_client = FakeAsyncClient([response])

    monkeypatch.setattr(
        "backend.app.services.discovery.sources.lever.httpx.AsyncClient",
        lambda **kwargs: fake_client,
    )

    adapter = LeverAdapter()
    jobs = asyncio.run(adapter.fetch_jobs("example"))

    assert len(jobs) == 2
    assert jobs[0]["text"] == "ML Engineer"
    assert jobs[1]["text"] == "Data Scientist"

    assert fake_client.requests[0]["url"].endswith("/example")
    assert fake_client.requests[0]["params"]["mode"] == "json"


def test_fetch_jobs_rejects_invalid_board_identifier():
    adapter = LeverAdapter()

    with pytest.raises(ValueError, match="Invalid Lever board"):
        asyncio.run(adapter.fetch_jobs("../invalid"))


def test_fetch_jobs_propagates_http_errors(monkeypatch):
    response = httpx.Response(
        500,
        request=httpx.Request(
            "GET",
            "https://api.lever.co/v0/postings/example",
        ),
    )

    fake_client = FakeAsyncClient([response])

    monkeypatch.setattr(
        "backend.app.services.discovery.sources.lever.httpx.AsyncClient",
        lambda **kwargs: fake_client,
    )

    adapter = LeverAdapter()

    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(adapter.fetch_jobs("example"))


def test_fetch_jobs_rejects_malformed_response(monkeypatch):
    response = httpx.Response(
        200,
        json={"unexpected": "response"},
        request=httpx.Request("GET", "https://example.com"),
    )

    fake_client = FakeAsyncClient([response])

    monkeypatch.setattr(
        "backend.app.services.discovery.sources.lever.httpx.AsyncClient",
        lambda **kwargs: fake_client,
    )

    adapter = LeverAdapter()

    with pytest.raises(ValueError, match="expected a jobs list"):
        asyncio.run(adapter.fetch_jobs("example"))