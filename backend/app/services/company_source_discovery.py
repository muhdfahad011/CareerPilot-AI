from typing import Any

from backend.app.services.company_sources.wikidata import (
    WikidataCompanyAdapter,
)


async def discover_companies(
    query: str,
    source: str = "wikidata",
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Discover potential companies using a supported data source."""

    if source == "wikidata":
        adapter = WikidataCompanyAdapter()

    else:
        raise ValueError(
            f"Unsupported company discovery source: {source}"
        )

    return await adapter.search_companies(
        query=query,
        limit=limit,
    )