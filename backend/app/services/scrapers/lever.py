# Scraper — company career pages hosted on Lever (keyless public postings API).
# Endpoint: https://api.lever.co/v0/postings/{company}?mode=json
# Like Greenhouse, many companies run their careers page on Lever. Companies are configured
# via LEVER_COMPANIES (comma-separated board tokens).
import asyncio
import logging
from datetime import datetime, timezone

import httpx

from app.core.config import settings
from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)
LEVER_BASE = "https://api.lever.co/v0/postings"
UA = {"User-Agent": "Mozilla/5.0 (compatible; JobRadar/1.0)"}


class LeverScraper(BaseScraper):
    source_name = "lever"

    async def fetch(self) -> list[dict]:
        companies = [c.strip() for c in (settings.LEVER_COMPANIES or "").split(",") if c.strip()]
        if not companies:
            return []

        async with httpx.AsyncClient(timeout=20, headers=UA) as client:
            results = await asyncio.gather(
                *(self._fetch_company(client, token) for token in companies),
                return_exceptions=True,
            )

        jobs: list[dict] = []
        for token, res in zip(companies, results):
            if isinstance(res, Exception):
                logger.warning("[lever] %s failed: %s", token, res)
                continue
            jobs.extend(res)
        return jobs

    async def _fetch_company(self, client: httpx.AsyncClient, token: str) -> list[dict]:
        resp = await client.get(f"{LEVER_BASE}/{token}", params={"mode": "json"})
        if resp.status_code != 200:
            logger.warning("[lever] %s -> HTTP %s", token, resp.status_code)
            return []
        return [self._map(it, token) for it in resp.json()]

    @staticmethod
    def _map(it: dict, token: str) -> dict:
        cats = it.get("categories") or {}
        location = cats.get("location")
        created = it.get("createdAt")
        posted_at = None
        if isinstance(created, (int, float)):  # Lever uses epoch milliseconds
            posted_at = datetime.fromtimestamp(created / 1000, tz=timezone.utc)
        workplace = (it.get("workplaceType") or "").lower()
        tags = [t for t in (cats.get("department"), cats.get("team"), cats.get("commitment")) if t]
        return {
            "title": it.get("text"),
            "company": token.replace("-", " ").title(),
            "location": location,
            "description": it.get("descriptionPlain") or "",
            "url": it.get("hostedUrl") or it.get("applyUrl"),
            "posted_at": posted_at,
            "tags": tags,
            "salary_range": None,
            "is_remote": workplace == "remote" or "remote" in (location or "").lower(),
            "_source": "lever",
        }
