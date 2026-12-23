# Scraper — Jobicy free remote-jobs API (no key). https://jobicy.com/api/v2/remote-jobs
import logging

import httpx
from bs4 import BeautifulSoup

from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)
JOBICY_URL = "https://jobicy.com/api/v2/remote-jobs"
UA = {"User-Agent": "Mozilla/5.0 (compatible; JobRadar/1.0)"}


class JobicyScraper(BaseScraper):
    source_name = "jobicy"

    async def fetch(self) -> list[dict]:
        async with httpx.AsyncClient(timeout=20, headers=UA) as client:
            resp = await client.get(JOBICY_URL, params={"count": 100})
            resp.raise_for_status()
            data = resp.json()

        jobs: list[dict] = []
        for it in data.get("jobs", []):
            smin, smax = it.get("salaryMin"), it.get("salaryMax")
            cur = it.get("salaryCurrency") or ""
            salary = f"{cur}{smin or '?'}–{cur}{smax or '?'}" if (smin or smax) else None
            industry = it.get("jobIndustry")
            tags = industry if isinstance(industry, list) else ([industry] if industry else [])
            jobs.append(
                {
                    "title": it.get("jobTitle"),
                    "company": it.get("companyName"),
                    "location": it.get("jobGeo") or "Remote",
                    "description": BeautifulSoup(
                        it.get("jobDescription") or it.get("jobExcerpt") or "", "lxml"
                    ).get_text(" ", strip=True),
                    "url": it.get("url") or f"https://jobicy.com/jobs/{it.get('jobSlug', '')}",
                    "posted_at": it.get("pubDate"),
                    "tags": tags,
                    "salary_range": salary,
                    "is_remote": True,
                    "_source": "jobicy",
                }
            )
        return jobs
