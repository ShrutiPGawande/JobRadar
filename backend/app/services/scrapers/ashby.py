# Scraper — company career pages on Ashby (keyless public job-board API).
# Endpoint: https://api.ashbyhq.com/posting-api/job-board/{company}
# Common among startups / scale-ups (OpenAI, Ramp, Linear, Vanta, …). The response includes
# full plain-text descriptions, so experience requirements get parsed. Configured via
# ASHBY_COMPANIES.
import asyncio
import logging

import httpx

from app.core.config import settings
from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)
ASHBY_BASE = "https://api.ashbyhq.com/posting-api/job-board"
UA = {"User-Agent": "Mozilla/5.0 (compatible; JobRadar/1.0)", "Accept": "application/json"}


class AshbyScraper(BaseScraper):
    source_name = "ashby"

    async def fetch(self) -> list[dict]:
        companies = [c.strip() for c in (settings.ASHBY_COMPANIES or "").split(",") if c.strip()]
        if not companies:
            return []
        async with httpx.AsyncClient(timeout=20, headers=UA) as client:
            results = await asyncio.gather(
                *(self._fetch_company(client, t) for t in companies), return_exceptions=True
            )
        jobs: list[dict] = []
        for token, res in zip(companies, results):
            if isinstance(res, Exception):
                logger.warning("[ashby] %s failed: %s", token, res)
                continue
            jobs.extend(res)
        return jobs

    async def _fetch_company(self, client: httpx.AsyncClient, token: str) -> list[dict]:
        resp = await client.get(f"{ASHBY_BASE}/{token}")
        if resp.status_code != 200:
            logger.warning("[ashby] %s -> HTTP %s", token, resp.status_code)
            return []
        company = token.replace("-", " ").title()
        out: list[dict] = []
        for it in resp.json().get("jobs", []):
            out.append(
                {
                    "title": (it.get("title") or "").strip(),
                    "company": company,
                    "location": it.get("location"),
                    "description": it.get("descriptionPlain") or "",
                    "url": it.get("jobUrl") or it.get("applyUrl"),
                    "posted_at": it.get("publishedAt"),
                    "tags": [x for x in (it.get("department"), it.get("team")) if x],
                    "salary_range": None,
                    "is_remote": bool(it.get("isRemote")),
                    "_source": "ashby",
                }
            )
        return out
