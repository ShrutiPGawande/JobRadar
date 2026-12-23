# Scraper — We Work Remotely RSS feed (keyless). https://weworkremotely.com/remote-jobs.rss
# Each item's title is "Company: Position"; region carries the location restriction.
import logging
from email.utils import parsedate_to_datetime

import httpx
from bs4 import BeautifulSoup

from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)
WWR_URL = "https://weworkremotely.com/remote-jobs.rss"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}


class WeWorkRemotelyScraper(BaseScraper):
    source_name = "weworkremotely"

    async def fetch(self) -> list[dict]:
        async with httpx.AsyncClient(timeout=15, headers=UA, follow_redirects=True) as client:
            resp = await client.get(WWR_URL)
        if resp.status_code != 200:
            logger.warning("[weworkremotely] HTTP %s — skipping", resp.status_code)
            return []

        soup = BeautifulSoup(resp.content, "xml")
        out: list[dict] = []
        for item in soup.find_all("item"):
            raw_title = _text(item, "title")
            # Title format is "Company: Position".
            company, sep, position = raw_title.partition(":")
            title = position.strip() if sep else raw_title
            company = company.strip() if sep else ""
            region = _text(item, "region") or "Remote"
            desc = _text(item, "description")
            out.append(
                {
                    "title": title,
                    "company": company,
                    "location": region,
                    "description": BeautifulSoup(desc, "lxml").get_text(" ", strip=True) if desc else "",
                    "url": _text(item, "link"),
                    "posted_at": _parse_pubdate(_text(item, "pubDate")),
                    "tags": [c.text.strip() for c in item.find_all("category") if c.text],
                    "salary_range": None,
                    "is_remote": True,
                    "_source": "weworkremotely",
                }
            )
        return out


def _text(item, tag: str) -> str:
    el = item.find(tag)
    return el.text if el and el.text else ""


def _parse_pubdate(value: str):
    if not value:
        return None
    try:
        return parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
