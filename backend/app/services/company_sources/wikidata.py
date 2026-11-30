
import re
from typing import Any
from urllib.parse import urlparse

import httpx

from backend.app.services.company_sources.base import (
    CompanySourceAdapter,
)


class WikidataCompanyAdapter(CompanySourceAdapter):
    """Discover potential companies through the public Wikidata database."""

    SEARCH_ENDPOINT = "https://www.wikidata.org/w/api.php"
    SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"

    MAX_RESULTS = 50

    USER_AGENT = (
        "CareerPilotAI/0.1 "
        "(https://github.com/muhdfahad011/CareerPilot-AI)"
    )

    ENTITY_ID_PATTERN = re.compile(r"Q[1-9]\d*")

    def __init__(self, timeout: float = 30.0):
        self.timeout = timeout

    @property
    def source_name(self) -> str:
        return "wikidata"

    @staticmethod
    def _is_valid_website(value: Any) -> bool:
        """Accept only valid-looking HTTP or HTTPS website URLs."""

        if not isinstance(value, str) or not value.strip():
            return False

        parsed = urlparse(value.strip())

        return (
            parsed.scheme in {"http", "https"}
            and bool(parsed.netloc)
        )

    def _extract_entity_id(self, value: Any) -> str | None:
        """Extract a valid Wikidata entity ID from its official URI."""

        if not isinstance(value, str):
            return None

        match = re.fullmatch(
            r"https?://www\.wikidata\.org/entity/(Q[1-9]\d*)",
            value.strip(),
        )

        if not match:
            return None

        return match.group(1)

    async def search_companies(
        self,
        query: str,
        limit: int = 50,
    ) -> list[dict[str, Any]]:

        if not isinstance(query, str) or not query.strip():
            raise ValueError(
                "A non-empty company search query is required."
            )

        if not isinstance(limit, int) or isinstance(limit, bool):
            raise ValueError("The result limit must be an integer.")

        if not 1 <= limit <= self.MAX_RESULTS:
            raise ValueError(
                "The result limit must be between 1 and 50."
            )

        headers = {
            "User-Agent": self.USER_AGENT,
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:

            # Stage 1: Search for potential company entities.
            search_response = await client.get(
                self.SEARCH_ENDPOINT,
                params={
                    "action": "wbsearchentities",
                    "search": query.strip(),
                    "language": "en",
                    "format": "json",
                    "limit": limit,
                },
                headers=headers,
            )

            search_response.raise_for_status()
            search_data = search_response.json()

            if not isinstance(search_data, dict):
                raise ValueError(
                    "Wikidata returned an invalid search response."
                )

            search_results = search_data.get("search", [])

            if not isinstance(search_results, list):
                raise ValueError(
                    "Wikidata returned an invalid search result."
                )

            # Keep only valid, unique Wikidata entity identifiers.
            entity_ids = []
            seen_entity_ids = set()

            for result in search_results:

                if not isinstance(result, dict):
                    continue

                entity_id = result.get("id", "")

                if (
                    isinstance(entity_id, str)
                    and self.ENTITY_ID_PATTERN.fullmatch(entity_id)
                    and entity_id not in seen_entity_ids
                ):
                    entity_ids.append(entity_id)
                    seen_entity_ids.add(entity_id)

            if not entity_ids:
                return []

            # Stage 2: Retrieve structured company information.
            values = " ".join(
                f"wd:{entity_id}" for entity_id in entity_ids
            )

            sparql_query = f"""
            SELECT DISTINCT
                ?company
                ?companyLabel
                ?website
                ?countryLabel
            WHERE {{
                VALUES ?company {{ {values} }}

                ?company wdt:P31/wdt:P279* wd:Q783794 .

                OPTIONAL {{
                    ?company wdt:P856 ?website .
                }}

                OPTIONAL {{
                    ?company wdt:P17 ?country .
                }}

                SERVICE wikibase:label {{
                    bd:serviceParam wikibase:language "en" .
                }}
            }}
            """

            sparql_headers = {
                "Accept": "application/sparql-results+json",
                "User-Agent": self.USER_AGENT,
            }

            details_response = await client.get(
                self.SPARQL_ENDPOINT,
                params={"query": sparql_query},
                headers=sparql_headers,
            )

            details_response.raise_for_status()
            details_data = details_response.json()

        if not isinstance(details_data, dict):
            raise ValueError(
                "Unexpected Wikidata company details response."
            )

        results_data = details_data.get("results")

        if not isinstance(results_data, dict):
            raise ValueError(
                "Wikidata response does not contain valid company records."
            )

        bindings = results_data.get("bindings")

        if not isinstance(bindings, list):
            raise ValueError(
                "Wikidata response does not contain valid company records."
            )

        companies = []
        seen_companies = set()

        for item in bindings:

            if not isinstance(item, dict):
                continue

            company_uri = (
                item.get("company", {}).get("value")
                if isinstance(item.get("company"), dict)
                else None
            )

            company_name = (
                item.get("companyLabel", {}).get("value")
                if isinstance(item.get("companyLabel"), dict)
                else None
            )

            # Validate the official Wikidata entity identifier.
            entity_id = self._extract_entity_id(company_uri)

            if not entity_id:
                continue

            # Reject empty names and fallback identifiers such as Q135288.
            if (
                not isinstance(company_name, str)
                or not company_name.strip()
                or self.ENTITY_ID_PATTERN.fullmatch(company_name.strip())
            ):
                continue

            # Avoid duplicate company records.
            if entity_id in seen_companies:
                continue

            website_value = (
                item.get("website", {}).get("value")
                if isinstance(item.get("website"), dict)
                else None
            )

            country_value = (
                item.get("countryLabel", {}).get("value")
                if isinstance(item.get("countryLabel"), dict)
                else None
            )

            website_url = (
                website_value.strip()
                if self._is_valid_website(website_value)
                else None
            )

            headquarters_country = (
                country_value.strip()
                if isinstance(country_value, str)
                and country_value.strip()
                else None
            )

            companies.append(
                {
                    "name": company_name.strip(),
                    "website_url": website_url,
                    "headquarters_country": headquarters_country,
                    "external_id": entity_id,
                    "source": self.source_name,
                }
            )

            seen_companies.add(entity_id)

            if len(companies) >= limit:
                break

        return companies
