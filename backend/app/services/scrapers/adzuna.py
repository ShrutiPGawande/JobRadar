# Scraper — Adzuna job search API (real, country-specific postings incl. India).
# Docs: https://developer.adzuna.com  Endpoint: /v1/api/jobs/{country}/search/{page}
# Requires ADZUNA_APP_ID + ADZUNA_APP_KEY in .env; no-ops (returns []) when either is blank.
import logging

import httpx

from app.core.config import settings
from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)
ADZUNA_BASE = "https://api.adzuna.com/v1/api/jobs"
UA = {"User-Agent": "Mozilla/5.0 (compatible; JobRadar/1.0)"}
PAGES = 2  # results_per_page is capped at 50 → ~100 jobs per country per cycle
RESULTS_PER_PAGE = 50
# Extra keyword passes to specifically surface fresher / entry-level roles (esp. in India,
# where these boards carry high fresher volume). Jobs from these passes are tagged 0 yrs exp.
# Kept short on purpose: Adzuna's free tier allows ~250 API calls/day, and each cycle already
# spends (PAGES + len(FRESHER_QUERIES)) calls per country every 30 min.
FRESHER_QUERIES = ["fresher", "graduate trainee"]


class AdzunaScraper(BaseScraper):
    source_name = "adzuna"

    async def fetch(self) -> list[dict]:
        app_id = settings.ADZUNA_APP_ID.strip()
        app_key = settings.ADZUNA_APP_KEY.strip()
        if not app_id or not app_key:
            logger.warning("[adzuna] ADZUNA_APP_ID / ADZUNA_APP_KEY not set — skipping Adzuna.")
            return []

        countries = [c.strip().lower() for c in (settings.ADZUNA_COUNTRIES or "").split(",") if c.strip()]
        if not countries:
            countries = ["in"]

        jobs: list[dict] = []
        async with httpx.AsyncClient(timeout=20, headers=UA) as client:
            for country in countries:
                # General recent jobs.
                for page in range(1, PAGES + 1):
                    resp = await client.get(
                        f"{ADZUNA_BASE}/{country}/search/{page}",
                        params={
                            "app_id": app_id,
                            "app_key": app_key,
                            "results_per_page": RESULTS_PER_PAGE,
                            "sort_by": "date",
                            "content-type": "application/json",
                        },
                    )
                    if resp.status_code != 200:
                        logger.warning("[adzuna] %s page %s -> HTTP %s", country, page, resp.status_code)
                        break
                    for it in resp.json().get("results", []):
                        jobs.append(self._map(it))

                # Fresher / entry-level passes — tagged as 0 years so they fill the fresher filter.
                for what in FRESHER_QUERIES:
                    resp = await client.get(
                        f"{ADZUNA_BASE}/{country}/search/1",
                        params={
                            "app_id": app_id,
                            "app_key": app_key,
                            "results_per_page": RESULTS_PER_PAGE,
                            "what": what,
                            "sort_by": "date",
                            "content-type": "application/json",
                        },
                    )
                    if resp.status_code != 200:
                        continue
                    for it in resp.json().get("results", []):
                        jobs.append(self._map(it, min_experience_years=0))
        return jobs

    @staticmethod
    def _map(it: dict, min_experience_years: int | None = None) -> dict:
        location = (it.get("location") or {}).get("display_name")
        smin, smax = it.get("salary_min"), it.get("salary_max")
        salary_range = None
        if smin or smax:
            salary_range = f"{int(smin or 0):,} - {int(smax or 0):,}"
        category = (it.get("category") or {}).get("label")
        return {
            "title": it.get("title"),
            "company": (it.get("company") or {}).get("display_name"),
            "location": location,
            "description": it.get("description"),
            "url": it.get("redirect_url"),
            "posted_at": it.get("created"),
            "tags": [category] if category else [],
            "salary_range": salary_range,
            "is_remote": "remote" in (location or "").lower(),
            "min_experience_years": min_experience_years,
            "_source": "adzuna",
        }
