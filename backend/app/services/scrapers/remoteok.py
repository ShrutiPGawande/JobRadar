# Scraper — RemoteOK public JSON API (Source: ARCH.md §2 job sources, cursorrules SCRAPER RULES).
import logging
from datetime import datetime, timedelta, timezone

import httpx
from dateutil import parser as date_parser

from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

REMOTEOK_URL = "https://remoteok.com/api"


class RemoteOKScraper(BaseScraper):
    source_name = "remoteok"

    async def fetch(self) -> list[dict]:
        headers = {"User-Agent": "Mozilla/5.0 (compatible; JobRadar/1.0)"}
        async with httpx.AsyncClient(timeout=10, headers=headers) as client:
            resp = await client.get(REMOTEOK_URL)
            resp.raise_for_status()
            data = resp.json()

        if not isinstance(data, list) or len(data) <= 1:
            return []

        cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
        jobs: list[dict] = []
        for item in data[1:]:  # skip the leading metadata element
            posted = self._parse_date(item.get("date"))
            if posted is None or posted < cutoff:  # keep only items from the last 24h
                continue
            jobs.append(
                {
                    "title": item.get("position"),
                    "company": item.get("company"),
                    "location": item.get("location") or "Remote",
                    "description": item.get("description") or "",
                    "url": item.get("url"),
                    "posted_at": item.get("date"),
                    "tags": item.get("tags") or [],
                    "_source": "remoteok",
                }
            )
        return jobs

    @staticmethod
    def _parse_date(value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            dt = date_parser.parse(value)
        except (ValueError, OverflowError, TypeError):
            return None
        return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
