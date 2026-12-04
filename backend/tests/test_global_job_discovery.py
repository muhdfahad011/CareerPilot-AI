
from datetime import datetime

import pytest
from sqlalchemy import event
from sqlalchemy.exc import OperationalError

from backend.app.models import Company, CompanyBoard
from backend.app.services import global_job_discovery


def create_company_with_board(
    db_session,
    name="Test Company",
    provider="greenhouse",
    board_identifier="test-board",
    is_active=True,
    discovery_status="verified",
):
    company = Company(
        name=name,
        is_active=is_active,
    )
    db_session.add(company)
    db_session.flush()

    board = CompanyBoard(
        company_id=company.id,
        provider=provider,
        board_identifier=board_identifier,
        discovery_status=discovery_status,
    )
    db_session.add(board)
    db_session.commit()

    return company, board


class FakeAdapter:
    def __init__(self, jobs=None, error=None):
        self.jobs = jobs or []
        self.error = error

    async def fetch_jobs(self, board_identifier):
        if self.error:
            raise self.error

        return self.jobs


@pytest.mark.anyio
async def test_global_discovery_saves_jobs_and_counts_duplicates(
    db_session,
    monkeypatch,
):
    company, board = create_company_with_board(db_session)

    monkeypatch.setattr(
        global_job_discovery,
        "GreenhouseAdapter",
        lambda: FakeAdapter(
            jobs=[
                {"id": "job-1"},
                {"id": "job-2"},
            ]
        ),
    )

    def fake_save_provider_job(db, raw_job, provider, company_name):
        return object(), raw_job["id"] == "job-1"

    monkeypatch.setattr(
        global_job_discovery,
        "save_provider_job",
        fake_save_provider_job,
    )

    result = await global_job_discovery.discover_all_jobs(db_session)

    assert result.status == "success"
    assert result.companies_checked == 1
    assert result.boards_checked == 1
    assert result.boards_succeeded == 1
    assert result.boards_failed == 0
    assert result.jobs_fetched == 2
    assert result.jobs_created == 1
    assert result.jobs_duplicated == 1
    assert result.jobs_failed == 0

    assert result.results[0].status == "success"
    assert result.results[0].company_name == company.name
    assert result.results[0].board_id == board.id

    db_session.refresh(board)
    assert board.last_checked_at is not None
    assert isinstance(board.last_checked_at, datetime)


@pytest.mark.anyio
async def test_global_discovery_dispatches_to_lever_adapter(
    db_session,
    monkeypatch,
):
    _, board = create_company_with_board(
        db_session,
        provider="lever",
        board_identifier="lever-test-board",
    )

    adapter_called = False
    received_identifier = None
    saved_provider = None

    class LeverFakeAdapter:
        async def fetch_jobs(self, board_identifier):
            nonlocal adapter_called, received_identifier

            adapter_called = True
            received_identifier = board_identifier

            return [{"id": "lever-job-1"}]

    def fake_save_provider_job(db, raw_job, provider, company_name):
        nonlocal saved_provider
        saved_provider = provider
        return object(), True

    monkeypatch.setattr(
        global_job_discovery,
        "LeverAdapter",
        LeverFakeAdapter,
    )

    monkeypatch.setattr(
        global_job_discovery,
        "save_provider_job",
        fake_save_provider_job,
    )

    result = await global_job_discovery.discover_all_jobs(db_session)

    assert adapter_called is True
    assert received_identifier == "lever-test-board"
    assert saved_provider == "lever"

    assert result.status == "success"
    assert result.boards_checked == 1
    assert result.boards_succeeded == 1
    assert result.jobs_fetched == 1
    assert result.jobs_created == 1
    assert result.jobs_failed == 0

    assert result.results[0].board_id == board.id
    assert result.results[0].provider == "lever"


@pytest.mark.anyio
async def test_global_discovery_skips_inactive_and_unverified_boards(
    db_session,
    monkeypatch,
):
    create_company_with_board(
        db_session,
        name="Inactive Company",
        board_identifier="inactive-board",
        is_active=False,
    )

    create_company_with_board(
        db_session,
        name="Unverified Company",
        board_identifier="unverified-board",
        discovery_status="pending",
    )

    monkeypatch.setattr(
        global_job_discovery,
        "GreenhouseAdapter",
        lambda: FakeAdapter(jobs=[]),
    )

    result = await global_job_discovery.discover_all_jobs(db_session)

    assert result.status == "no_verified_boards"
    assert result.companies_checked == 0
    assert result.boards_checked == 0
    assert result.results == []


@pytest.mark.anyio
async def test_global_discovery_continues_after_board_failure(
    db_session,
    monkeypatch,
):
    create_company_with_board(
        db_session,
        name="Failing Company",
        board_identifier="failing-board",
    )

    create_company_with_board(
        db_session,
        name="Working Company",
        board_identifier="working-board",
    )

    class SelectiveAdapter:
        async def fetch_jobs(self, board_identifier):
            if board_identifier == "failing-board":
                raise RuntimeError("Provider unavailable")

            return [{"id": "working-job"}]

    monkeypatch.setattr(
        global_job_discovery,
        "GreenhouseAdapter",
        SelectiveAdapter,
    )

    monkeypatch.setattr(
        global_job_discovery,
        "save_provider_job",
        lambda **kwargs: (object(), True),
    )

    result = await global_job_discovery.discover_all_jobs(db_session)

    assert result.status == "partial"
    assert result.boards_checked == 2
    assert result.boards_failed == 1
    assert result.boards_succeeded == 1
    assert result.jobs_created == 1

    failed_results = [
        item for item in result.results
        if item.status == "failed"
    ]

    assert len(failed_results) == 1
    assert failed_results[0].error == (
        "Could not retrieve or process jobs from this board."
    )
    assert "Provider unavailable" not in failed_results[0].error


