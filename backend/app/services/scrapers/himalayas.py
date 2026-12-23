# Scraper — Himalayas remote-jobs public API (keyless). https://himalayas.app/jobs/api
import logging
from datetime import datetime, timezone

import httpx
from bs4 import BeautifulSoup

from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)
HIMALAYAS_URL = "https://himalayas.app/jobs/api"
UA = {"User-Agent": "Mozilla/5.0 (compatible; JobRadar/1.0)", "Accept": "application/json"}

# Map Himalayas' seniority labels → an approximate minimum-years requirement.
_SENIORITY_TO_MIN_EXP = {
    "internship": 0,
    "entry": 0,
    "junior": 1,
    "associate": 1,
    "mid": 3,
    "senior": 6,
    "staff": 7,
    "lead": 8,
    "principal": 9,
    "manager": 8,
    "director": 10,
}


class HimalayasScraper(BaseScraper):
    source_name = "himalayas"

    async def fetch(self) -> list[dict]:
        async with httpx.AsyncClient(timeout=20, headers=UA) as client:
            resp = await client.get(HIMALAYAS_URL, params={"limit": 100})
            resp.raise_for_status()
            data = resp.json()

        out: list[dict] = []
        for it in data.get("jobs", []):
            restrictions = it.get("locationRestrictions") or []
            location = ", ".join(restrictions) if isinstance(restrictions, list) else (restrictions or "Remote")
            out.append(
                {
                    "title": it.get("title"),
                    "company": it.get("companyName"),
                    "location": location or "Remote",
                    "description": BeautifulSoup(
                        it.get("description") or it.get("excerpt") or "", "lxml"
                    ).get_text(" ", strip=True),
                    "url": it.get("applicationLink") or it.get("guid"),
                    "posted_at": _from_epoch(it.get("pubDate")),
                    "tags": it.get("categories") or [],
                    "salary_range": _salary(it),
                    "is_remote": True,
                    "min_experience_years": _seniority_exp(it.get("seniority")),
                    "_source": "himalayas",
                }
            )
        return out


def _from_epoch(value) -> datetime | None:
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(value, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    return value  # let the normalizer parse strings / pass through datetimes


def _seniority_exp(seniority) -> int | None:
    items = seniority if isinstance(seniority, list) else ([seniority] if seniority else [])
    found = [
        _SENIORITY_TO_MIN_EXP[key]
        for s in items
        for key in _SENIORITY_TO_MIN_EXP
        if key in (s or "").lower()
    ]
    return min(found) if found else None


def _salary(it: dict) -> str | None:
    lo, hi, cur = it.get("minSalary"), it.get("maxSalary"), it.get("currency") or ""
    if lo or hi:
        return f"{cur}{int(lo or 0):,} - {cur}{int(hi or 0):,}"
    return None
