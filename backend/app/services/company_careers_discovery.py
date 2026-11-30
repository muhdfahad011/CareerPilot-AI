
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import httpx

from backend.app.services.company_career_page_crawler import (
    CompanyCareerPageCrawler,
)


class CareersPageLinkParser(HTMLParser):
    """Extract links and their visible text from a company homepage."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self._current_href = None
        self._current_text = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            attributes = dict(attrs)
            self._current_href = attributes.get("href")
            self._current_text = []

    def handle_data(self, data):
        if self._current_href is not None:
            self._current_text.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._current_href is not None:
            self.links.append({
                "href": self._current_href.strip(),
                "text": " ".join(self._current_text).strip(),
            })

            self._current_href = None
            self._current_text = []


class CompanyCareersDiscoveryService:
    """Automatically discover a company's official careers page."""

    COMMON_CAREERS_PATHS = [
        "/careers",
        "/career",
        "/jobs",
        "/job",
        "/work-with-us",
        "/join-us",
        "/join-our-team",
        "/about/careers",
        "/company/careers",
        "/people/careers",
        "/careers/jobs",
    ]

    CAREERS_KEYWORDS = {
        "career",
        "careers",
        "jobs",
        "job",
        "employment",
        "opportunities",
        "work with us",
        "join us",
        "join our team",
        "open positions",
        "vacancies",
        "talent",
    }

    def __init__(self, timeout: float = 20.0):
        self.crawler = CompanyCareerPageCrawler(timeout=timeout)

    @staticmethod
    def _get_hostname(url: str) -> str | None:
        """Return a normalized hostname from an HTTP(S) URL."""

        if not isinstance(url, str) or not url.strip():
            return None

        try:
            parsed = urlparse(url.strip())

            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username
                or parsed.password
            ):
                return None

            hostname = parsed.hostname.lower().rstrip(".")

            if hostname.startswith("www."):
                hostname = hostname[4:]

            return hostname or None

        except (TypeError, ValueError):
            return None

    @classmethod
    def _belongs_to_official_domain(
        cls,
        candidate_url: str,
        official_website_url: str,
    ) -> bool:
        """Check that a URL belongs to the official website domain."""

        hostname = cls._get_hostname(candidate_url)
        official_hostname = cls._get_hostname(official_website_url)

        if not hostname or not official_hostname:
            return False

        return (
            hostname == official_hostname
            or hostname.endswith("." + official_hostname)
        )

    @classmethod
    def _contains_careers_keyword(cls, value: str) -> bool:
        """Match careers keywords as complete normalized phrases."""

        if not isinstance(value, str):
            return False

        normalized = re.sub(
            r"[^a-z0-9]+",
            " ",
            value.lower(),
        ).strip()

        padded_value = f" {normalized} "

        return any(
            f" {keyword} " in padded_value
            for keyword in cls.CAREERS_KEYWORDS
        )

    def _extract_candidates(
        self,
        homepage_url: str,
        homepage_html: str,
    ) -> list[str]:
        """Extract and rank potential careers-page links."""

        parser = CareersPageLinkParser()
        parser.feed(homepage_html)
        parser.close()

        candidates = []

        for link in parser.links:
            href = link["href"]

            if not href or href.lower().startswith(
                ("#", "mailto:", "tel:", "javascript:", "data:")
            ):
                continue

            candidate_url = urljoin(homepage_url, href)

            if not self._belongs_to_official_domain(
                candidate_url,
                homepage_url,
            ):
                continue

            try:
                candidate_path = urlparse(candidate_url).path
            except ValueError:
                continue

            score = 0

            if self._contains_careers_keyword(link["text"]):
                score += 2

            if self._contains_careers_keyword(candidate_path):
                score += 3

            if score > 0:
                candidates.append((score, candidate_url))

        candidates.sort(key=lambda item: item[0], reverse=True)

        unique_candidates = []
        seen = set()

        for _, candidate_url in candidates:
            normalized = candidate_url.rstrip("/").lower()

            if normalized not in seen:
                seen.add(normalized)
                unique_candidates.append(candidate_url)

        return unique_candidates

    async def discover_careers_page(
        self,
        official_website_url: str,
    ) -> dict:
        """Find and validate a careers page starting from the official website."""

        if not self._get_hostname(official_website_url):
            raise ValueError("A valid official website URL is required.")

        # Validate the supplied homepage URL before fetching it.
        official_website_url = self.crawler._validate_url(
            official_website_url
        )

        # Fetch the company's homepage.
        homepage_final_url, homepage_html = (
            await self.crawler._fetch_page(official_website_url)
        )

        if not self._belongs_to_official_domain(
            homepage_final_url,
            official_website_url,
        ):
            raise ValueError(
                "The company homepage redirected outside its official domain."
            )

        # Search for careers links on the homepage.
        candidates = self._extract_candidates(
            homepage_final_url,
            homepage_html,
        )

        # Try common paths at the website root.
        parsed_homepage = urlparse(homepage_final_url)
        website_root = f"{parsed_homepage.scheme}://{parsed_homepage.netloc}/"

        for path in self.COMMON_CAREERS_PATHS:
            candidate_url = urljoin(website_root, path.lstrip("/"))

            if candidate_url not in candidates:
                candidates.append(candidate_url)

        checked_candidates = []

        for candidate_url in candidates:
            try:
                result = await self.crawler.crawl(candidate_url)

                final_url = result.get("final_url")

                if not final_url:
                    continue

                if not self._belongs_to_official_domain(
                    final_url,
                    official_website_url,
                ):
                    continue

                path_has_careers_keyword = (
                    self._contains_careers_keyword(
                        urlparse(final_url).path
                    )
                )

                has_supported_job_boards = (
                    result.get("links_found", 0) > 0
                )

                if not path_has_careers_keyword and not has_supported_job_boards:
                    continue

                return {
                    "found": True,
                    "official_website_url": official_website_url,
                    "careers_url": final_url,
                    "links_found": result.get("links_found", 0),
                    "job_board_urls": result.get("job_board_urls", []),
                    "message": (
                        "A potential careers page was found on the "
                        "company's official domain."
                    ),
                }

            except (httpx.HTTPError, ValueError, RuntimeError) as exc:
                checked_candidates.append({
                    "url": candidate_url,
                    "error": type(exc).__name__,
                })
                continue

        return {
            "found": False,
            "official_website_url": official_website_url,
            "careers_url": None,
            "links_found": 0,
            "job_board_urls": [],
            "checked_candidates": len(checked_candidates),
            "message": "No suitable careers page could be verified.",
        }
