
import re
from typing import Any

import httpx

from backend.app.services.discovery.sources.greenhouse import (
    GreenhouseAdapter,
)
from backend.app.services.discovery.sources.lever import (
    LeverAdapter,
)


class JobBoardVerificationService:
    """Verify that a detected job board responds through its provider API."""

    SUPPORTED_PROVIDERS = {
        "greenhouse",
        "lever",
    }

    def __init__(self, timeout: float = 20.0):
        self.timeout = timeout

    async def verify_board(
        self,
        provider: str,
        board_identifier: str,
    ) -> dict[str, Any]:

        if provider not in self.SUPPORTED_PROVIDERS:
            raise ValueError("Unsupported job board provider.")

        if (
            not isinstance(board_identifier, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]+", board_identifier)
        ):
            raise ValueError("Invalid job board identifier.")

        if provider == "greenhouse":
            adapter = GreenhouseAdapter(timeout=self.timeout)

        else:
            adapter = LeverAdapter(timeout=self.timeout)

        try:
            jobs = await adapter.fetch_jobs(board_identifier)

        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code

            if status_code in {404, 410}:
                return {
                    "verified": False,
                    "provider": provider,
                    "board_identifier": board_identifier,
                    "job_count": 0,
                    "reason": "Board not found or no longer available.",
                }

            raise

        if not isinstance(jobs, list):
            raise ValueError("Provider returned an invalid jobs response.")

        return {
            "verified": True,
            "provider": provider,
            "board_identifier": board_identifier,
            "job_count": len(jobs),
            "reason": "Provider API returned a valid jobs response.",
        }
