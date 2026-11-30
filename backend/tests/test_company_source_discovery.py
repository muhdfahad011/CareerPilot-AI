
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

    # Discovery must not automatically register companies.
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

    # Discovery must not automatically register companies.
    assert client.get("/companies/").json() == []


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
