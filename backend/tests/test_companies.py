def test_create_company(client):
    payload = {
        "name": "Example Technologies",
        "website_url": "https://example.com",
        "careers_url": "https://example.com/careers",
        "headquarters_country": "Germany",
    }

    response = client.post("/companies/", json=payload)

    assert response.status_code == 201

    data = response.json()

    assert data["name"] == payload["name"]
    assert data["website_url"].rstrip("/") == payload["website_url"].rstrip("/")
    assert data["careers_url"] == payload["careers_url"]
    assert data["headquarters_country"] == "Germany"
    assert data["is_active"] is True
    assert data["boards"] == []


def test_duplicate_company_is_rejected(client):
    payload = {
        "name": "Duplicate Technologies",
    }

    first_response = client.post("/companies/", json=payload)
    second_response = client.post("/companies/", json=payload)

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_create_company_rejects_missing_name(client):
    response = client.post(
        "/companies/",
        json={"website_url": "https://example.com"},
    )

    assert response.status_code == 422


def test_list_companies(client):
    client.post("/companies/", json={"name": "Company B"})
    client.post("/companies/", json={"name": "Company A"})

    response = client.get("/companies/")

    assert response.status_code == 200

    names = [company["name"] for company in response.json()]

    assert names == ["Company A", "Company B"]


def test_get_company(client):
    create_response = client.post(
        "/companies/",
        json={"name": "Retrieval Test Company"},
    )

    company_id = create_response.json()["id"]

    response = client.get(f"/companies/{company_id}")

    assert response.status_code == 200
    assert response.json()["name"] == "Retrieval Test Company"


def test_get_missing_company(client):
    response = client.get("/companies/9999")

    assert response.status_code == 404


