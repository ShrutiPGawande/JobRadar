# Service — AsyncIOScheduler + the scrape→(score) pipelines (Source: ARCH.md §3.6, cursorrules).
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import update

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.job import Job
from app.services.deduplicator import compute_hash, is_duplicate
from app.services.normalizer import normalize_job
from app.services.scrapers.adzuna import AdzunaScraper
from app.services.scrapers.amazon import AmazonScraper
from app.services.scrapers.arbeitnow import ArbeitnowScraper
from app.services.scrapers.ashby import AshbyScraper
from app.services.scrapers.greenhouse import GreenhouseScraper
from app.services.scrapers.himalayas import HimalayasScraper
from app.services.scrapers.hn_hiring import HNHiringScraper
from app.services.scrapers.indeed import IndeedScraper
from app.services.scrapers.jobicy import JobicyScraper
from app.services.scrapers.jsearch import JSearchScraper
from app.services.scrapers.lever import LeverScraper
from app.services.scrapers.remoteok import RemoteOKScraper
from app.services.scrapers.remotive import RemotiveScraper
from app.services.scrapers.smartrecruiters import SmartRecruitersScraper
from app.services.scrapers.themuse import TheMuseScraper
from app.services.scrapers.weworkremotely import WeWorkRemotelyScraper
from app.services.scrapers.wellfound import WellfoundScraper
from app.services.scrapers.workday import WorkdayScraper

# All job sources run every cycle; each scrape() is error-safe and returns [] on failure.
SCRAPERS = [
    AdzunaScraper,
    GreenhouseScraper,  # company career pages (Greenhouse ATS) — incl. India offices
    LeverScraper,  # company career pages (Lever ATS)
    WorkdayScraper,  # big-company career pages (Workday) — Adobe, Citi, Mastercard, etc.
    SmartRecruitersScraper,  # company career pages (SmartRecruiters) — Visa, Bosch, etc.
    AshbyScraper,  # company career pages (Ashby) — OpenAI, Ramp, etc.
    AmazonScraper,  # Amazon careers (India)
    HimalayasScraper,  # remote jobs
    WeWorkRemotelyScraper,  # remote jobs
    RemoteOKScraper,
    RemotiveScraper,
    ArbeitnowScraper,
    JobicyScraper,
    TheMuseScraper,
    HNHiringScraper,
    IndeedScraper,
    WellfoundScraper,
]

# JSearch (RapidAPI) is rate-limited (~200 req/month on the free tier), so it runs on its own
# slow schedule instead of every 30 minutes.
SLOW_SCRAPERS = [JSearchScraper]

scheduler = AsyncIOScheduler()
logger = logging.getLogger(__name__)

# Postings older than this are considered stale: never inserted, and existing rows that age
# past it are deactivated so the feed only ever surfaces recent openings.
MAX_JOB_AGE_DAYS = 60


async def _ingest(scrapers: list, *, label: str, deactivate: bool) -> None:
    """Run the given scrapers, normalize, dedup, insert new jobs (and optionally retire stale)."""
    async with AsyncSessionLocal() as db:
        raw_results = await asyncio.gather(
            *(scraper().scrape() for scraper in scrapers),
            return_exceptions=True,
        )

        cutoff = datetime.now(timezone.utc) - timedelta(days=MAX_JOB_AGE_DAYS)
        new_job_ids = []
        total_raw = 0
        total_dupes = 0
        total_stale = 0

        for batch in raw_results:
            if isinstance(batch, Exception):
                logger.error("Scraper batch failed: %s", batch)
                continue
            for raw in batch:
                total_raw += 1
                try:
                    job_schema = normalize_job(raw)
                    # Drop stale postings up front so we never persist e.g. 2022 listings.
                    if job_schema.posted_at is not None:
                        posted = job_schema.posted_at
                        if posted.tzinfo is None:
                            posted = posted.replace(tzinfo=timezone.utc)
                        if posted < cutoff:
                            total_stale += 1
                            continue
                    hash_ = compute_hash(
                        job_schema.title, job_schema.company, job_schema.location
                    )
                    if await is_duplicate(hash_, db):
                        total_dupes += 1
                        continue
                    job = Job(**job_schema.model_dump(), hash=hash_)
                    # Savepoint per insert: a single bad row rolls back only itself,
                    # never poisoning the session / aborting the whole batch.
                    async with db.begin_nested():
                        db.add(job)
                        await db.flush()
                    new_job_ids.append(job.id)
                except Exception as e:
                    logger.error("Failed to process raw job: %s", e)
                    continue

        deactivated = 0
        if deactivate:
            # Retire postings that have aged past the cutoff since they were scraped.
            result = await db.execute(
                update(Job)
                .where(Job.is_active.is_(True), Job.posted_at.is_not(None), Job.posted_at < cutoff)
                .values(is_active=False)
                .execution_options(synchronize_session=False)
            )
            deactivated = result.rowcount or 0
        await db.commit()
        logger.info(
            "Pipeline[%s]: raw=%d new=%d dupes=%d stale_skipped=%d deactivated=%d",
            label,
            total_raw,
            len(new_job_ids),
            total_dupes,
            total_stale,
            deactivated,
        )


async def scrape_and_score_pipeline():
    """Main 30-minute pipeline across all standard sources."""
    await _ingest(SCRAPERS, label="main", deactivate=True)


async def jsearch_pipeline():
    """Slow pipeline for rate-limited sources (JSearch)."""
    await _ingest(SLOW_SCRAPERS, label="jsearch", deactivate=False)


def start_scheduler():
    # Fire both pipelines once right away (next_run_time=now) and then on their intervals.
    # Without this, APScheduler's interval trigger waits a full interval before the first run,
    # so a freshly booted server would serve whatever stale jobs were last in the DB (potentially
    # days old) until the first 30-minute tick. Running on startup keeps the feed live from boot.
    now = datetime.now(timezone.utc)
    scheduler.add_job(
        scrape_and_score_pipeline,
        "interval",
        minutes=30,
        id="scrape_score",
        replace_existing=True,
        next_run_time=now,
        coalesce=True,
        max_instances=1,
    )
    scheduler.add_job(
        jsearch_pipeline,
        "interval",
        hours=settings.JSEARCH_INTERVAL_HOURS,
        id="jsearch",
        replace_existing=True,
        next_run_time=now,
        coalesce=True,
        max_instances=1,
    )
    scheduler.start()
    logger.info(
        "Scheduler started — main pipeline now + every 30 min, JSearch now + every %d h",
        settings.JSEARCH_INTERVAL_HOURS,
    )
