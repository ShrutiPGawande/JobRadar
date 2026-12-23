# Scraper — company career pages hosted on Greenhouse (keyless public board API).
# Endpoint: https://boards-api.greenhouse.io/v1/boards/{company}/jobs?content=true
# A huge share of tech/IT companies publish their careers page through Greenhouse, including
# their India offices — so this lets us pull jobs straight from each company's own board.
# Companies are configured via GREENHOUSE_COMPANIES (comma-separated board tokens).
import asyncio
import html
import logging

import httpx
from bs4 import BeautifulSoup

from app.core.config import settings
from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)
GREENHOUSE_BASE = "https://boards-api.greenhouse.io/v1/boards"
UA = {"User-Agent": "Mozilla/5.0 (compatible; JobRadar/1.0)"}


class GreenhouseScraper(BaseScraper):
    source_name = "greenhouse"

    async def fetch(self) -> list[dict]:
        companies = [c.strip() for c in (settings.GREENHOUSE_COMPANIES or "").split(",") if c.strip()]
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
                logger.warning("[greenhouse] %s failed: %s", token, res)
                continue
            jobs.extend(res)
        return jobs

    async def _fetch_company(self, client: httpx.AsyncClient, token: str) -> list[dict]:
        resp = await client.get(f"{GREENHOUSE_BASE}/{token}/jobs", params={"content": "true"})
        if resp.status_code != 200:
            logger.warning("[greenhouse] %s -> HTTP %s", token, resp.status_code)
            return []
        return [self._map(it, token) for it in resp.json().get("jobs", [])]

    @staticmethod
    def _map(it: dict, token: str) -> dict:
        location = (it.get("location") or {}).get("name")
        # Greenhouse returns the description as HTML-escaped markup — unescape, then strip tags.
        raw = html.unescape(it.get("content") or "")
        description = BeautifulSoup(raw, "lxml").get_text(" ", strip=True)
        depts = [d.get("name") for d in (it.get("departments") or []) if d.get("name")]
        company = it.get("company_name") or token.replace("-", " ").title()
        return {
            "title": it.get("title"),
            "company": company,
            "location": location,
            "description": description,
            "url": it.get("absolute_url"),
            # updated_at tracks the live listing; first_published is the original posting date.
            "posted_at": it.get("updated_at") or it.get("first_published"),
            "tags": depts,
            "salary_range": None,
            "is_remote": "remote" in (location or "").lower(),
            "_source": "greenhouse",
        }
