# Saved routes — grouped kanban list, status update, delete. Envelope per API-CONTRACTS.md §2.
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.saved_job import SavedJob
from app.models.user import User
from app.schemas.job import JobReadSchema
from app.schemas.saved_job import SavedJobReadSchema, StatusUpdateSchema

router = APIRouter()

STATUSES = ("saved", "applied", "interview", "offer", "rejected")


def _not_found(message: str = "Saved job not found.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "NOT_FOUND", "message": message, "field": None},
    )


def _saved_read(saved: SavedJob) -> dict:
    job = saved.job
    job_read = JobReadSchema(
        id=job.id,
        title=job.title,
        company=job.company,
        location=job.location,
        url=job.url,
        source=job.source,
        is_remote=job.is_remote,
        salary_range=job.salary_range,
        tags=job.tags,
        posted_at=job.posted_at,
        scraped_at=job.scraped_at,
        is_saved=True,
    )
    return SavedJobReadSchema(
        id=saved.id,
        job_id=saved.job_id,
        status=saved.status,
        notes=saved.notes,
        saved_at=saved.saved_at,
        updated_at=saved.updated_at,
        job=job_read,
    ).model_dump(mode="json")


@router.get("")
async def list_saved(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    saved_rows = (
        await db.execute(
            select(SavedJob)
            .options(selectinload(SavedJob.job))
            .where(SavedJob.user_id == current_user.id)
            .order_by(SavedJob.updated_at.desc())
        )
    ).scalars().all()

    buckets: dict[str, list] = {s: [] for s in STATUSES}
    for saved in saved_rows:
        if saved.status in buckets:
            buckets[saved.status].append(_saved_read(saved))

    return {"success": True, "data": buckets, "message": "Saved jobs retrieved."}


@router.put("/{saved_job_id}/status")
async def update_status(
    saved_job_id: UUID,
    payload: StatusUpdateSchema,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    saved = await db.get(SavedJob, saved_job_id)
    if saved is None or saved.user_id != current_user.id:
        raise _not_found()
    saved.status = payload.status
    if payload.notes is not None:
        saved.notes = payload.notes
    await db.commit()

    saved = await db.scalar(
        select(SavedJob).options(selectinload(SavedJob.job)).where(SavedJob.id == saved_job_id)
    )
    return {"success": True, "data": _saved_read(saved), "message": "Status updated"}


@router.delete("/{saved_job_id}")
async def delete_saved(
    saved_job_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    saved = await db.get(SavedJob, saved_job_id)
    if saved is None or saved.user_id != current_user.id:
        raise _not_found()
    await db.delete(saved)
    await db.commit()
    return {"success": True, "data": None, "message": "Job removed from saved list."}
