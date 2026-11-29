
import re
from typing import Any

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

    def __init__(self, timeout: float = 30.0):
        self.timeout = timeout

    @property
    def source_name(self) -> str:
        return "wikidata"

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

            search_results = search_data.get("search", [])

            if not isinstance(search_results, list):
                raise ValueError(
                    "Wikidata returned an invalid search result."
                )

            # Keep only valid Wikidata entity identifiers.
            entity_ids = []

            for result in search_results:
                entity_id = result.get("id", "")

                if re.fullmatch(r"Q[1-9]\d*", entity_id):
                    entity_ids.append(entity_id)

            if not entity_ids:
                return []

            # Stage 2: Retrieve structured information for those entities.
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

        bindings = details_data.get(
            "results", {}
        ).get("bindings")

        if not isinstance(bindings, list):
            raise ValueError(
                "Wikidata response does not contain valid company records."
            )

        companies = []

        for item in bindings:
            company_uri = item.get(
                "company", {}
            ).get("value")

            company_name = item.get(
                "companyLabel", {}
            ).get("value")

            if not company_uri or not company_name:
                continue

            companies.append(
                {
                    "name": company_name,
                    "website_url": item.get(
                        "website", {}
                    ).get("value"),
                    "headquarters_country": item.get(
                        "countryLabel", {}
                    ).get("value"),
                    "external_id": company_uri.rsplit("/", 1)[-1],
                    "source": self.source_name,
                }
            )

        return companies
