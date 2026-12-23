# Scraper — Amazon careers (keyless public search JSON used by amazon.jobs).
# Endpoint: https://www.amazon.jobs/en/search.json
# Pulls Amazon's India openings directly from Amazon's own careers site, with full
# descriptions + qualifications (good for experience parsing).
import asyncio
import logging

import httpx
from bs4 import BeautifulSoup

from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)
AMAZON_URL = "https://www.amazon.jobs/en/search.json"
UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Accept": "application/json",
}
RESULT_LIMIT = 100
PAGES = 3  # offsets 0, 100, 200 → up to ~300 of the most recent India roles per cycle


class AmazonScraper(BaseScraper):
    source_name = "amazon"

    async def fetch(self) -> list[dict]:
        jobs: list[dict] = []
        async with httpx.AsyncClient(timeout=25, headers=UA, follow_redirects=True) as client:
            results = await asyncio.gather(
                *(self._fetch_page(client, p) for p in range(PAGES)),
                return_exceptions=True,
            )
        for res in results:
            if isinstance(res, Exception):
                logger.warning("[amazon] page fetch failed: %s", res)
                continue
            jobs.extend(res)
        return jobs

    async def _fetch_page(self, client: httpx.AsyncClient, page: int) -> list[dict]:
        resp = await client.get(
            AMAZON_URL,
            params={
                "loc_query": "India",
                "country": "IND",
                "result_limit": RESULT_LIMIT,
                "offset": page * RESULT_LIMIT,
                "sort": "recent",
            },
        )
        if resp.status_code != 200:
            logger.warning("[amazon] offset %s -> HTTP %s", page * RESULT_LIMIT, resp.status_code)
            return []
        out: list[dict] = []
        for it in resp.json().get("jobs", []):
            location = it.get("normalized_location") or it.get("location")
            # Keep India roles only (the loc_query filter is loose on Amazon's side).
            if (it.get("country_code") or "").upper() != "IND" and "india" not in (location or "").lower():
                continue
            out.append(self._map(it, location))
        return out

    @staticmethod
    def _map(it: dict, location: str | None) -> dict:
        # Combine the summary with basic qualifications so experience requirements get parsed.
        parts = [it.get("description") or "", it.get("basic_qualifications") or ""]
        description = BeautifulSoup(" ".join(parts), "lxml").get_text(" ", strip=True)
        path = it.get("job_path") or ""
        url = path if path.startswith("http") else f"https://www.amazon.jobs{path}"
        return {
            "title": it.get("title"),
            "company": it.get("company_name") or "Amazon",
            "location": location,
            "description": description,
            "url": url,
            "posted_at": it.get("posted_date"),
            "tags": [t for t in [it.get("job_category"), it.get("business_category")] if t],
            "salary_range": None,
            "is_remote": "remote" in (location or "").lower(),
            "_source": "amazon",
        }
