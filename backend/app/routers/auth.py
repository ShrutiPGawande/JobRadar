# Auth routes — register, login, refresh, Google OAuth. Responses use the API-CONTRACTS.md §2 envelope.
import logging
from urllib.parse import urlencode
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.schemas.user import (
    AuthResponseSchema,
    RefreshRequestSchema,
    UserLoginSchema,
    UserReadSchema,
    UserRegisterSchema,
)

logger = logging.getLogger(__name__)
router = APIRouter()

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v3/userinfo"


# --- helpers (no HTTP request/response handling here) ---------------------------------

def _unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": "UNAUTHORIZED", "message": message, "field": None},
    )


async def _get_user_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def _get_user_by_id(db: AsyncSession, sub: object) -> User | None:
    if not sub:
        return None
    try:
        user_id = UUID(str(sub))
    except ValueError:
        return None
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


def _issue_tokens(user: User) -> tuple[str, str]:
    payload = {"sub": str(user.id)}
    return create_access_token(payload), create_refresh_token(payload)


def _auth_data(user: User, access_token: str, refresh_token: str) -> dict:
    return AuthResponseSchema(
        access_token=access_token,
        refresh_token=refresh_token,
        user=UserReadSchema.model_validate(user),
    ).model_dump(mode="json")


async def _google_get_or_create_user(db: AsyncSession, code: str) -> User:
    async with httpx.AsyncClient(timeout=10) as client:
        token_resp = await client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )
        if token_resp.status_code != 200:
            raise _unauthorized("Google authorization failed.")
        google_access = token_resp.json().get("access_token")
        info_resp = await client.get(
            GOOGLE_USERINFO_URL, headers={"Authorization": f"Bearer {google_access}"}
        )
    if info_resp.status_code != 200:
        raise _unauthorized("Failed to fetch Google profile.")
    info = info_resp.json()
    google_id, email = info.get("sub"), info.get("email")
    result = await db.execute(
        select(User).where((User.google_id == google_id) | (User.email == email))
    )
    user = result.scalar_one_or_none()
    if user is None:
        user = User(
            email=email,
            name=info.get("name") or email,
            google_id=google_id,
            avatar_url=info.get("picture"),
            hashed_password=None,
        )
        db.add(user)
    elif user.google_id is None:
        user.google_id = google_id
    await db.commit()
    await db.refresh(user)
    return user


# --- routes ---------------------------------------------------------------------------

@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegisterSchema, db: AsyncSession = Depends(get_db)):
    if await _get_user_by_email(db, payload.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "EMAIL_ALREADY_EXISTS",
                "message": "An account with this email already exists.",
                "field": "email",
            },
        )
    user = User(
        email=payload.email,
        name=payload.name,
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    access_token, refresh_token = _issue_tokens(user)
    logger.info("Registered new user id=%s", user.id)
    return {
        "success": True,
        "data": _auth_data(user, access_token, refresh_token),
        "message": "Account created successfully.",
    }


@router.post("/login")
async def login(payload: UserLoginSchema, db: AsyncSession = Depends(get_db)):
    user = await _get_user_by_email(db, payload.email)
    if (
        user is None
        or user.hashed_password is None
        or not verify_password(payload.password, user.hashed_password)
    ):
        raise _unauthorized("Invalid email or password.")
    if not user.is_active:
        raise _unauthorized("This account is inactive.")
    access_token, refresh_token = _issue_tokens(user)
    return {
        "success": True,
        "data": _auth_data(user, access_token, refresh_token),
        "message": "Login successful.",
    }


@router.post("/refresh")
async def refresh(payload: RefreshRequestSchema, db: AsyncSession = Depends(get_db)):
    data = decode_token(payload.refresh_token)  # raises 401 (enveloped) on failure
    user = await _get_user_by_id(db, data.get("sub"))
    if user is None:
        raise _unauthorized("User not found.")
    access_token = create_access_token({"sub": str(user.id)})
    return {
        "success": True,
        "data": {"access_token": access_token, "token_type": "bearer"},
        "message": "Token refreshed successfully.",
    }


@router.get("/google")
async def google_login():
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "access_type": "offline",
    }
    return RedirectResponse(f"{GOOGLE_AUTH_URL}?{urlencode(params)}")


@router.get("/google/callback")
async def google_callback(code: str = Query(...), db: AsyncSession = Depends(get_db)):
    user = await _google_get_or_create_user(db, code)
    access_token, refresh_token = _issue_tokens(user)
    redirect_url = f"{settings.FRONTEND_URL}/auth/callback?token={access_token}&refresh={refresh_token}"
    return RedirectResponse(redirect_url)
