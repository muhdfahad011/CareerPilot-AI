
import httpx


def test_discover_companies_successfully(client, monkeypatch):
    async def mock_discover_companies(
        query,
        source="wikidata",
        limit=20,
    ):
        assert query == "Stripe"
        assert source == "wikidata"
        assert limit == 10

        return [
            {
                "name": "Stripe",
                "website_url": "https://stripe.com/",
                "headquarters_country": "United States",
                "external_id": "Q7624104",
                "source": "wikidata",
            }
        ]

    monkeypatch.setattr(
        "backend.app.api.companies.discover_companies",
        mock_discover_companies,
    )

    response = client.post(
        "/companies/discover",
        json={
            "source": "wikidata",
            "query": "Stripe",
            "limit": 10,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["source"] == "wikidata"
    assert data["query"] == "Stripe"
    assert data["results_count"] == 1
    assert data["companies"][0]["name"] == "Stripe"
    assert data["companies"][0]["external_id"] == "Q7624104"

    assert client.get("/companies/").json() == []


def test_discover_gleif_companies_successfully(client, monkeypatch):
    async def mock_discover_companies(
        query,
        source="wikidata",
        limit=20,
    ):
        assert query == "Microsoft"
        assert source == "gleif"
        assert limit == 10

        return [
            {
                "name": "MICROSOFT CORPORATION",
                "website_url": None,
                "headquarters_country": "United States",
                "external_id": "INR2EJN1ERAN0W5ZP974",
                "source": "gleif",
                "entity_status": "ACTIVE",
                "registration_status": "ISSUED",
            }
        ]

    monkeypatch.setattr(
        "backend.app.api.companies.discover_companies",
        mock_discover_companies,
    )

    response = client.post(
        "/companies/discover",
        json={
            "source": "gleif",
            "query": "Microsoft",
            "limit": 10,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["source"] == "gleif"
    assert data["query"] == "Microsoft"
    assert data["results_count"] == 1

    company = data["companies"][0]

    assert company["name"] == "MICROSOFT CORPORATION"
    assert company["external_id"] == "INR2EJN1ERAN0W5ZP974"
    assert company["headquarters_country"] == "United States"
    assert company["entity_status"] == "ACTIVE"
    assert company["registration_status"] == "ISSUED"
    assert company["source"] == "gleif"

    assert client.get("/companies/").json() == []


def test_discover_all_sources_successfully(client, monkeypatch):
    async def mock_discover_companies(
        query,
        source="wikidata",
        limit=20,
    ):
        assert query == "Microsoft"
        assert source == "all"
        assert limit == 20

        return [
            {
                "name": "Microsoft",
                "website_url": "https://www.microsoft.com/",
                "headquarters_country": "United States",
                "external_id": "Q2283",
                "source": "wikidata",
            },
            {
                "name": "MICROSOFT CORPORATION",
                "website_url": None,
                "headquarters_country": "United States",
                "external_id": "INR2EJN1ERAN0W5ZP974",
                "source": "gleif",
                "entity_status": "ACTIVE",
                "registration_status": "ISSUED",
            },
        ]

    monkeypatch.setattr(
        "backend.app.api.companies.discover_companies",
        mock_discover_companies,
    )

    response = client.post(
        "/companies/discover",
        json={
            "source": "all",
            "query": "Microsoft",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["source"] == "all"
    assert data["query"] == "Microsoft"
    assert data["results_count"] == 2
    assert len(data["companies"]) == 2


def test_discover_all_sources_combines_and_deduplicates(
    monkeypatch,
):
    from backend.app.services import company_source_discovery

    class MockWikidataAdapter:
        async def search_companies(self, query, limit=50):
            return [
                {
                    "name": "Microsoft Corporation",
                    "website_url": "https://www.microsoft.com/",
                    "headquarters_country": "United States",
                    "external_id": "Q2283",
                    "source": "wikidata",
                },
                {
                    "name": "Apple Inc.",
                    "website_url": "https://www.apple.com/",
                    "headquarters_country": "United States",
                    "external_id": "Q312",
                    "source": "wikidata",
                },
            ]

    class MockGLEIFAdapter:
        async def search_companies(self, query, limit=50):
            return [
                {
                    "name": "MICROSOFT CORPORATION",
                    "website_url": None,
                    "headquarters_country": "United States",
                    "external_id": "INR2EJN1ERAN0W5ZP974",
                    "source": "gleif",
                    "entity_status": "ACTIVE",
                    "registration_status": "ISSUED",
                },
                {
                    "name": "Amazon.com, Inc.",
                    "website_url": None,
                    "headquarters_country": "United States",
                    "external_id": "54930084UKLVMY22DS16",
                    "source": "gleif",
                    "entity_status": "ACTIVE",
                    "registration_status": "ISSUED",
                },
            ]

    monkeypatch.setattr(
        company_source_discovery,
        "WikidataCompanyAdapter",
        MockWikidataAdapter,
    )

    monkeypatch.setattr(
        company_source_discovery,
        "GLEIFCompanyAdapter",
        MockGLEIFAdapter,
    )

    import asyncio

    results = asyncio.run(
        company_source_discovery.discover_companies(
            query="technology companies",
            source="all",
            limit=20,
        )
    )

    assert len(results) == 3

    names = [company["name"] for company in results]

    assert "Microsoft Corporation" in names
    assert "Apple Inc." in names
    assert "Amazon.com, Inc." in names


def test_discover_companies_returns_empty_results(
    client,
    monkeypatch,
):
    async def mock_discover_companies(
        query,
        source="wikidata",
        limit=20,
    ):
        return []

    monkeypatch.setattr(
        "backend.app.api.companies.discover_companies",
        mock_discover_companies,
    )

    response = client.post(
        "/companies/discover",
        json={
            "query": "Unknown Company",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["results_count"] == 0
    assert data["companies"] == []


def test_discover_companies_rejects_invalid_request(client):
    response = client.post(
        "/companies/discover",
        json={
            "source": "unsupported",
            "query": "",
            "limit": 100,
        },
    )

    assert response.status_code == 422


def test_discover_companies_handles_provider_error(
    client,
    monkeypatch,
):
    async def mock_discover_companies(
        query,
        source="wikidata",
        limit=20,
    ):
        raise httpx.ConnectError("Wikidata unavailable")

    monkeypatch.setattr(
        "backend.app.api.companies.discover_companies",
        mock_discover_companies,
    )

    response = client.post(
        "/companies/discover",
        json={
            "query": "Stripe",
        },
    )

    assert response.status_code == 502

    assert response.json()["detail"] == (
        "Company discovery failed for the selected source."
    )
