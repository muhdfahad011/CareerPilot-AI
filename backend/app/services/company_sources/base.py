
from abc import ABC, abstractmethod
from typing import Any


class CompanySourceAdapter(ABC):
    """Common interface for all company discovery sources."""

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Return the unique name of this company discovery source."""
        raise NotImplementedError

    @abstractmethod
    async def search_companies(
        self,
        query: str,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """
        Search for companies using a discovery source.

        Args:
            query: Industry, technology, keyword, or other search term.
            limit: Maximum number of company records to return.

        Returns:
            A list of raw company records returned by the source.
        """
        raise NotImplementedError
