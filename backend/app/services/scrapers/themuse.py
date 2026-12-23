# Scraper — The Muse public jobs API (real locations incl. on-site, keyless w/ rate limits).
# https://www.themuse.com/api/public/jobs
#
# In addition to the global feed, we explicitly query major Indian cities so that on-site
# India postings (Bangalore, Hyderabad, Mumbai, Chennai, Gurgaon, …) show up in the feed
# without needing any API key. The Muse's `location` filter is loose and falls back to
# unrelated results, so for the India queries we keep only jobs actually tagged to India.
import logging

import httpx
from bs4 import BeautifulSoup

from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)
THEMUSE_URL = "https://www.themuse.com/api/public/jobs"
UA = {"User-Agent": "Mozilla/5.0 (compatible; JobRadar/1.0)"}
PAGES = 3  # global feed: ~20 jobs/page
ENTRY_PAGES = 3  # extra entry-level feed so freshers aren't crowded out by senior roles

# The Muse tags every job with an experience level — map it to a minimum-years requirement so
# jobs surface correctly under the experience filter (especially freshers / entry level).
_LEVEL_TO_MIN_EXP = {
    "internship": 0,
    "entry level": 0,
    "mid level": 3,
    "senior level": 6,
    "management": 8,
}

# Indian cities to pull on-site jobs for (keyless). The Muse expects "City, India".
INDIA_CITIES = [
    "Bangalore",
    "Hyderabad",
    "Mumbai",
    "Chennai",
    "Gurgaon",
    "Pune",
    "Delhi",
    "Noida",
    "Kolkata",
    "Ahmedabad",
]


class TheMuseScraper(BaseScraper):
    source_name = "themuse"

    async def fetch(self) -> list[dict]:
        jobs: list[dict] = []
        seen: set[str] = set()
        async with httpx.AsyncClient(timeout=20, headers=UA) as client:
            # 1) Global feed (unchanged behaviour).
            for page in range(1, PAGES + 1):
                resp = await client.get(THEMUSE_URL, params={"page": page})
                if resp.status_code != 200:
                    break
                for it in resp.json().get("results", []):
                    self._collect(it, jobs, seen, india_only=False)

            # 2) India-specific queries. Each request is isolated so one failure (e.g. a 429
            # rate-limit on a single city) never drops the jobs we've already gathered.
            for city in INDIA_CITIES:
                try:
                    resp = await client.get(
                        THEMUSE_URL, params={"location": f"{city}, India", "page": 0}
                    )
                    if resp.status_code != 200:
                        continue
                    for it in resp.json().get("results", []):
                        self._collect(it, jobs, seen, india_only=True)
                except httpx.HTTPError as e:
                    logger.warning("[themuse] India query for %s failed: %s", city, e)
                    continue

            # 3) Dedicated entry-level feed (global + India cities) so freshers have volume.
            for page in range(1, ENTRY_PAGES + 1):
                try:
                    resp = await client.get(
                        THEMUSE_URL, params={"level": "Entry Level", "page": page}
                    )
                    if resp.status_code != 200:
                        break
                    for it in resp.json().get("results", []):
                        self._collect(it, jobs, seen, india_only=False)
                except httpx.HTTPError as e:
                    logger.warning("[themuse] entry-level page %s failed: %s", page, e)
                    continue
            for city in INDIA_CITIES:
                try:
                    resp = await client.get(
                        THEMUSE_URL,
                        params={"level": "Entry Level", "location": f"{city}, India", "page": 0},
                    )
                    if resp.status_code != 200:
                        continue
                    for it in resp.json().get("results", []):
                        self._collect(it, jobs, seen, india_only=True)
                except httpx.HTTPError as e:
                    logger.warning("[themuse] entry-level India query for %s failed: %s", city, e)
                    continue
        return jobs

    def _collect(self, it: dict, jobs: list[dict], seen: set[str], *, india_only: bool) -> None:
        locs = [loc.get("name") for loc in (it.get("locations") or []) if loc.get("name")]
        # For India queries, drop The Muse's fallback (non-India) results.
        if india_only and not any("india" in (loc or "").lower() for loc in locs):
            return
        mapped = self._map(it, locs)
        url = mapped.get("url")
        if not url or url in seen:
            return
        seen.add(url)
        jobs.append(mapped)

    @staticmethod
    def _map(it: dict, locs: list[str]) -> dict:
        is_remote = any(
            "remote" in (loc or "").lower() or "flexible" in (loc or "").lower() for loc in locs
        )
        cats = [c.get("name") for c in (it.get("categories") or []) if c.get("name")]
        # Use The Muse's own experience level as an authoritative min-experience signal.
        level_names = [lvl.get("name", "").lower() for lvl in (it.get("levels") or [])]
        min_exp = next(
            (_LEVEL_TO_MIN_EXP[name] for name in level_names if name in _LEVEL_TO_MIN_EXP), None
        )
        return {
            "title": it.get("name"),
            "company": (it.get("company") or {}).get("name"),
            "location": locs[0] if locs else None,
            "description": BeautifulSoup(it.get("contents") or "", "lxml").get_text(" ", strip=True),
            "url": (it.get("refs") or {}).get("landing_page"),
            "posted_at": it.get("publication_date"),
            "tags": cats,
            "salary_range": None,
            "is_remote": is_remote,
            "min_experience_years": min_exp,
            "_source": "themuse",
        }
