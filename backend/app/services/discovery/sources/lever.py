import re
from typing import Any

import httpx

from backend.app.services.discovery.sources.base import JobSourceAdapter


class LeverAdapter(JobSourceAdapter):
    """Fetch publicly available jobs from Lever company boards."""

    BASE_URL = "https://api.lever.co/v0/postings"
    PAGE_SIZE = 100
    MAX_PAGES = 100

    def __init__(self, timeout: float = 20.0):
        self.timeout = timeout

    @property
    def source_name(self) -> str:
        return "lever"

    async def fetch_jobs(
        self,
        board_identifier: str,
    ) -> list[dict[str, Any]]:
        """Fetch all published public jobs using pagination."""

        if not re.fullmatch(r"[A-Za-z0-9_-]+", board_identifier):
            raise ValueError("Invalid Lever board identifier.")

        jobs: list[dict[str, Any]] = []
        skip = 0

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for _ in range(self.MAX_PAGES):
                response = await client.get(
                    f"{self.BASE_URL}/{board_identifier}",
                    params={
                        "mode": "json",
                        "skip": skip,
                        "limit": self.PAGE_SIZE,
                    },
                )

                response.raise_for_status()

                data = response.json()

                if not isinstance(data, list):
                    raise ValueError(
                        "Unexpected Lever API response: expected a jobs list."
                    )

                jobs.extend(
                    job for job in data if isinstance(job, dict)
                )

                if len(data) < self.PAGE_SIZE:
                    return jobs

                skip += len(data)

        raise RuntimeError(
            "Lever pagination exceeded the maximum number of pages."
        )