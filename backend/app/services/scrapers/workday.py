# Scraper — big-company career pages hosted on Workday (keyless CXS search API).
# Endpoint: POST https://{tenant}.{dc}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs
# A large share of enterprises / MNCs (Adobe, Citi, Mastercard, Salesforce, NVIDIA, Broadcom, …)
# run their careers page on Workday. Tenants are configured via WORKDAY_TENANTS as
# "tenant:datacenter:site" triples — you can read all three straight out of any company's
# Workday careers URL: https://<tenant>.<dc>.myworkdayjobs.com/<site>
#
# Workday's list response has no description and only a relative "Posted X ago" date, so we
# fetch jobs per Indian city (via searchText) to get clean, city-searchable India listings;
# the Apply link points to the company's own Workday posting for full details.
import asyncio
import logging
import re
from datetime import datetime, timedelta, timezone

import httpx

from app.core.config import settings
from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)
UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36",
    "Accept": "application/json",
    "Content-Type": "application/json",
}
# Cities searched per tenant; we keep only postings whose location matches the city queried.
INDIA_CITIES = ["Bangalore", "Bengaluru", "Hyderabad", "Pune", "Mumbai", "Chennai", "Gurgaon", "Noida", "Delhi"]
PER_QUERY_LIMIT = 20


class WorkdayScraper(BaseScraper):
    source_name = "workday"

    async def fetch(self) -> list[dict]:
        tenants = self._parse_tenants(settings.WORKDAY_TENANTS)
        if not tenants:
            return []

        tasks = []
        async with httpx.AsyncClient(timeout=25, headers=UA, follow_redirects=True) as client:
            for tenant, dc, site in tenants:
                for city in INDIA_CITIES:
                    tasks.append(self._fetch(client, tenant, dc, site, city))
            results = await asyncio.gather(*tasks, return_exceptions=True)

        jobs: list[dict] = []
        seen: set[str] = set()
        for res in results:
            if isinstance(res, Exception):
                continue
            for job in res:
                url = job["url"]
                if url in seen:
                    continue
                seen.add(url)
                jobs.append(job)
        return jobs

    @staticmethod
    def _parse_tenants(raw: str | None) -> list[tuple[str, str, str]]:
        out: list[tuple[str, str, str]] = []
        for entry in (raw or "").split(","):
            parts = [p.strip() for p in entry.split(":")]
            if len(parts) == 3 and all(parts):
                out.append((parts[0], parts[1], parts[2]))
        return out

    async def _fetch(
        self, client: httpx.AsyncClient, tenant: str, dc: str, site: str, city: str
    ) -> list[dict]:
        url = f"https://{tenant}.{dc}.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs"
        try:
            resp = await client.post(
                url,
                json={"appliedFacets": {}, "limit": PER_QUERY_LIMIT, "offset": 0, "searchText": city},
            )
        except httpx.HTTPError as e:
            logger.warning("[workday] %s/%s '%s' failed: %s", tenant, site, city, e)
            return []
        if resp.status_code != 200 or "json" not in resp.headers.get("content-type", ""):
            return []

        company = tenant.replace("-", " ").title()
        out: list[dict] = []
        for it in resp.json().get("jobPostings", []):
            loc = it.get("locationsText") or ""
            if city.lower() not in loc.lower():  # keep only true matches for this city
                continue
            path = it.get("externalPath") or ""
            out.append(
                {
                    "title": it.get("title"),
                    "company": company,
                    "location": loc,
                    "description": f"{it.get('title')} at {company}. View full details on the company careers page.",
                    "url": f"https://{tenant}.{dc}.myworkdayjobs.com/{site}{path}",
                    "posted_at": _parse_relative(it.get("postedOn")),
                    "tags": [],
                    "salary_range": None,
                    "is_remote": "remote" in loc.lower(),
                    "_source": "workday",
                }
            )
        return out


def _parse_relative(text: str | None) -> datetime | None:
    """Turn Workday's relative 'Posted X' strings into an approximate UTC datetime."""
    if not text:
        return None
    t = text.lower()
    now = datetime.now(timezone.utc)
    if "today" in t:
        return now
    if "yesterday" in t:
        return now - timedelta(days=1)
    m = re.search(r"(\d+)\s*\+?\s*day", t)
    if m:
        return now - timedelta(days=int(m.group(1)))
    m = re.search(r"(\d+)\s*\+?\s*month", t)
    if m:
        return now - timedelta(days=int(m.group(1)) * 30)
    return None
