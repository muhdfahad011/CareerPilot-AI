
import re
from typing import Any

import httpx
import pycountry

from backend.app.services.company_sources.base import (
    CompanySourceAdapter,
)


class GLEIFCompanyAdapter(CompanySourceAdapter):
    """Discover legal entities through the public GLEIF API."""

    SEARCH_ENDPOINT = "https://api.gleif.org/api/v1/lei-records"
    MAX_RESULTS = 50
    TIMEOUT = 30.0

    @property
    def source_name(self) -> str:
        return "gleif"

    async def search_companies(
        self,
        query: str,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Search GLEIF for legal entities and normalize the results."""

        if not isinstance(query, str) or not query.strip():
            raise ValueError("A non-empty search query is required.")

        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or not 1 <= limit <= self.MAX_RESULTS
        ):
            raise ValueError("The result limit must be between 1 and 50.")

        params = {
            "filter[entity.legalName]": query.strip(),
            "page[size]": limit,
        }

        async with httpx.AsyncClient(
            timeout=self.TIMEOUT,
            follow_redirects=True,
        ) as client:
            response = await client.get(
                self.SEARCH_ENDPOINT,
                params=params,
            )
            response.raise_for_status()
            payload = response.json()

        if not isinstance(payload, dict):
            raise ValueError("Unexpected GLEIF API response.")

        records = payload.get("data")

        if not isinstance(records, list):
            raise ValueError(
                "GLEIF response does not contain valid company records."
            )

        companies = []
        seen_leis = set()

        for record in records:
            if not isinstance(record, dict):
                continue

            company = self._normalize_record(record)

            if company is None:
                continue

            lei = company["external_id"]

            if lei in seen_leis:
                continue

            seen_leis.add(lei)
            companies.append(company)

        return companies

    @staticmethod
    def _normalize_record(
        record: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Convert a GLEIF record into CareerPilot's company format."""

        lei = record.get("id")

        if not isinstance(lei, str):
            return None

        lei = lei.strip().upper()

        if not re.fullmatch(r"[A-Z0-9]{20}", lei):
            return None

        attributes = record.get("attributes")

        if not isinstance(attributes, dict):
            return None

        entity = attributes.get("entity")

        if not isinstance(entity, dict):
            return None

        legal_name = entity.get("legalName")

        if not isinstance(legal_name, dict):
            return None

        name = legal_name.get("name")

        if not isinstance(name, str) or not name.strip():
            return None

        address = entity.get("headquartersAddress")

        if not isinstance(address, dict):
            address = {}

        country_code = address.get("country")
        country_name = None

        if country_code is not None:
            if not isinstance(country_code, str):
                return None

            country = pycountry.countries.get(
                alpha_2=country_code.upper()
            )

            if country is None:
                return None

            country_name = country.name

        registration = attributes.get("registration")

        if not isinstance(registration, dict):
            registration = {}

        entity_status = entity.get("status")
        registration_status = registration.get("status")

        return {
            "name": name.strip(),
            "website_url": None,
            "headquarters_country": country_name,
            "external_id": lei,
            "source": "gleif",
            "entity_status": (
                entity_status
                if isinstance(entity_status, str)
                else None
            ),
            "registration_status": (
                registration_status
                if isinstance(registration_status, str)
                else None
            ),
        }
