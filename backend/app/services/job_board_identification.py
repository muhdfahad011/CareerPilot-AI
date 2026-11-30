
import re
from typing import Any
from urllib.parse import urlparse


class JobBoardIdentificationService:
    """Identify supported job-board providers from careers-page URLs."""

    GREENHOUSE_HOSTS = {
        "boards.greenhouse.io",
        "job-boards.greenhouse.io",
    }

    LEVER_HOSTS = {
        "jobs.lever.co",
    }

    @staticmethod
    def _normalize_url(url: str):
        if not isinstance(url, str) or not url.strip():
            return None

        try:
            parsed = urlparse(url.strip())
        except ValueError:
            return None

        if parsed.scheme not in {"http", "https"}:
            return None

        if not parsed.hostname:
            return None

        if parsed.username or parsed.password:
            return None

        return parsed

    def identify_board(self, url: str) -> dict[str, Any] | None:
        """Identify a supported job board from its URL."""

        parsed = self._normalize_url(url)

        if not parsed:
            return None

        hostname = parsed.hostname.lower()
        path_parts = [
            part for part in parsed.path.split("/") if part
        ]

        if hostname in self.GREENHOUSE_HOSTS:
            if not path_parts:
                return None

            identifier = path_parts[0]

            if not re.fullmatch(r"[A-Za-z0-9_-]+", identifier):
                return None

            return {
                "provider": "greenhouse",
                "board_identifier": identifier,
                "board_url": f"https://{hostname}/{identifier}",
            }

        if hostname in self.LEVER_HOSTS:
            if not path_parts:
                return None

            identifier = path_parts[0]

            if not re.fullmatch(r"[A-Za-z0-9_-]+", identifier):
                return None

            return {
                "provider": "lever",
                "board_identifier": identifier,
                "board_url": f"https://{hostname}/{identifier}",
            }

        return None

    def identify_boards(
        self,
        urls: list[str],
    ) -> list[dict[str, Any]]:
        """Identify unique supported boards from multiple URLs."""

        if not isinstance(urls, list):
            raise ValueError("URLs must be supplied as a list.")

        identified_boards = []
        seen_boards = set()

        for url in urls:
            result = self.identify_board(url)

            if not result:
                continue

            identity = (
                result["provider"],
                result["board_identifier"].lower(),
            )

            if identity in seen_boards:
                continue

            seen_boards.add(identity)
            identified_boards.append(result)

        return identified_boards
