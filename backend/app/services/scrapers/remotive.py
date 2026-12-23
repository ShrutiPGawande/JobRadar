# Scraper — Remotive free JSON API (remote jobs, no key). https://remotive.com/api/remote-jobs
import logging

import httpx
from bs4 import BeautifulSoup

from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)
REMOTIVE_URL = "https://remotive.com/api/remote-jobs"
UA = {"User-Agent": "Mozilla/5.0 (compatible; JobRadar/1.0)"}


class RemotiveScraper(BaseScraper):
    source_name = "remotive"

    async def fetch(self) -> list[dict]:
        async with httpx.AsyncClient(timeout=20, headers=UA) as client:
            resp = await client.get(REMOTIVE_URL, params={"limit": 100})
            resp.raise_for_status()
            data = resp.json()

        jobs: list[dict] = []
        for it in data.get("jobs", []):
            jobs.append(
                {
                    "title": it.get("title"),
                    "company": it.get("company_name"),
                    "location": it.get("candidate_required_location") or "Remote",
                    "description": BeautifulSoup(it.get("description") or "", "lxml").get_text(" ", strip=True),
                    "url": it.get("url"),
                    "posted_at": it.get("publication_date"),
                    "tags": it.get("tags") or [],
                    "salary_range": it.get("salary") or None,
                    "is_remote": True,
                    "_source": "remotive",
                }
            )
        return jobs
