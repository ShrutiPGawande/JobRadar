# Scraper — Arbeitnow free job-board API (global, incl. on-site/remote, no key). https://www.arbeitnow.com/api/job-board-api
import logging
from datetime import datetime, timezone

import httpx
from bs4 import BeautifulSoup

from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)
ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"
UA = {"User-Agent": "Mozilla/5.0 (compatible; JobRadar/1.0)"}


class ArbeitnowScraper(BaseScraper):
    source_name = "arbeitnow"

    async def fetch(self) -> list[dict]:
        async with httpx.AsyncClient(timeout=20, headers=UA) as client:
            resp = await client.get(ARBEITNOW_URL)
            resp.raise_for_status()
            data = resp.json()

        jobs: list[dict] = []
        for it in data.get("data", []):
            created = it.get("created_at")
            posted = (
                datetime.fromtimestamp(created, tz=timezone.utc)
                if isinstance(created, (int, float))
                else created
            )
            jobs.append(
                {
                    "title": it.get("title"),
                    "company": it.get("company_name"),
                    "location": it.get("location") or "",
                    "description": BeautifulSoup(it.get("description") or "", "lxml").get_text(" ", strip=True),
                    "url": it.get("url"),
                    "posted_at": posted,
                    "tags": (it.get("tags") or []) + (it.get("job_types") or []),
                    "salary_range": None,
                    "is_remote": bool(it.get("remote")),
                    "_source": "arbeitnow",
                }
            )
        return jobs
