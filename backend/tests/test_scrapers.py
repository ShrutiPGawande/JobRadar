# Tests for the scrapers (QUALITY.md §5). httpx is mocked with respx — no live calls.
from datetime import datetime, timedelta, timezone

import httpx
import respx

from app.services.scrapers.hn_hiring import ALGOLIA_SEARCH_URL, HNHiringScraper
from app.services.scrapers.remoteok import REMOTEOK_URL, RemoteOKScraper


@respx.mock
async def test_remoteok_happy_path():
    recent = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    payload = [
        {"legal": "metadata — not a job"},
        {
            "position": "Backend Engineer",
            "company": "Stripe",
            "location": "Remote",
            "description": "Build async services",
            "url": "https://remoteok.com/jobs/1",
            "date": recent,
            "tags": ["python", "fastapi"],
        },
    ]
    respx.get(url__startswith=REMOTEOK_URL).mock(return_value=httpx.Response(200, json=payload))

    jobs = await RemoteOKScraper().scrape()
    assert len(jobs) == 1
    assert {"title", "company", "url", "_source"} <= set(jobs[0].keys())
    assert jobs[0]["_source"] == "remoteok"
    assert jobs[0]["title"] == "Backend Engineer"


@respx.mock
async def test_remoteok_connection_error_returns_empty():
    respx.get(url__startswith=REMOTEOK_URL).mock(side_effect=httpx.ConnectError("boom"))
    jobs = await RemoteOKScraper().scrape()
    assert jobs == []


@respx.mock
async def test_hn_hiring_500_returns_empty():
    respx.get(url__startswith=ALGOLIA_SEARCH_URL).mock(return_value=httpx.Response(500))
    jobs = await HNHiringScraper().scrape()
    assert jobs == []
