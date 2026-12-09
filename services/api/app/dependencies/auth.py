from typing import Optional
from uuid import UUID

import jwt
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token, verify_password
from app.models.identity import User
from app.services.rbac_service import require_scoped_permission

bearer_scheme = HTTPBearer(auto_error=False)

ACCESS_COOKIE_NAME = "ssnsnuc_access_token"
REFRESH_COOKIE_NAME = "ssnsnuc_refresh_token"
CSRF_COOKIE_NAME = "ssnsnuc_csrf_token"
_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    raw_token: Optional[str] = None
    via_cookie = False

    if credentials and credentials.scheme.lower() == "bearer":
        raw_token = credentials.credentials
    else:
        cookie_tok = request.cookies.get(ACCESS_COOKIE_NAME)
        if cookie_tok:
            raw_token = cookie_tok
            via_cookie = True

    if not raw_token:
        raise UnauthorizedError("Authentication required.")

    if via_cookie and request.method.upper() in _UNSAFE_METHODS:
        csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
        csrf_header = request.headers.get("X-CSRF-Token")
        if not csrf_cookie or not csrf_header or csrf_cookie != csrf_header:
            raise ForbiddenError("CSRF token missing or invalid.", code="CSRF_VALIDATION_FAILED")

    try:
        payload = decode_access_token(raw_token)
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
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> Optional[User]:
    if not credentials and not request.cookies.get(ACCESS_COOKIE_NAME):
        return None
    try:
        return await get_current_user(request, credentials, db)
    except (UnauthorizedError, ForbiddenError):
        return None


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
