from typing import Optional
from uuid import UUID

import jwt
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token, verify_password
from app.models.identity import User
from app.services.rbac_service import require_scoped_permission

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing Bearer token.")

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.PyJWTError:
        raise UnauthorizedError("Invalid or expired access token.", code="INVALID_ACCESS_TOKEN")

    if payload.get("type") != "access" or not payload.get("sub"):
        raise UnauthorizedError("Invalid token type.", code="INVALID_ACCESS_TOKEN")

    try:
        user_id = UUID(payload["sub"])
    except ValueError:
        raise UnauthorizedError("Invalid token subject.")

    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user or not user.is_active:
        raise UnauthorizedError("Account not found or inactive.")
    if user.is_suspended:
        raise ForbiddenError(user.suspension_reason or "Account is suspended.", code="ACCOUNT_SUSPENDED")
    return user


async def get_optional_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> Optional[User]:
    if not credentials:
        return None
    return await get_current_user(credentials, db)


def require_permission(permission_code: str):
    """Dependency factory enforcing a global or any-scope permission check."""

    async def _checker(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        await require_scoped_permission(db, current_user.id, permission_code)
        return current_user

    return _checker


async def require_reauth_password(
    x_reauth_password: Optional[str] = Header(default=None, alias="X-Reauth-Password"),
    current_user: User = Depends(get_current_user),
) -> User:
    if not x_reauth_password or not verify_password(x_reauth_password, current_user.password_hash):
        raise ForbiddenError(
            "Sensitive operation requires valid password re-authentication via X-Reauth-Password header.",
            code="REAUTH_REQUIRED",
        )
    return current_user
