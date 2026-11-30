
import asyncio
import re
import unicodedata
from typing import Any

from backend.app.services.company_sources.gleif import (
    GLEIFCompanyAdapter,
)
from backend.app.services.company_sources.wikidata import (
    WikidataCompanyAdapter,
)


def _company_deduplication_key(
    company: dict[str, Any],
) -> tuple[str, str]:
    """Create a normalized key for identifying duplicate companies."""

    name = company.get("name")

    if not isinstance(name, str) or not name.strip():
        return "", ""

    normalized_name = unicodedata.normalize(
        "NFKC",
        name,
    ).casefold()

    normalized_name = re.sub(
        r"[^\w]+",
        " ",
        normalized_name,
    )

    normalized_name = " ".join(normalized_name.split())

    country = company.get("headquarters_country")

    if not isinstance(country, str):
        country = ""

    normalized_country = country.strip().casefold()

    return normalized_name, normalized_country


def _combine_company_results(
    results: list[list[dict[str, Any]]],
    limit: int,
) -> list[dict[str, Any]]:
    """Combine provider results and remove duplicate companies."""

    combined = []
    seen = set()

    for provider_results in results:
        for company in provider_results:
            if not isinstance(company, dict):
                continue

            key = _company_deduplication_key(company)

            if not key[0]:
                continue

            if key in seen:
                continue

            seen.add(key)
            combined.append(company)

            if len(combined) >= limit:
                return combined

    return combined


async def discover_companies(
    query: str,
    source: str = "wikidata",
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Discover potential companies using supported data sources."""

    adapters = {
        "wikidata": WikidataCompanyAdapter,
        "gleif": GLEIFCompanyAdapter,
    }

    if source == "all":
        wikidata_adapter = WikidataCompanyAdapter()
        gleif_adapter = GLEIFCompanyAdapter()

        wikidata_results, gleif_results = await asyncio.gather(
            wikidata_adapter.search_companies(
                query=query,
                limit=limit,
            ),
            gleif_adapter.search_companies(
                query=query,
                limit=limit,
            ),
        )

        return _combine_company_results(
            [wikidata_results, gleif_results],
            limit=limit,
        )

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
