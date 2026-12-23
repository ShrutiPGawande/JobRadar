# Scraper — HackerNews "Who is hiring" monthly thread (Source: ARCH.md §2 job sources, cursorrules).
import asyncio
import logging
from datetime import datetime, timezone

import httpx
from bs4 import BeautifulSoup

from app.services.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

ALGOLIA_SEARCH_URL = "https://hn.algolia.com/api/v1/search"
HN_ITEM_URL = "https://hacker-news.firebaseio.com/v0/item/{}.json"
MAX_COMMENTS = 100  # cap top-level comments fetched to avoid overloading


class HNHiringScraper(BaseScraper):
    source_name = "hn_hiring"

    async def fetch(self) -> list[dict]:
        async with httpx.AsyncClient(timeout=15) as client:
            # Step 1 — find the latest "Who is hiring" thread.
            search = await client.get(
                ALGOLIA_SEARCH_URL,
                params={"query": "Ask HN: Who is hiring", "tags": "ask_hn", "hitsPerPage": 1},
            )
            search.raise_for_status()
            hits = search.json().get("hits", [])
            if not hits:
                return []
            thread_id = hits[0]["objectID"]

            # Step 2 — fetch the thread item to get top-level comment ids.
            thread = await client.get(HN_ITEM_URL.format(thread_id))
            thread.raise_for_status()
            kids = (thread.json() or {}).get("kids", [])[:MAX_COMMENTS]

            # Step 3 — fetch each top-level comment concurrently.
            comments = await asyncio.gather(
                *[self._fetch_comment(client, kid) for kid in kids],
                return_exceptions=True,
            )

        return [c for c in comments if c and not isinstance(c, Exception)]

    async def _fetch_comment(self, client: httpx.AsyncClient, comment_id: int) -> dict | None:
        resp = await client.get(HN_ITEM_URL.format(comment_id))
        resp.raise_for_status()
        item = resp.json() or {}
        if item.get("deleted") or item.get("dead") or not item.get("text"):
            return None
        text = BeautifulSoup(item["text"], "lxml").get_text()
        first_line = text.strip().split("\n")[0][:500]
        return {
            "title": first_line,
            "company": first_line,
            "location": "Remote",
            "description": text,
            "url": f"https://news.ycombinator.com/item?id={comment_id}",
            "posted_at": datetime.fromtimestamp(item.get("time", 0), tz=timezone.utc),
            "tags": [],
            "_source": "hn_hiring",
        }