def test_update_company(client):
    create_response = client.post(
        "/companies/",
        json={"name": "Original Company"},
    )

    company_id = create_response.json()["id"]

    response = client.put(
        f"/companies/{company_id}",
        json={
            "name": "Updated Company",
            "headquarters_country": "Netherlands",
            "is_active": False,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["name"] == "Updated Company"
    assert data["headquarters_country"] == "Netherlands"
    assert data["is_active"] is False


def test_update_missing_company(client):
    response = client.put(
        "/companies/9999",
        json={"name": "Updated Company"},
    )

    assert response.status_code == 404


def test_add_company_board(client):
    create_response = client.post(
        "/companies/",
        json={"name": "Board Test Company"},
    )

    company_id = create_response.json()["id"]

    response = client.post(
        f"/companies/{company_id}/boards",
        json={
            "provider": "greenhouse",
            "board_identifier": "example-board",
            "board_url": "https://boards.greenhouse.io/example-board",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["company_id"] == company_id
    assert data["provider"] == "greenhouse"
    assert data["board_identifier"] == "example-board"
    assert data["discovery_status"] == "pending"


def test_duplicate_company_board_is_rejected(client):
    create_response = client.post(
        "/companies/",
        json={"name": "Duplicate Board Company"},
    )

    company_id = create_response.json()["id"]

    payload = {
        "provider": "lever",
        "board_identifier": "duplicate-board",
    }

    first_response = client.post(
        f"/companies/{company_id}/boards",
        json=payload,
    )

    second_response = client.post(
        f"/companies/{company_id}/boards",
        json=payload,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


def test_add_board_to_missing_company(client):
    response = client.post(
        "/companies/9999/boards",
        json={
            "provider": "greenhouse",
            "board_identifier": "example-board",
        },
    )

    assert response.status_code == 404


def test_add_company_board_rejects_unsupported_provider(client):
    create_response = client.post(
        "/companies/",
        json={"name": "Invalid Provider Company"},
    )

    company_id = create_response.json()["id"]

    response = client.post(
        f"/companies/{company_id}/boards",
        json={
            "provider": "unsupported",
            "board_identifier": "example-board",
        },
    )

    assert response.status_code == 422






def test_discover_registered_company_board(client, monkeypatch):
    from backend.app.services.discovery.sources.greenhouse import (
        GreenhouseAdapter,
    )

    async def mock_fetch_jobs(self, board_identifier):
        assert board_identifier == "discovery-test"

        return [
            {
                "id": 12345,
                "title": "Machine Learning Engineer",
                "location": {"name": "Berlin, Germany"},
                "departments": [{"name": "AI Research"}],
                "content": "<p>Build machine learning systems.</p>",
                "absolute_url": "https://example.com/jobs/discovery-12345",
                "updated_at": "2026-11-20T10:00:00Z",
            }
        ]

    monkeypatch.setattr(
        GreenhouseAdapter,
        "fetch_jobs",
        mock_fetch_jobs,
    )

    company_response = client.post(
        "/companies/",
        json={"name": "Discovery Test Company"},
    )

    company_id = company_response.json()["id"]

    board_response = client.post(
        f"/companies/{company_id}/boards",
        json={
            "provider": "greenhouse",
            "board_identifier": "discovery-test",
        },
    )

    board_id = board_response.json()["id"]

    response = client.post(
        f"/companies/{company_id}/boards/{board_id}/discover"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["provider"] == "greenhouse"
    assert data["company_name"] == "Discovery Test Company"
    assert data["fetched_count"] == 1
    assert data["created_count"] == 1
    assert data["duplicate_count"] == 0
    assert data["discovery_status"] == "completed"

    jobs_response = client.get("/jobs/")

    assert len(jobs_response.json()) == 1
    assert jobs_response.json()[0]["title"] == "Machine Learning Engineer"


def test_discover_registered_board_skips_duplicates(
    client,
    monkeypatch,
):
    from backend.app.services.discovery.sources.greenhouse import (
        GreenhouseAdapter,
    )

    async def mock_fetch_jobs(self, board_identifier):
        return [
            {
                "id": 12346,
                "title": "Data Scientist",
                "location": {"name": "Amsterdam, Netherlands"},
                "departments": [{"name": "Data Science"}],
                "content": "<p>Analyse complex datasets.</p>",
                "absolute_url": "https://example.com/jobs/discovery-duplicate",
                "updated_at": "2026-11-20T10:00:00Z",
            }
        ]

    monkeypatch.setattr(
        GreenhouseAdapter,
        "fetch_jobs",
        mock_fetch_jobs,
    )

    company_response = client.post(
        "/companies/",
        json={"name": "Duplicate Discovery Company"},
    )

    company_id = company_response.json()["id"]

    board_response = client.post(
        f"/companies/{company_id}/boards",
        json={
            "provider": "greenhouse",
            "board_identifier": "duplicate-test",
        },
    )

    board_id = board_response.json()["id"]

    url = f"/companies/{company_id}/boards/{board_id}/discover"

    first_response = client.post(url)
    second_response = client.post(url)

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    assert first_response.json()["created_count"] == 1
    assert second_response.json()["created_count"] == 0
    assert second_response.json()["duplicate_count"] == 1


def test_discover_board_rejects_inactive_company(client):
    company_response = client.post(
        "/companies/",
        json={"name": "Inactive Discovery Company"},
    )

    company_id = company_response.json()["id"]

    client.put(
        f"/companies/{company_id}",
        json={"is_active": False},
    )

    board_response = client.post(
        f"/companies/{company_id}/boards",
        json={
            "provider": "greenhouse",
            "board_identifier": "inactive-test",
        },
    )

    board_id = board_response.json()["id"]

    response = client.post(
        f"/companies/{company_id}/boards/{board_id}/discover"
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "Cannot discover jobs for an inactive company."
    )


def test_discover_registered_board_handles_provider_error(
    client,
    monkeypatch,
):
    import httpx

    from backend.app.services.discovery.sources.greenhouse import (
        GreenhouseAdapter,
    )

    async def mock_fetch_jobs(self, board_identifier):
        raise httpx.ConnectError("Provider unavailable")

    monkeypatch.setattr(
        GreenhouseAdapter,
        "fetch_jobs",
        mock_fetch_jobs,
    )

    company_response = client.post(
        "/companies/",
        json={"name": "Provider Error Company"},
    )

    company_id = company_response.json()["id"]

    board_response = client.post(
        f"/companies/{company_id}/boards",
        json={
            "provider": "greenhouse",
            "board_identifier": "error-test",
        },
    )

    board_id = board_response.json()["id"]

    response = client.post(
        f"/companies/{company_id}/boards/{board_id}/discover"
    )

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "Job discovery failed for the registered board."
    )

    company_response = client.get(
        f"/companies/{company_id}"
    )

    board = company_response.json()["boards"][0]

    assert board["discovery_status"] == "failed"
    assert board["last_checked_at"] is not None