@pytest.mark.anyio
async def test_global_discovery_continues_after_individual_job_failure(
    db_session,
    monkeypatch,
):
    create_company_with_board(db_session)

    monkeypatch.setattr(
        global_job_discovery,
        "GreenhouseAdapter",
        lambda: FakeAdapter(
            jobs=[
                {"id": "bad-job"},
                {"id": "good-job"},
            ]
        ),
    )

    def fake_save_provider_job(db, raw_job, provider, company_name):
        if raw_job["id"] == "bad-job":
            raise ValueError("Invalid job record")

        return object(), True

    monkeypatch.setattr(
        global_job_discovery,
        "save_provider_job",
        fake_save_provider_job,
    )

    result = await global_job_discovery.discover_all_jobs(db_session)

    assert result.status == "partial"
    assert result.boards_succeeded == 1
    assert result.boards_failed == 0
    assert result.jobs_fetched == 2
    assert result.jobs_created == 1
    assert result.jobs_failed == 1

    assert result.results[0].status == "partial"
    assert result.results[0].failed_count == 1


@pytest.mark.anyio
async def test_global_discovery_returns_empty_status_without_boards(
    db_session,
):
    result = await global_job_discovery.discover_all_jobs(db_session)

    assert result.status == "no_verified_boards"
    assert result.companies_checked == 0
    assert result.boards_checked == 0
    assert result.jobs_fetched == 0
    assert result.jobs_created == 0
    assert result.results == []


@pytest.mark.anyio
async def test_global_discovery_handles_timestamp_update_failure(
    db_session,
    monkeypatch,
):
    from backend.app.models import Job

    _, board = create_company_with_board(
        db_session,
        name="Timestamp Failure Company",
        board_identifier="timestamp-failure",
    )

    source_url = "https://example.com/jobs/timestamp-failure-123"

    raw_job = {
        "id": 123,
        "title": "Machine Learning Engineer",
        "location": {"name": "Berlin, Germany"},
        "departments": [{"name": "AI Research"}],
        "content": "<p>Build production ML systems.</p>",
        "absolute_url": source_url,
        "updated_at": "2026-12-01T10:00:00Z",
    }

    monkeypatch.setattr(
        global_job_discovery,
        "GreenhouseAdapter",
        lambda: FakeAdapter(jobs=[raw_job]),
    )

    engine = db_session.get_bind()

    def fail_timestamp_update(
        connection,
        cursor,
        statement,
        parameters,
        context,
        executemany,
    ):
        normalized_statement = statement.lower().replace('"', "")

        if (
            "update company_boards" in normalized_statement
            and "last_checked_at" in normalized_statement
        ):
            raise OperationalError(
                statement,
                parameters,
                Exception("Simulated timestamp update failure"),
            )

    event.listen(
        engine,
        "before_cursor_execute",
        fail_timestamp_update,
    )

    try:
        result = await global_job_discovery.discover_all_jobs(db_session)
    finally:
        event.remove(
            engine,
            "before_cursor_execute",
            fail_timestamp_update,
        )

    saved_job = (
        db_session.query(Job)
        .filter(Job.source_url == source_url)
        .one_or_none()
    )

    assert result.status == "failed"
    assert result.boards_checked == 1
    assert result.boards_failed == 1
    assert result.boards_succeeded == 0

    assert result.jobs_fetched == 1
    assert result.jobs_created == 1
    assert result.jobs_duplicated == 0
    assert result.jobs_failed == 0

    assert result.results[0].status == "failed"
    assert result.results[0].error == (
        "Discovery results could not be fully recorded."
    )

    assert saved_job is not None
    assert saved_job.title == "Machine Learning Engineer"
    assert saved_job.country == "Germany"

    db_session.refresh(board)
    assert board.last_checked_at is None


@pytest.mark.anyio
async def test_global_discovery_persists_jobs_using_real_save_service(
    db_session,
    monkeypatch,
):
    from backend.app.models import Job

    company, board = create_company_with_board(
        db_session,
        name="Persistence Test Company",
        board_identifier="persistence-test",
    )

    source_url = "https://example.com/jobs/persistence-test-123"

    raw_job = {
        "id": 123,
        "title": "Machine Learning Engineer",
        "location": {"name": "Berlin, Germany"},
        "departments": [{"name": "AI Research"}],
        "content": "<p>Build production ML systems.</p>",
        "absolute_url": source_url,
        "updated_at": "2026-12-01T10:00:00Z",
    }

    monkeypatch.setattr(
        global_job_discovery,
        "GreenhouseAdapter",
        lambda: FakeAdapter(jobs=[raw_job]),
    )

    result = await global_job_discovery.discover_all_jobs(db_session)

    saved_jobs = (
        db_session.query(Job)
        .filter(Job.source_url == source_url)
        .all()
    )

    assert result.status == "success"
    assert result.companies_checked == 1
    assert result.boards_checked == 1
    assert result.jobs_fetched == 1
    assert result.jobs_created == 1
    assert result.jobs_duplicated == 0
    assert result.jobs_failed == 0

    assert len(saved_jobs) == 1

    saved_job = saved_jobs[0]

    assert saved_job.external_id == "123"
    assert saved_job.title == "Machine Learning Engineer"
    assert saved_job.company == company.name
    assert saved_job.country == "Germany"
    assert saved_job.department == "AI Research"
    assert saved_job.description == "Build production ML systems."
    assert saved_job.source == "greenhouse"
    assert saved_job.source_data["id"] == 123
    assert saved_job.status == "discovered"

    db_session.refresh(board)
    assert board.last_checked_at is not None
