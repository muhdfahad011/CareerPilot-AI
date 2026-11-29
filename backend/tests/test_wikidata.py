import asyncio

import httpx
import pytest

from backend.app.services.company_sources.wikidata import (
    WikidataCompanyAdapter,
)


def test_wikidata_adapter_has_correct_source_name():
    adapter = WikidataCompanyAdapter()

    assert adapter.source_name == "wikidata"


def test_wikidata_rejects_empty_search_query():
    adapter = WikidataCompanyAdapter()

    with pytest.raises(ValueError, match="non-empty"):
        asyncio.run(adapter.search_companies(""))


def test_wikidata_rejects_whitespace_search_query():
    adapter = WikidataCompanyAdapter()

    with pytest.raises(ValueError, match="non-empty"):
        asyncio.run(adapter.search_companies("   "))


@pytest.mark.parametrize("limit", [0, -1, 51, 101])
def test_wikidata_rejects_invalid_result_limit(limit):
    adapter = WikidataCompanyAdapter()

    with pytest.raises(ValueError, match="between 1 and 50"):
        asyncio.run(
            adapter.search_companies("technology", limit=limit)
        )


def test_wikidata_discovers_companies_using_two_stage_search(
    monkeypatch,
):
    search_response = httpx.Response(
        200,
        json={
            "search": [
                {
                    "id": "Q7624104",
                    "label": "Stripe",
                    "description": "Payment technology company",
                },
                {
                    "id": "invalid-id",
                    "label": "Invalid entity",
                },
            ]
        },
        request=httpx.Request("GET", "https://example.com"),
    )

    details_response = httpx.Response(
        200,
        json={
            "results": {
                "bindings": [
                    {
                        "company": {
                            "type": "uri",
                            "value": "http://www.wikidata.org/entity/Q7624104",
                        },
                        "companyLabel": {
                            "type": "literal",
                            "value": "Stripe",
                        },
                        "website": {
                            "type": "uri",
                            "value": "https://stripe.com/",
                        },
                        "countryLabel": {
                            "type": "literal",
                            "value": "United States",
                        },
                    }
                ]
            }
        },
        request=httpx.Request("GET", "https://example.com"),
    )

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

            if url == WikidataCompanyAdapter.SEARCH_ENDPOINT:
                return search_response

            if url == WikidataCompanyAdapter.SPARQL_ENDPOINT:
                return details_response

            raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        MockAsyncClient,
    )

    adapter = WikidataCompanyAdapter()

    results = asyncio.run(
        adapter.search_companies("Stripe", limit=10)
    )

    assert len(requests) == 2

    assert requests[0][0] == adapter.SEARCH_ENDPOINT
    assert requests[1][0] == adapter.SPARQL_ENDPOINT

    assert len(results) == 1

    assert results[0] == {
        "name": "Stripe",
        "website_url": "https://stripe.com/",
        "headquarters_country": "United States",
        "external_id": "Q7624104",
        "source": "wikidata",
    }

    sparql_query = requests[1][1]["params"]["query"]

    assert "wd:Q7624104" in sparql_query


def test_wikidata_returns_empty_list_when_no_entities_are_found(
    monkeypatch,
):
    search_response = httpx.Response(
        200,
        json={"search": []},
        request=httpx.Request("GET", "https://example.com"),
    )

    requests = []

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def get(self, url, **kwargs):
            requests.append(url)
            return search_response

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        MockAsyncClient,
    )

    adapter = WikidataCompanyAdapter()

    results = asyncio.run(
        adapter.search_companies("unknown company")
    )

    assert results == []
    assert requests == [adapter.SEARCH_ENDPOINT]


def test_wikidata_ignores_invalid_entity_ids(monkeypatch):
    search_response = httpx.Response(
        200,
        json={
            "search": [
                {"id": "invalid-id"},
                {"id": ""},
                {"label": "Missing ID"},
            ]
        },
        request=httpx.Request("GET", "https://example.com"),
    )

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def get(self, url, **kwargs):
            return search_response

    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        MockAsyncClient,
    )

    adapter = WikidataCompanyAdapter()

    results = asyncio.run(
        adapter.search_companies("test company")
    )

    assert results == []