# Jobs routes — searchable/filterable job board, detail, save. Envelope per API-CONTRACTS.md §2.
import math
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.job import Job
from app.models.saved_job import SavedJob
from app.models.user import User
from app.schemas.job import JobReadSchema

router = APIRouter()

# Hard recency ceiling applied to every feed query: postings whose posted_at is older than this
# are treated as stale and never shown (this is what keeps 2022-era listings out of the feed).
# Jobs with an unknown posted_at (NULL) are still shown — we just can't prove they're stale.
MAX_JOB_AGE_DAYS = 60


def _not_found(message: str = "Resource not found.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "NOT_FOUND", "message": message, "field": None},
    )


def _job_read(job: Job, is_saved: bool, *, include_description: bool = False) -> dict:
    return JobReadSchema(
        id=job.id,
        title=job.title,
        company=job.company,
        location=job.location,
        url=job.url,
        source=job.source,
        is_remote=job.is_remote,
        min_experience_years=job.min_experience_years,
        salary_range=job.salary_range,
        tags=job.tags,
        posted_at=job.posted_at,
        scraped_at=job.scraped_at,
        description=job.description if include_description else None,
        is_saved=is_saved,
    ).model_dump(mode="json")


@router.get("")
async def list_jobs(
    q: str | None = Query(None, description="Keyword search over title, company, location, description"),
    company: str | None = Query(None, description="Filter by company name"),
    location: str | None = Query(None, description="Filter by location / city"),
    remote_only: bool = Query(False, description="Deprecated — use work_mode=remote"),
    work_mode: str = Query("any", description="any | remote | onsite"),
    exp_min: int | None = Query(None, ge=0, description="Min years of experience the job requires"),
    exp_max: int | None = Query(None, ge=0, description="Max years of experience the job requires"),
    sources: str | None = Query(None, description="Comma-separated source filter"),
    posted_within_days: int = Query(0, description="0 = no extra recency filter (a 60-day cap always applies)"),
    sort_by: str = Query("posted_at", description="posted_at | scraped_at"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conditions = [Job.is_active.is_(True)]
    if q:
        like = f"%{q}%"
        # Keyword search spans location too, so typing a city like "Pune" or "Mumbai" in the
        # main search box finds jobs there even if the user didn't use the Location field.
        conditions.append(
            or_(
                Job.title.ilike(like),
                Job.company.ilike(like),
                Job.location.ilike(like),
                Job.description.ilike(like),
            )
        )
    if company:
        conditions.append(Job.company.ilike(f"%{company}%"))
    if location:
        conditions.append(Job.location.ilike(f"%{location}%"))

    # Work mode: remote-only or on-site-only. `remote_only` is kept for backwards compatibility.
    mode = work_mode.strip().lower()
    if remote_only or mode == "remote":
        conditions.append(Job.is_remote.is_(True))
    elif mode == "onsite":
        conditions.append(Job.is_remote.is_(False))

    # Experience: filter by the years a posting requires. When a range is requested we only
    # return jobs whose requirement is known AND falls in range — otherwise the unknown-
    # requirement jobs (the majority) would show under every bucket and the filter would
    # appear to do nothing.
    if exp_min is not None or exp_max is not None:
        conditions.append(Job.min_experience_years.is_not(None))
        if exp_min is not None:
            conditions.append(Job.min_experience_years >= exp_min)
        if exp_max is not None:
            conditions.append(Job.min_experience_years <= exp_max)

    if sources:
        wanted = [s.strip() for s in sources.split(",") if s.strip()]
        if wanted:
            conditions.append(Job.source.in_(wanted))

    # Always exclude stale postings (e.g. old 2022 listings); apply the tighter user filter on top.
    age_days = MAX_JOB_AGE_DAYS
    if posted_within_days and 0 < posted_within_days < MAX_JOB_AGE_DAYS:
        age_days = posted_within_days
    cutoff = datetime.now(timezone.utc) - timedelta(days=age_days)
    conditions.append(or_(Job.posted_at >= cutoff, Job.posted_at.is_(None)))

    total = await db.scalar(select(func.count()).select_from(Job).where(*conditions))

    order = Job.scraped_at.desc() if sort_by == "scraped_at" else Job.posted_at.desc().nullslast()
    stmt = (
        select(Job)
        .where(*conditions)
        .order_by(order)
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    jobs = (await db.execute(stmt)).scalars().all()

    saved_ids: set = set()
    job_ids = [j.id for j in jobs]
    if job_ids:
        saved_ids = set(
            (
                await db.scalars(
                    select(SavedJob.job_id).where(
                        SavedJob.user_id == current_user.id, SavedJob.job_id.in_(job_ids)
                    )
                )
            ).all()
        )

    data = [_job_read(job, job.id in saved_ids) for job in jobs]
    return {
        "success": True,
        "data": data,
        "message": "Job feed retrieved",
        "meta": {
            "total": total or 0,
            "page": page,
            "page_size": page_size,
            "total_pages": math.ceil((total or 0) / page_size) if total else 0,
        },
    }


@router.get("/sources")
async def list_sources(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Distinct active sources with job counts — drives the source filter UI."""
    rows = (
        await db.execute(
            select(Job.source, func.count())
            .where(Job.is_active.is_(True))
            .group_by(Job.source)
            .order_by(func.count().desc())
        )
    ).all()
    return {
        "success": True,
        "data": [{"source": s, "count": n} for s, n in rows],
        "message": "Sources retrieved",
    }


@router.get("/{job_id}")
async def get_job(
    job_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    job = await db.get(Job, job_id)
    if job is None:
        raise _not_found("No job with this id.")
    is_saved = (
        await db.scalar(
            select(SavedJob.id).where(
                SavedJob.user_id == current_user.id, SavedJob.job_id == job_id
            )
        )
    ) is not None
    return {
        "success": True,
        "data": _job_read(job, is_saved, include_description=True),
        "message": "Job retrieved",
    }


@router.post("/{job_id}/save", status_code=status.HTTP_201_CREATED)
async def save_job(
    job_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    job = await db.get(Job, job_id)
    if job is None:
        raise _not_found("No job with this id.")
    existing = await db.scalar(
        select(SavedJob.id).where(
            SavedJob.user_id == current_user.id, SavedJob.job_id == job_id
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "JOB_ALREADY_SAVED",
                "message": "This job is already saved.",
                "field": None,
            },
        )
    saved = SavedJob(user_id=current_user.id, job_id=job_id, status="saved")
    db.add(saved)
    await db.commit()
    await db.refresh(saved)
    return {
        "success": True,
        "data": {"saved_job_id": str(saved.id), "job_id": str(job_id), "status": saved.status},
        "message": "Job saved successfully.",
    }
