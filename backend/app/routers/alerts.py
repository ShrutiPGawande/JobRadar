# Alerts routes — WS /ws/alerts/{user_id} + GET /alerts + POST /alerts/mark-read. Envelope per API-CONTRACTS.md §2.
import math
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import AsyncSessionLocal, get_db
from app.core.deps import get_current_user
from app.models.alert import Alert
from app.models.user import User
from app.schemas.alert import AlertReadSchema, MarkReadRequestSchema
from app.services.alerter import manager

# REST router is mounted under the /alerts prefix; the WebSocket router is mounted without a prefix
# so it serves at the spec'd absolute path /ws/alerts/{user_id} (API-CONTRACTS.md §5).
router = APIRouter()
ws_router = APIRouter()


@ws_router.websocket("/ws/alerts/{user_id}")
async def websocket_alerts(websocket: WebSocket, user_id: UUID):
    # Use a short-lived session for the lookup only — never hold a DB connection
    # for the whole connection lifetime (would corrupt the pooled asyncpg connection).
    async with AsyncSessionLocal() as db:
        user = await db.get(User, user_id)
    if user is None:
        # Accept then close so the client actually observes WS close code 4001 (cursorrules / ARCH §7).
        await websocket.accept()
        await websocket.close(code=4001)
        return
    await manager.connect(str(user_id), websocket)
    try:
        while True:
            await websocket.receive_text()  # keep-alive; content ignored
    except WebSocketDisconnect:
        manager.disconnect(str(user_id))


@router.get("")
async def list_alerts(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total = await db.scalar(
        select(func.count()).select_from(Alert).where(Alert.user_id == current_user.id)
    )
    unread_count = await db.scalar(
        select(func.count())
        .select_from(Alert)
        .where(Alert.user_id == current_user.id, Alert.is_read.is_(False))
    )
    result = await db.execute(
        select(Alert)
        .options(selectinload(Alert.job))
        .where(Alert.user_id == current_user.id)
        .order_by(Alert.sent_at.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    alerts = result.scalars().all()
    data = [AlertReadSchema.model_validate(a).model_dump(mode="json") for a in alerts]
    return {
        "success": True,
        "data": data,
        "message": "Alerts retrieved",
        "meta": {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": math.ceil(total / page_size) if total else 0,
            "unread_count": unread_count,
        },
    }


@router.post("/mark-read")
async def mark_read(
    payload: MarkReadRequestSchema,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not payload.all and not payload.alert_ids:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "VALIDATION_ERROR",
                "message": "Provide either alert_ids or all.",
                "field": None,
            },
        )
    stmt = update(Alert).where(Alert.user_id == current_user.id)
    if not payload.all:
        stmt = stmt.where(Alert.id.in_(payload.alert_ids))
    await db.execute(stmt.values(is_read=True))
    await db.commit()
    return {"success": True, "data": None, "message": "Alerts marked as read."}
