# Scraper — Wellfound jobs page (HTML, best-effort; may be JS-gated/blocked → return []). (Source: ARCH.md §2.)
import logging

import httpx
from bs4 import BeautifulSoup

from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

WELLFOUND_URL = "https://wellfound.com/jobs"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"


class WellfoundScraper(BaseScraper):
    source_name = "wellfound"

    async def fetch(self) -> list[dict]:
        async with httpx.AsyncClient(
            timeout=10, headers={"User-Agent": USER_AGENT}, follow_redirects=True
        ) as client:
            resp = await client.get(WELLFOUND_URL)

        if resp.status_code != 200:
            logger.warning("[wellfound] non-200 status %s — skipping", resp.status_code)
            return []

        soup = BeautifulSoup(resp.content, "lxml")
        # Best-effort: Wellfound renders listings client-side, so static cards are usually absent.
        cards = soup.select("div[data-test='JobSearchResult']") or soup.select("div.styles_jobListing__job")
        if not cards:
            logger.warning("[wellfound] no job cards found (page likely JS-rendered) — returning []")
            return []

        jobs: list[dict] = []
        for card in cards:
            title_el = card.select_one("[data-test='job-title'], h2, h3")
            company_el = card.select_one("[data-test='company-name'], .company")
            location_el = card.select_one("[data-test='location'], .location")
            link_el = card.find("a", href=True)
            href = link_el["href"] if link_el else ""
            url = href if href.startswith("http") else f"https://wellfound.com{href}"
            jobs.append(
                {
                    "title": title_el.get_text(strip=True) if title_el else "",
                    "company": company_el.get_text(strip=True) if company_el else "",
                    "location": location_el.get_text(strip=True) if location_el else "",
                    "description": "",
                    "url": url,
                    "posted_at": None,
                    "tags": [],
                    "_source": "wellfound",
                }
            )
        return jobs
