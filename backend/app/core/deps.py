# Shared FastAPI dependencies — get_current_user resolves the JWT bearer to a User (Source: ARCH.md §3.4/§8).
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_token
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


def _unauthorized(message: str = "Could not validate credentials") -> HTTPException:
    """401 in the API-CONTRACTS.md §2 envelope shape (carried as HTTPException.detail)."""
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": "UNAUTHORIZED", "message": message, "field": None},
    )


async def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not token:
        raise _unauthorized("Not authenticated.")
    payload = decode_token(token)  # raises 401 (enveloped) on invalid/expired token
    sub = payload.get("sub")
    if not sub:
        raise _unauthorized()
    try:
        user_id = UUID(str(sub))
    except ValueError:
        raise _unauthorized()
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise _unauthorized()
    return user
