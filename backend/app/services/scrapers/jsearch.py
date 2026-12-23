# Scraper — JSearch via RapidAPI. https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch
# JSearch queries Google for Jobs, which aggregates LinkedIn, Indeed, Glassdoor, Naukri and
# company career sites — so this indirectly reaches sources (incl. big Indian MNCs) that have
# no open API of their own. Requires JSEARCH_API_KEY (RapidAPI). No-ops when the key is blank.
#
# IMPORTANT: RapidAPI's free JSearch tier allows only ~200 requests/MONTH. Each query below is
# one request, so this scraper is run on a slow, separate schedule (see scheduler.py) rather
# than every 30 minutes.
import logging

import httpx

from app.core.config import settings
from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)
JSEARCH_URL = "https://jsearch.p.rapidapi.com/search"
JSEARCH_HOST = "jsearch.p.rapidapi.com"


class JSearchScraper(BaseScraper):
    source_name = "jsearch"

    async def fetch(self) -> list[dict]:
        key = settings.JSEARCH_API_KEY.strip()
        if not key:
            logger.warning("[jsearch] JSEARCH_API_KEY not set — skipping JSearch.")
            return []
        queries = [q.strip() for q in (settings.JSEARCH_QUERIES or "").split(",") if q.strip()]
        if not queries:
            return []

        headers = {"X-RapidAPI-Key": key, "X-RapidAPI-Host": JSEARCH_HOST}
        jobs: list[dict] = []
        async with httpx.AsyncClient(timeout=25, headers=headers) as client:
            for query in queries:
                try:
                    resp = await client.get(
                        JSEARCH_URL,
                        params={
                            "query": query,
                            "page": 1,
                            "num_pages": 1,
                            "country": settings.JSEARCH_COUNTRY or "in",
                            "date_posted": "month",
                        },
                    )
                except httpx.HTTPError as e:
                    logger.warning("[jsearch] query %r failed: %s", query, e)
                    continue
                if resp.status_code != 200:
                    logger.warning("[jsearch] query %r -> HTTP %s", query, resp.status_code)
                    continue
                for it in resp.json().get("data", []):
                    jobs.append(self._map(it))
        return jobs

    @staticmethod
    def _map(it: dict) -> dict:
        location = ", ".join(
            p for p in (it.get("job_city"), it.get("job_state"), it.get("job_country")) if p
        )
        req = it.get("job_required_experience") or {}
        months = req.get("required_experience_in_months")
        min_exp = None
        if isinstance(months, (int, float)):
            min_exp = int(months) // 12
        if req.get("no_experience_required"):
            min_exp = 0
        emp = it.get("job_employment_type")
        return {
            "title": it.get("job_title"),
            "company": it.get("employer_name"),
            "location": location or it.get("job_country"),
            "description": it.get("job_description") or "",
            "url": it.get("job_apply_link"),
            "posted_at": it.get("job_posted_at_datetime_utc"),
            "tags": [emp] if emp else [],
            "salary_range": None,
            "is_remote": bool(it.get("job_is_remote")),
            "min_experience_years": min_exp,
            "_source": "jsearch",
        }
