import re
from typing import Any

import httpx

from backend.app.services.discovery.sources.base import JobSourceAdapter


class GreenhouseAdapter(JobSourceAdapter):
    """Fetch publicly available jobs from Greenhouse job boards."""

    BASE_URL = "https://boards-api.greenhouse.io/v1/boards"

    def __init__(self, timeout: float = 20.0):
        self.timeout = timeout

    @property
    def source_name(self) -> str:
        return "greenhouse"

    async def fetch_jobs(
        self,
        board_identifier: str,
    ) -> list[dict[str, Any]]:
        """Fetch published jobs from a Greenhouse company board."""

        if not re.fullmatch(r"[A-Za-z0-9_-]+", board_identifier):
            raise ValueError("Invalid Greenhouse board identifier.")

        url = f"{self.BASE_URL}/{board_identifier}/jobs"

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(
                url,
                params={"content": "true"},
            )

            response.raise_for_status()

            data = response.json()

        if not isinstance(data, dict):
            raise ValueError("Unexpected Greenhouse API response.")

        jobs = data.get("jobs")

        if not isinstance(jobs, list):
            raise ValueError("Greenhouse response does not contain a valid jobs list.")

        return [
            job
            for job in jobs
            if isinstance(job, dict)
        ]