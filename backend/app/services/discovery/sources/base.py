from abc import ABC, abstractmethod
from typing import Any


class JobSourceAdapter(ABC):
    """Common interface implemented by every job discovery source."""

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Return the unique name of this job source."""
        raise NotImplementedError

    @abstractmethod
    async def fetch_jobs(
        self,
        board_identifier: str,
    ) -> list[dict[str, Any]]:
        """
        Fetch raw job records from a specific company job board.

        Args:
            board_identifier: Identifier of the company's job board.

        Returns:
            A list of raw job records returned by the source.
        """
        raise NotImplementedError