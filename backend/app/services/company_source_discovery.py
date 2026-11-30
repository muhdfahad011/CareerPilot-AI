
from typing import Any

from backend.app.services.company_sources.gleif import (
    GLEIFCompanyAdapter,
)
from backend.app.services.company_sources.wikidata import (
    WikidataCompanyAdapter,
)


async def discover_companies(
    query: str,
    source: str = "wikidata",
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Discover potential companies using a supported data source."""

    adapters = {
        "wikidata": WikidataCompanyAdapter,
        "gleif": GLEIFCompanyAdapter,
    }

    adapter_class = adapters.get(source)

    if adapter_class is None:
        raise ValueError(
            f"Unsupported company discovery source: {source}"
        )

    adapter = adapter_class()

    return await adapter.search_companies(
        query=query,
        limit=limit,
    )
