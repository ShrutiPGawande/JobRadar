# Profile routes — GET/PUT /profile. Responses use the API-CONTRACTS.md §2 envelope.
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.user_profile import UserProfile
from app.schemas.profile import FullProfileResponseSchema, ProfileFieldsSchema, ProfileUpdateSchema

router = APIRouter()


# --- helpers --------------------------------------------------------------------------

async def _load_user_with_profile(db: AsyncSession, user_id: UUID) -> User:
    """Fetch the user with its profile eagerly loaded (never lazy-loaded under async)."""
    result = await db.execute(
        select(User).options(selectinload(User.profile)).where(User.id == user_id)
    )
    return result.scalar_one()


def _profile_response(user: User) -> dict:
    return FullProfileResponseSchema.model_validate(user).model_dump(mode="json")


def _apply_user_fields(user: User, payload: ProfileUpdateSchema) -> None:
    if payload.name is not None:
        user.name = payload.name
    if payload.alert_threshold is not None:
        user.alert_threshold = payload.alert_threshold
    if payload.email_alerts is not None:
        user.email_alerts = payload.email_alerts


def _apply_profile_fields(db: AsyncSession, user: User, fields: ProfileFieldsSchema) -> None:
    profile = user.profile
    if profile is None:
        profile = UserProfile(user_id=user.id)
        db.add(profile)
        user.profile = profile
    for name, value in fields.model_dump(exclude_unset=True).items():
        setattr(profile, name, value)
    profile.is_complete = bool(profile.skills) and bool(profile.target_roles)


# --- routes ---------------------------------------------------------------------------

@router.get("")
async def get_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user = await _load_user_with_profile(db, current_user.id)
    return {
        "success": True,
        "data": _profile_response(user),
        "message": "Profile retrieved successfully.",
    }


@router.put("")
async def update_profile(
    payload: ProfileUpdateSchema,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user = await _load_user_with_profile(db, current_user.id)
    _apply_user_fields(user, payload)
    if payload.profile is not None:
        _apply_profile_fields(db, user, payload.profile)
    await db.commit()
    user = await _load_user_with_profile(db, user.id)
    return {
        "success": True,
        "data": _profile_response(user),
        "message": "Profile updated successfully.",
    }
