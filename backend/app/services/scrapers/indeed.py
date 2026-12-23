# Scraper — Indeed RSS feeds (Source: ARCH.md §2 job sources, cursorrules SCRAPER RULES).
import asyncio
import logging
from email.utils import parsedate_to_datetime

import httpx
from bs4 import BeautifulSoup

from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

FEEDS = [
    "https://www.indeed.com/rss?q=software+engineer&sort=date",
    "https://www.indeed.com/rss?q=backend+developer&sort=date",
    "https://www.indeed.com/rss?q=frontend+developer&sort=date",
]


class IndeedScraper(BaseScraper):
    source_name = "indeed"

    async def fetch(self) -> list[dict]:
        async with httpx.AsyncClient(timeout=10) as client:
            responses = await asyncio.gather(
                *[client.get(url) for url in FEEDS],
                return_exceptions=True,
            )
        jobs: list[dict] = []
        for resp in responses:
            if isinstance(resp, Exception) or resp.status_code != 200:
                continue
            jobs.extend(self._parse_feed(resp.content))
        return jobs

    def _parse_feed(self, content: bytes) -> list[dict]:
        soup = BeautifulSoup(content, "xml")
        results: list[dict] = []
        for item in soup.find_all("item"):
            title = item.find("title")
            link = item.find("link")
            source = item.find("source")
            description = item.find("description")
            pub_date = item.find("pubDate")
            results.append(
                {
                    "title": title.text if title else "",
                    "company": source.text if source else "",
                    "location": "",
                    "description": (
                        BeautifulSoup(description.text, "lxml").get_text() if description else ""
                    ),
                    "url": link.text if link else "",
                    "posted_at": self._parse_pubdate(pub_date.text if pub_date else None),
                    "tags": [],
                    "_source": "indeed",
                }
            )
        return results

    @staticmethod
    def _parse_pubdate(value: str | None):
        if not value:
            return None
        try:
            return parsedate_to_datetime(value)
        except (TypeError, ValueError):
            return None
