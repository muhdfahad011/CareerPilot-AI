
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


BoardStatus = Literal["pending", "success", "partial", "failed"]

GlobalDiscoveryStatus = Literal[
    "no_verified_boards",
    "success",
    "partial",
    "failed",
]


class BoardDiscoveryResult(BaseModel):
    """Report the discovery outcome for one registered job board."""

    model_config = ConfigDict(extra="forbid")

    company_id: int
    company_name: str
    board_id: int
    provider: Literal["greenhouse", "lever"]
    board_identifier: str

    status: BoardStatus

    fetched_count: int = Field(default=0, ge=0)
    created_count: int = Field(default=0, ge=0)
    duplicate_count: int = Field(default=0, ge=0)
    failed_count: int = Field(default=0, ge=0)

    error: str | None = None

    @model_validator(mode="after")
    def validate_job_counts(self):
        processed = (
            self.created_count
            + self.duplicate_count
            + self.failed_count
        )

        if self.status == "pending":
            if processed != 0 or self.fetched_count != 0:
                raise ValueError(
                    "Pending boards cannot contain job results."
                )
        elif processed != self.fetched_count:
            raise ValueError(
                "Created, duplicated and failed counts must "
                "equal the fetched count."
            )

        if self.status == "success" and self.failed_count > 0:
            raise ValueError(
                "Successful boards cannot contain failed jobs."
            )

        if self.status == "partial" and self.failed_count == 0:
            raise ValueError(
                "Partially successful boards must contain failed jobs."
            )

        return self


class GlobalJobDiscoveryResponse(BaseModel):
    """Summarize a complete global job discovery run."""

    model_config = ConfigDict(extra="forbid")

    status: GlobalDiscoveryStatus

    companies_checked: int = Field(default=0, ge=0)
    boards_checked: int = Field(default=0, ge=0)
    boards_succeeded: int = Field(default=0, ge=0)
    boards_failed: int = Field(default=0, ge=0)

    jobs_fetched: int = Field(default=0, ge=0)
    jobs_created: int = Field(default=0, ge=0)
    jobs_duplicated: int = Field(default=0, ge=0)
    jobs_failed: int = Field(default=0, ge=0)

    results: list[BoardDiscoveryResult] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_discovery_counts(self):
        if self.boards_succeeded + self.boards_failed != self.boards_checked:
            raise ValueError(
                "Successful and failed board counts must equal "
                "the total checked boards."
            )

        if len(self.results) != self.boards_checked:
            raise ValueError(
                "The number of board results must equal "
                "the total checked boards."
            )

        for item in self.results:
            if item.status == "pending":
                raise ValueError(
                    "Completed discovery responses cannot contain pending boards."
                )

            board_processed = (
                item.created_count
                + item.duplicate_count
                + item.failed_count
            )

            if board_processed != item.fetched_count:
                raise ValueError(
                    "Each board's processed job counts must equal "
                    "its fetched count."
                )

            if item.status == "success" and item.failed_count > 0:
                raise ValueError(
                    "Successful boards cannot contain failed jobs."
                )

            if item.status == "partial" and item.failed_count == 0:
                raise ValueError(
                    "Partially successful boards must contain failed jobs."
                )

        # Verify that the global board counters agree with
        # the individual board outcomes.
        actual_succeeded = sum(
            item.status in {"success", "partial"} for item in self.results
        )
        actual_failed = sum(
            item.status == "failed" for item in self.results
        )

        if actual_succeeded != self.boards_succeeded:
            raise ValueError(
                "Successful board count must match individual board results."
            )

        if actual_failed != self.boards_failed:
            raise ValueError(
                "Failed board count must match individual board results."
            )

        distinct_companies = len({
            item.company_id for item in self.results
        })

        if self.companies_checked != distinct_companies:
            raise ValueError(
                "Companies checked must equal the number of distinct "
                "companies represented in the board results."
            )

        if self.boards_checked == 0 and self.companies_checked != 0:
            raise ValueError(
                "Companies cannot be checked when no boards were checked."
            )

        if self.boards_checked > 0 and self.companies_checked == 0:
            raise ValueError(
                "At least one company must be checked when boards are checked."
            )

        processed_jobs = (
            self.jobs_created
            + self.jobs_duplicated
            + self.jobs_failed
        )

        if processed_jobs != self.jobs_fetched:
            raise ValueError(
                "Created, duplicated and failed job counts must "
                "equal the total fetched jobs."
            )

        board_totals = {
            "fetched": sum(item.fetched_count for item in self.results),
            "created": sum(item.created_count for item in self.results),
            "duplicated": sum(item.duplicate_count for item in self.results),
            "failed": sum(item.failed_count for item in self.results),
        }

        if board_totals["fetched"] != self.jobs_fetched:
            raise ValueError(
                "Board fetched counts must equal the global fetched count."
            )

        if board_totals["created"] != self.jobs_created:
            raise ValueError(
                "Board created counts must equal the global created count."
            )

        if board_totals["duplicated"] != self.jobs_duplicated:
            raise ValueError(
                "Board duplicate counts must equal the global duplicate count."
            )

        if board_totals["failed"] != self.jobs_failed:
            raise ValueError(
                "Board failed counts must equal the global failed count."
            )

        if self.boards_checked == 0:
            expected_status = "no_verified_boards"
        elif self.boards_failed == self.boards_checked:
            expected_status = "failed"
        elif self.boards_failed > 0 or self.jobs_failed > 0:
            expected_status = "partial"
        else:
            expected_status = "success"

        if self.status != expected_status:
            raise ValueError(
                f"Discovery status must be '{expected_status}' "
                "based on the reported results."
            )

        return self
