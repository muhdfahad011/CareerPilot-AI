
import asyncio

import httpx
import pytest

from backend.app.services.company_sources.gleif import (
    GLEIFCompanyAdapter,
)


def make_response(data, status_code=200):
    return httpx.Response(
        status_code,
        json=data,
        request=httpx.Request(
            "GET",
            "https://api.gleif.org/api/v1/lei-records",
        ),
    )


def make_lei_record(
    lei="INR2EJN1ERAN0W5ZP974",
    name="MICROSOFT CORPORATION",
    country="US",
    entity_status="ACTIVE",
    registration_status="ISSUED",
):
    return {
        "type": "lei-records",
        "id": lei,
        "attributes": {
            "lei": lei,
            "entity": {
                "legalName": {
                    "name": name,
                    "language": "en",
                },
                "headquartersAddress": {
                    "country": country,
                },
                "status": entity_status,
            },
            "registration": {
                "status": registration_status,
            },
        },
    }


def test_gleif_adapter_has_correct_source_name():
    adapter = GLEIFCompanyAdapter()

    assert adapter.source_name == "gleif"


@pytest.mark.parametrize(
    "query",
    ["", "   ", None],
)
def test_gleif_rejects_empty_search_query(query):
    adapter = GLEIFCompanyAdapter()

    with pytest.raises(ValueError, match="non-empty"):
        asyncio.run(adapter.search_companies(query))


@pytest.mark.parametrize(
    "limit",
    [0, -1, 51, 101, True],
)
def test_gleif_rejects_invalid_result_limit(limit):
    adapter = GLEIFCompanyAdapter()

    with pytest.raises(ValueError, match="between 1 and 50"):
        asyncio.run(
            adapter.search_companies(
                "Microsoft",
                limit=limit,
            )
        )


def test_gleif_discovers_and_normalizes_company_records(monkeypatch):
    response = make_response({
        "data": [
            make_lei_record(),
            make_lei_record(
                lei="967600DJA1Q8K13MZ845",
                name="Microsoft Belgium",
                country="BE",
                entity_status="ACTIVE",
                registration_status="LAPSED",
            ),
        ]
    })

    requests = []

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def get(self, url, **kwargs):
            requests.append((url, kwargs))
            return response

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        MockAsyncClient,
    )

    adapter = GLEIFCompanyAdapter()

    results = asyncio.run(
        adapter.search_companies(
            "Microsoft",
            limit=10,
        )
    )

    assert len(requests) == 1
    assert requests[0][0] == adapter.SEARCH_ENDPOINT

    assert len(results) == 2

    assert results[0] == {
        "name": "MICROSOFT CORPORATION",
        "website_url": None,
        "headquarters_country": "United States",
        "external_id": "INR2EJN1ERAN0W5ZP974",
        "source": "gleif",
        "entity_status": "ACTIVE",
        "registration_status": "ISSUED",
    }

    assert results[1]["name"] == "Microsoft Belgium"
    assert results[1]["headquarters_country"] == "Belgium"
    assert results[1]["entity_status"] == "ACTIVE"
    assert results[1]["registration_status"] == "LAPSED"


def test_gleif_removes_duplicate_lei_records(monkeypatch):
    record = make_lei_record()

    response = make_response({
        "data": [
            record,
            record,
        ]
    })

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def get(self, url, **kwargs):
            return response

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        MockAsyncClient,
    )

    adapter = GLEIFCompanyAdapter()

    results = asyncio.run(
        adapter.search_companies("Microsoft")
    )

    assert len(results) == 1
    assert results[0]["external_id"] == "INR2EJN1ERAN0W5ZP974"


def test_gleif_ignores_malformed_company_records(monkeypatch):
    response = make_response({
        "data": [
            None,
            {},
            {
                "id": "invalid",
                "attributes": {},
            },
            make_lei_record(
                lei="INVALID-LEI",
            ),
            make_lei_record(
                name="",
            ),
            make_lei_record(
                country="INVALID",
            ),
        ]
    })

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def get(self, url, **kwargs):
            return response

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        MockAsyncClient,
    )

    adapter = GLEIFCompanyAdapter()

    results = asyncio.run(
        adapter.search_companies("Microsoft")
    )

    assert results == []


def test_gleif_returns_empty_list_when_no_companies_are_found(
    monkeypatch,
):
    response = make_response({
        "data": [],
    })

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def get(self, url, **kwargs):
            return response

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        MockAsyncClient,
    )

    adapter = GLEIFCompanyAdapter()

    results = asyncio.run(
        adapter.search_companies("Unknown Company")
    )

    assert results == []


def test_gleif_rejects_malformed_api_response(monkeypatch):
    response = make_response({
        "unexpected": [],
    })

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def get(self, url, **kwargs):
            return response

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        MockAsyncClient,
    )

    adapter = GLEIFCompanyAdapter()

    with pytest.raises(ValueError, match="valid company records"):
        asyncio.run(
            adapter.search_companies("Microsoft")
        )


def test_gleif_propagates_http_errors(monkeypatch):
    response = make_response(
        {"errors": []},
        status_code=503,
    )

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def get(self, url, **kwargs):
            return response

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        MockAsyncClient,
    )

    adapter = GLEIFCompanyAdapter()

    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(
            adapter.search_companies("Microsoft")
        )
