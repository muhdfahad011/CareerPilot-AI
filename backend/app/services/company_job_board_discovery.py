
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

import httpx

from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.app.models import Company, CompanyBoard
from backend.app.services.company_career_page_crawler import (
    CompanyCareerPageCrawler,
)
from backend.app.services.company_careers_discovery import (
    CompanyCareersDiscoveryService,
)
from backend.app.services.job_board_identification import (
    JobBoardIdentificationService,
)
from backend.app.services.job_board_verification import (
    JobBoardVerificationService,
)


class CompanyJobBoardDiscoveryService:
    """Discover, verify, and register a company's supported job boards."""

    def __init__(self, timeout: float = 20.0):
        self.crawler = CompanyCareerPageCrawler(timeout=timeout)
        self.careers_discovery = CompanyCareersDiscoveryService(
            timeout=timeout
        )
        self.identifier = JobBoardIdentificationService()
        self.verifier = JobBoardVerificationService(timeout=timeout)

    @staticmethod
    def _get_hostname(url: str | None) -> str | None:
        """Extract a normalized hostname from an HTTP(S) URL."""

        if not isinstance(url, str) or not url.strip():
            return None

        try:
            parsed = urlparse(url.strip())

            if parsed.scheme not in {"http", "https"}:
                return None

            if not parsed.hostname or parsed.username or parsed.password:
                return None

            hostname = parsed.hostname.lower().rstrip(".")

            if hostname.startswith("www."):
                hostname = hostname[4:]

            return hostname or None

        except ValueError:
            return None

    @classmethod
    def _belongs_to_official_domain(
        cls,
        url: str | None,
        official_website_url: str | None,
    ) -> bool:
        """Check whether a URL uses the official website's hostname or subdomain."""

        hostname = cls._get_hostname(url)
        official_hostname = cls._get_hostname(official_website_url)

        if not hostname or not official_hostname:
            return False

        return (
            hostname == official_hostname
            or hostname.endswith("." + official_hostname)
        )

    async def discover_and_register(
        self,
        db: Session,
        company: Company,
    ) -> dict[str, Any]:
        """Discover, verify, and register boards for a company."""

        if not company:
            raise ValueError("A valid company is required.")

        if not company.is_active:
            raise ValueError("Cannot discover boards for an inactive company.")

        if not company.website_url:
            raise ValueError(
                "The company must have an official website URL before discovery."
            )

        careers_page_discovered = False

        # Step 1: Use an existing careers URL if available.
        if company.careers_url:
            if not self._belongs_to_official_domain(
                company.careers_url,
                company.website_url,
            ):
                raise ValueError(
                    "The careers-page URL does not belong to the company's "
                    "official website domain."
                )

            crawl_result = await self.crawler.crawl(
                company.careers_url
            )

            if not self._belongs_to_official_domain(
                crawl_result.get("final_url"),
                company.website_url,
            ):
                raise ValueError(
                    "The careers page redirected outside the company's "
                    "official website domain."
                )

        else:
            # Step 2: Automatically discover the careers page.
            discovery_result = (
                await self.careers_discovery.discover_careers_page(
                    company.website_url
                )
            )

            if not discovery_result.get("found"):
                raise ValueError(
                    "Could not automatically discover a suitable careers page "
                    "on the company's official website."
                )

            discovered_url = discovery_result.get("careers_url")

            # Step 3: Validate the discovered careers URL.
            if not self._belongs_to_official_domain(
                discovered_url,
                company.website_url,
            ):
                raise ValueError(
                    "The discovered careers page does not belong to the "
                    "company's official website domain."
                )

            company.careers_url = discovered_url
            careers_page_discovered = True

            # The careers discovery service has already crawled this page.
            # Reuse its results rather than fetching it again.
            crawl_result = {
                "careers_url": discovered_url,
                "final_url": discovered_url,
                "links_found": discovery_result.get("links_found", 0),
                "job_board_urls": discovery_result.get(
                    "job_board_urls",
                    [],
                ),
            }

        # Step 4: Identify supported job boards.
        identified_boards = self.identifier.identify_boards(
            crawl_result["job_board_urls"]
        )

        registered_count = 0
        duplicate_count = 0
        rejected_count = 0
        board_results = []

        # Step 5: Verify each identified provider board.
        for candidate in identified_boards:
            provider = candidate["provider"]
            identifier = candidate["board_identifier"]
            board_url = candidate["board_url"]

            try:
                verification = await self.verifier.verify_board(
                    provider=provider,
                    board_identifier=identifier,
                )

            except (httpx.HTTPError, ValueError, RuntimeError) as exc:
                rejected_count += 1

                board_results.append({
                    "provider": provider,
                    "board_identifier": identifier,
                    "verified": False,
                    "registered": False,
                    "reason": f"Verification failed: {type(exc).__name__}",
                })

                continue

            if (
                not isinstance(verification, dict)
                or not verification.get("verified")
            ):
                rejected_count += 1

                reason = (
                    verification.get(
                        "reason",
                        "Board verification failed.",
                    )
                    if isinstance(verification, dict)
                    else "Provider returned an invalid verification result."
                )

                board_results.append({
                    "provider": provider,
                    "board_identifier": identifier,
                    "verified": False,
                    "registered": False,
                    "reason": reason,
                })

                continue

            # Step 6: Check for an existing board registration.
            existing_board = (
                db.query(CompanyBoard)
                .filter(
                    CompanyBoard.provider == provider,
                    func.lower(CompanyBoard.board_identifier)
                    == identifier.lower(),
                )
                .first()
            )

            if existing_board:
                duplicate_count += 1

                belongs_to_this_company = (
                    existing_board.company_id == company.id
                )

                board_results.append({
                    "provider": provider,
                    "board_identifier": identifier,
                    "verified": True,
                    "registered": False,
                    "reason": (
                        "This board is already registered to this company."
                        if belongs_to_this_company
                        else "This board is already associated with another "
                        "company. Manual ownership review is required."
                    ),
                })

                continue

            # Step 7: Register only verified boards.
            board = CompanyBoard(
                company_id=company.id,
                provider=provider,
                board_identifier=identifier,
                board_url=board_url,
                discovery_status="verified",
                last_checked_at=datetime.now(timezone.utc),
            )

            db.add(board)
            registered_count += 1

            board_results.append({
                "provider": provider,
                "board_identifier": identifier,
                "verified": True,
                "registered": True,
                "reason": (
                    "The board was linked from a careers page on the "
                    "company's official domain, and its provider API "
                    "responded successfully. This is supporting evidence, "
                    "not conclusive legal proof of ownership."
                ),
            })

        # Step 8: Save the careers URL and board registrations together.
        try:
            db.commit()

        except SQLAlchemyError:
            db.rollback()
            raise

        return {
            "company_id": company.id,
            "company_name": company.name,
            "careers_page_discovered": careers_page_discovered,
            "careers_url": crawl_result["careers_url"],
            "final_url": crawl_result["final_url"],
            "links_found": crawl_result["links_found"],
            "identified_count": len(identified_boards),
            "registered_count": registered_count,
            "duplicate_count": duplicate_count,
            "rejected_count": rejected_count,
            "boards": board_results,
        }
