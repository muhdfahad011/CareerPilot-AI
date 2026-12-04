
import pytest
from pydantic import ValidationError

from backend.app.schemas.global_job_discovery import (
    BoardDiscoveryResult,
    GlobalJobDiscoveryResponse,
)


def make_board_result(**overrides):
    data = {
        "company_id": 1,
        "company_name": "Example Technologies",
        "board_id": 1,
        "provider": "greenhouse",
        "board_identifier": "example",
        "status": "success",
        "fetched_count": 3,
        "created_count": 2,
        "duplicate_count": 1,
        "failed_count": 0,
    }
    data.update(overrides)
    return data


def make_global_response(**overrides):
    data = {
        "status": "success",
        "companies_checked": 1,
        "boards_checked": 1,
        "boards_succeeded": 1,
        "boards_failed": 0,
        "jobs_fetched": 3,
        "jobs_created": 2,
        "jobs_duplicated": 1,
        "jobs_failed": 0,
        "results": [make_board_result()],
    }
    data.update(overrides)
    return data


def test_valid_board_discovery_result():
    result = BoardDiscoveryResult.model_validate(make_board_result())

    assert result.status == "success"
    assert result.fetched_count == 3
    assert result.created_count == 2
    assert result.duplicate_count == 1


def test_pending_board_cannot_contain_job_results():
    with pytest.raises(ValidationError):
        BoardDiscoveryResult.model_validate(
            make_board_result(
                status="pending",
                fetched_count=1,
                created_count=1,
                duplicate_count=0,
            )
        )


def test_board_job_counts_must_equal_fetched_count():
    with pytest.raises(ValidationError):
        BoardDiscoveryResult.model_validate(
            make_board_result(
                fetched_count=3,
                created_count=1,
                duplicate_count=1,
                failed_count=0,
            )
        )


def test_board_counts_cannot_be_negative():
    with pytest.raises(ValidationError):
        BoardDiscoveryResult.model_validate(
            make_board_result(created_count=-1)
        )


def test_unsupported_provider_is_rejected():
    with pytest.raises(ValidationError):
        BoardDiscoveryResult.model_validate(
            make_board_result(provider="unsupported")
        )


def test_valid_global_discovery_response():
    result = GlobalJobDiscoveryResponse.model_validate(
        make_global_response()
    )

    assert result.status == "success"
    assert result.boards_checked == 1
    assert result.jobs_fetched == 3


def test_board_totals_must_match_global_board_count():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(boards_checked=2)
        )


def test_global_job_totals_must_match_fetched_count():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(jobs_fetched=5)
        )


def test_result_count_must_match_checked_boards():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(results=[])
        )


def test_global_counts_cannot_be_negative():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(jobs_created=-1)
        )


def test_unexpected_fields_are_rejected():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(unexpected_field="invalid")
        )


def test_no_verified_boards_response():
    result = GlobalJobDiscoveryResponse.model_validate(
        {
            "status": "no_verified_boards",
            "companies_checked": 0,
            "boards_checked": 0,
            "boards_succeeded": 0,
            "boards_failed": 0,
            "jobs_fetched": 0,
            "jobs_created": 0,
            "jobs_duplicated": 0,
            "jobs_failed": 0,
            "results": [],
        }
    )

    assert result.status == "no_verified_boards"
    assert result.results == []


def test_board_fetched_total_must_match_global_total():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(
                jobs_fetched=4,
                jobs_failed=1,
            )
        )


def test_board_created_total_must_match_global_total():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(
                results=[
                    make_board_result(
                        created_count=1,
                        duplicate_count=2,
                    )
                ]
            )
        )


def test_board_duplicate_total_must_match_global_total():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(
                results=[
                    make_board_result(
                        created_count=2,
                        duplicate_count=0,
                        failed_count=1,
                    )
                ]
            )
        )


def test_board_failed_total_must_match_global_total():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(
                jobs_fetched=4,
                jobs_created=3,
                jobs_duplicated=1,
                jobs_failed=0,
                results=[
                    make_board_result(
                        status="partial",
                        fetched_count=4,
                        created_count=2,
                        duplicate_count=1,
                        failed_count=1,
                    )
                ],
            )
        )


def test_success_status_rejects_failed_boards():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(
                status="success",
                boards_failed=1,
                boards_succeeded=0,
                results=[
                    make_board_result(status="failed")
                ],
            )
        )


def test_success_status_rejects_failed_jobs():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(
                status="success",
                jobs_fetched=4,
                jobs_created=2,
                jobs_duplicated=1,
                jobs_failed=1,
                results=[
                    make_board_result(
                        status="partial",
                        fetched_count=4,
                        created_count=2,
                        duplicate_count=1,
                        failed_count=1,
                    )
                ],
            )
        )


def test_no_verified_boards_rejects_nonzero_counts():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(
                status="no_verified_boards",
            )
        )

def test_success_board_rejects_failed_jobs():
    with pytest.raises(ValidationError):
        BoardDiscoveryResult.model_validate(
            make_board_result(
                status="success",
                fetched_count=3,
                created_count=1,
                duplicate_count=1,
                failed_count=1,
            )
        )


def test_partial_board_requires_failed_jobs():
    with pytest.raises(ValidationError):
        BoardDiscoveryResult.model_validate(
            make_board_result(
                status="partial",
                fetched_count=3,
                created_count=2,
                duplicate_count=1,
                failed_count=0,
            )
        )


def test_completed_global_response_rejects_pending_board():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(
                results=[
                    make_board_result(
                        status="pending",
                        fetched_count=0,
                        created_count=0,
                        duplicate_count=0,
                        failed_count=0,
                    )
                ],
                jobs_fetched=0,
                jobs_created=0,
                jobs_duplicated=0,
                jobs_failed=0,
            )
        )


def test_companies_checked_must_match_distinct_result_companies():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(companies_checked=2)
        )



def test_global_board_status_counts_must_match_results():
    with pytest.raises(ValidationError):
        GlobalJobDiscoveryResponse.model_validate(
            make_global_response(
                boards_succeeded=1,
                boards_failed=0,
                results=[
                    make_board_result(
                        status="failed",
                        fetched_count=0,
                        created_count=0,
                        duplicate_count=0,
                        failed_count=0,
                    )
                ],
                jobs_fetched=0,
                jobs_created=0,
                jobs_duplicated=0,
                jobs_failed=0,
            )
        )
