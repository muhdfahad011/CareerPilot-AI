
import ipaddress
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import httpx


class CareersLinkParser(HTMLParser):
    """Extract hyperlinks from a careers page."""

    def __init__(self):
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "a":
            return

        attributes = dict(attrs)
        href = attributes.get("href")

        if isinstance(href, str) and href.strip():
            self.links.append(href.strip())


class CompanyCareerPageCrawler:
    """Fetch company careers pages and extract job-board links."""

    MAX_REDIRECTS = 5

    def __init__(self, timeout: float = 20.0):
        self.timeout = timeout

    @staticmethod
    def _validate_url(url: str) -> str:
        """Accept only HTTP(S) URLs with publicly routable hostnames."""

        if not isinstance(url, str) or not url.strip():
            raise ValueError("A valid careers-page URL is required.")

        try:
            parsed = urlparse(url.strip())
            hostname = parsed.hostname

            if (
                parsed.scheme not in {"http", "https"}
                or not hostname
                or parsed.username
                or parsed.password
            ):
                raise ValueError("Invalid careers-page URL.")

            if hostname.lower() == "localhost" or hostname.endswith(".localhost"):
                raise ValueError("Local URLs are not allowed.")

            if hostname.lower().endswith(".local"):
                raise ValueError("Local network URLs are not allowed.")

            try:
                address = ipaddress.ip_address(hostname)

                if not address.is_global:
                    raise ValueError("Private or non-public IP addresses are not allowed.")

            except ValueError as exc:
                if "Private or non-public" in str(exc):
                    raise

                if re.fullmatch(r"[0-9.]+", hostname):
                    raise ValueError("Invalid IP address.")

            return url.strip()

        except (TypeError, AttributeError):
            raise ValueError("Invalid careers-page URL.") from None

    async def _fetch_page(self, url: str) -> tuple[str, str]:
        """Fetch a page while validating every redirect destination."""

        current_url = self._validate_url(url)

        async with httpx.AsyncClient(
            timeout=self.timeout,
            follow_redirects=False,
            headers={
                "User-Agent": "CareerPilotAI/0.1 (Company Careers Discovery)"
            },
        ) as client:

            for redirect_count in range(self.MAX_REDIRECTS + 1):
                response = await client.get(current_url)

                if response.is_redirect:
                    if redirect_count >= self.MAX_REDIRECTS:
                        raise RuntimeError("Careers page exceeded the redirect limit.")

                    location = response.headers.get("location")

                    if not location:
                        raise ValueError("Redirect response has no destination.")

                    current_url = self._validate_url(
                        urljoin(current_url, location)
                    )
                    continue

                response.raise_for_status()

                content_type = response.headers.get("content-type", "").lower()

                if "text/html" not in content_type:
                    raise ValueError("Careers page did not return HTML content.")

                return str(response.url), response.text

        raise RuntimeError("Could not retrieve the careers page.")

    async def crawl(self, careers_url: str) -> dict:
        """Fetch a careers page and return its supported job-board links."""

        final_url, html = await self._fetch_page(careers_url)

        parser = CareersLinkParser()
        parser.feed(html)
        parser.close()

        discovered_links = []
        seen_links = set()

        for href in parser.links:
            absolute_url = urljoin(final_url, href)

            try:
                parsed_url = urlparse(absolute_url)

                if parsed_url.scheme not in {"http", "https"}:
                    continue

                hostname = parsed_url.hostname

                if not hostname:
                    continue

                hostname = hostname.lower()

                if hostname not in {
                    "boards.greenhouse.io",
                    "job-boards.greenhouse.io",
                    "jobs.lever.co",
                }:
                    continue

                normalized_url = self._validate_url(absolute_url)

            except ValueError:
                continue

            if normalized_url in seen_links:
                continue

            seen_links.add(normalized_url)
            discovered_links.append(normalized_url)

        return {
            "careers_url": careers_url,
            "final_url": final_url,
            "links_found": len(discovered_links),
            "job_board_urls": discovered_links,
        }
