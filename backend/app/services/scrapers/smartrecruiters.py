# Scraper — company career pages on SmartRecruiters (keyless public postings API).
# Endpoint: https://api.smartrecruiters.com/v1/companies/{company}/postings
# Many large enterprises with India offices run their careers page on SmartRecruiters
# (Visa, Bosch, McDonald's, …). Companies are configured via SMARTRECRUITERS_COMPANIES.
import asyncio
import logging

import httpx

from app.core.config import settings
from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)
SR_BASE = "https://api.smartrecruiters.com/v1/companies"
UA = {"User-Agent": "Mozilla/5.0 (compatible; JobRadar/1.0)", "Accept": "application/json"}
LIMIT = 100
PAGES = 2  # up to ~200 most recent postings per company per cycle

# SmartRecruiters' experienceLevel ids → an approximate minimum-years requirement.
_LEVEL_TO_MIN_EXP = {
    "internship": 0,
    "student": 0,
    "entry_level": 0,
    "associate": 1,
    "mid_senior_level": 5,
    "director": 8,
    "executive": 10,
}


class SmartRecruitersScraper(BaseScraper):
    source_name = "smartrecruiters"

    async def fetch(self) -> list[dict]:
        companies = [c.strip() for c in (settings.SMARTRECRUITERS_COMPANIES or "").split(",") if c.strip()]
        if not companies:
            return []
        async with httpx.AsyncClient(timeout=20, headers=UA) as client:
            results = await asyncio.gather(
                *(self._fetch_company(client, t) for t in companies), return_exceptions=True
            )
        jobs: list[dict] = []
        for token, res in zip(companies, results):
            if isinstance(res, Exception):
                logger.warning("[smartrecruiters] %s failed: %s", token, res)
                continue
            jobs.extend(res)
        return jobs

    async def _fetch_company(self, client: httpx.AsyncClient, token: str) -> list[dict]:
        out: list[dict] = []
        for page in range(PAGES):
            resp = await client.get(
                f"{SR_BASE}/{token}/postings", params={"limit": LIMIT, "offset": page * LIMIT}
            )
            if resp.status_code != 200:
                break
            content = resp.json().get("content", [])
            if not content:
                break
            out.extend(self._map(it, token) for it in content)
        return out

    @staticmethod
    def _map(it: dict, token: str) -> dict:
        loc = it.get("location") or {}
        location = loc.get("fullLocation") or ", ".join(
            p for p in (loc.get("city"), loc.get("country")) if p
        )
        level = (it.get("experienceLevel") or {}).get("id")
        company = (it.get("company") or {}).get("name") or token
        tags = [
            x
            for x in [(it.get("department") or {}).get("label"), (it.get("function") or {}).get("label")]
            if x
        ]
        return {
            "title": it.get("name"),
            "company": company,
            "location": location or None,
            "description": "",  # not present in the list response; Apply link has full detail
            "url": f"https://jobs.smartrecruiters.com/{token}/{it.get('id')}",
            "posted_at": it.get("releasedDate"),
            "tags": tags,
            "salary_range": None,
            "is_remote": bool(loc.get("remote")),
            "min_experience_years": _LEVEL_TO_MIN_EXP.get(level),
            "_source": "smartrecruiters",
        }
