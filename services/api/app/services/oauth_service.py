import base64
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlencode
from uuid import UUID

import httpx
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import AppError, UnauthorizedError
from app.core.rbac_constants import ROLE_STUDENT
from app.core.security import hash_password, verify_password
from app.models.identity import InstitutionalEmailDomain, OAuthAccount, User, UserProfile
from app.services.audit_service import record_audit_log
from app.services.auth_service import _mint_token_pair
from app.services.notification_service import enqueue_notification
from app.services.rbac_service import assign_role_to_user, get_user_role_assignments


def _pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def create_google_authorization_url() -> dict:
    settings = get_settings()
    if not settings.GOOGLE_OAUTH_ENABLED:
        raise AppError(
            "GOOGLE_OAUTH_DISABLED",
            "Google Sign-In is disabled on this environment.",
            status_code=503,
        )
    if not settings.GOOGLE_CLIENT_ID:
        raise AppError(
            "GOOGLE_OAUTH_NOT_CONFIGURED",
            "Google Sign-In is not configured on this environment (missing GOOGLE_CLIENT_ID).",
            status_code=503,
        )

    nonce = secrets.token_urlsafe(16)
    code_verifier = secrets.token_urlsafe(48)
    now = datetime.now(timezone.utc)
    state_jwt = jwt.encode(
        {
            "purpose": "google_oauth_state",
            "nonce": nonce,
            "cv": code_verifier,
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=10)).timestamp()),
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )

    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state_jwt,
        "nonce": nonce,
        "code_challenge": _pkce_challenge(code_verifier),
        "code_challenge_method": "S256",
        "access_type": "online",
        "prompt": "select_account",
    }
    return {
        "authorization_url": f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}",
        "state": state_jwt,
    }


def validate_oauth_state(state_token: str) -> dict:
    settings = get_settings()
    try:
        data = jwt.decode(state_token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.PyJWTError:
        raise UnauthorizedError("Invalid or expired OAuth state.", code="INVALID_OAUTH_STATE")
    if data.get("purpose") != "google_oauth_state":
        raise UnauthorizedError("Invalid OAuth state purpose.", code="INVALID_OAUTH_STATE")
    return data


async def exchange_google_code_and_verify(code: str, state_data: dict) -> dict:
    settings = get_settings()
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        raise AppError("GOOGLE_OAUTH_NOT_CONFIGURED", "Google OAuth client credentials missing.", status_code=503)

    async with httpx.AsyncClient(timeout=10) as client:
        token_resp = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
                "code_verifier": state_data.get("cv", ""),
            },
        )
        if token_resp.status_code != 200:
            raise UnauthorizedError("Failed to exchange Google authorization code.", code="GOOGLE_TOKEN_EXCHANGE_FAILED")
        token_json = token_resp.json()
        id_token = token_json.get("id_token")
        if not id_token:
            raise UnauthorizedError("Google response did not include an id_token.", code="INVALID_GOOGLE_TOKEN")

        info_resp = await client.get("https://oauth2.googleapis.com/tokeninfo", params={"id_token": id_token})
        if info_resp.status_code != 200:
            raise UnauthorizedError("Invalid Google ID token.", code="INVALID_GOOGLE_TOKEN")
        claims = info_resp.json()

    return validate_google_claims(claims, expected_nonce=state_data.get("nonce"))


def validate_google_claims(claims: dict, *, expected_nonce: Optional[str] = None) -> dict:
    settings = get_settings()
    if claims.get("aud") != settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_ID:
        raise UnauthorizedError("Google token audience mismatch.", code="INVALID_GOOGLE_TOKEN")
    iss = claims.get("iss")
    if iss not in {"accounts.google.com", "https://accounts.google.com"}:
        raise UnauthorizedError("Invalid Google token issuer.", code="INVALID_GOOGLE_TOKEN")
    if str(claims.get("email_verified")).lower() != "true":
        raise UnauthorizedError("Google account email must be verified.", code="GOOGLE_EMAIL_UNVERIFIED")
    if expected_nonce and claims.get("nonce") and claims.get("nonce") != expected_nonce:
        raise UnauthorizedError("Google token nonce mismatch.", code="INVALID_GOOGLE_TOKEN")
    exp = claims.get("exp")
    if exp is not None and int(exp) < int(datetime.now(timezone.utc).timestamp()):
        raise UnauthorizedError("Google token has expired.", code="GOOGLE_TOKEN_EXPIRED")
    if not claims.get("sub") or not claims.get("email"):
        raise UnauthorizedError("Missing subject or email in Google claims.", code="INVALID_GOOGLE_TOKEN")
    return claims


async def _resolve_institution_for_email(db: AsyncSession, email: str) -> str:
    domain = email.split("@")[-1].lower()
    dom_row = (
        await db.execute(
            select(InstitutionalEmailDomain).where(
                InstitutionalEmailDomain.domain == domain,
                InstitutionalEmailDomain.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    return dom_row.institution if dom_row else "EXTERNAL"


async def authenticate_google_claims(db: AsyncSession, claims: dict, *, device_info: Optional[str] = None) -> dict:
    """
    Authenticate verified Google claims:
    - Existing linked OAuthAccount -> log in preserving all roles & bookings.
    - Existing User with matching email (unlinked):
      - If privileged role held (ADMIN, CLUB_MEMBER, SUPER_ADMIN) -> require password verification via link_token!
      - If STUDENT-only and email verified -> safely link OAuthAccount and log in.
    - New user -> create STUDENT account + profile + enqueue Welcome email once.
    NEVER trusts or elevates roles from Google.
    """
    sub = str(claims["sub"])
    email = str(claims["email"]).strip().lower()
    full_name = str(claims.get("name") or email.split("@")[0])

    oauth_row = (
        await db.execute(
            select(OAuthAccount).where(OAuthAccount.provider == "google", OAuthAccount.provider_subject == sub)
        )
    ).scalar_one_or_none()
    if oauth_row:
        user = (await db.execute(select(User).where(User.id == oauth_row.user_id))).scalar_one()
        if not user.is_active or user.is_suspended:
            raise UnauthorizedError("Account is inactive or suspended.", code="ACCOUNT_UNAVAILABLE")
        user.last_login_at = datetime.now(timezone.utc)
        pair = await _mint_token_pair(db, user, device_info=device_info)
        await db.commit()
        return {"status": "LOGGED_IN", "tokens": pair.model_dump()}

    existing_user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if existing_user:
        if not existing_user.is_active or existing_user.is_suspended:
            raise UnauthorizedError("Account is inactive or suspended.", code="ACCOUNT_UNAVAILABLE")

        assignments = await get_user_role_assignments(db, existing_user.id)
        role_names = {a.role.name for a in assignments if a.role}
        has_privileged = bool(role_names - {ROLE_STUDENT})
        if has_privileged or not existing_user.is_email_verified:
            # Never auto-link privileged or unverified accounts by email match alone!
            settings = get_settings()
            now = datetime.now(timezone.utc)
            link_token = jwt.encode(
                {
                    "purpose": "google_link_reauth",
                    "uid": str(existing_user.id),
                    "sub": sub,
                    "email": email,
                    "exp": int((now + timedelta(minutes=10)).timestamp()),
                },
                settings.JWT_SECRET_KEY,
                algorithm=settings.JWT_ALGORITHM,
            )
            return {
                "status": "LINK_VERIFICATION_REQUIRED",
                "message": "Existing account requires password confirmation to link Google Sign-In.",
                "link_token": link_token,
                "email": email,
            }

        db.add(OAuthAccount(user_id=existing_user.id, provider="google", provider_subject=sub, email=email))
        existing_user.last_login_at = datetime.now(timezone.utc)
        await record_audit_log(
            db,
            action="GOOGLE_ACCOUNT_LINKED",
            entity_type="user",
            entity_id=str(existing_user.id),
            actor_user_id=existing_user.id,
        )
        pair = await _mint_token_pair(db, existing_user, device_info=device_info)
        await db.commit()
        return {"status": "LOGGED_IN", "tokens": pair.model_dump()}

    # Create brand new STUDENT account (only for permitted student email domains)
    settings = get_settings()
    domain = email.split("@")[-1].lower()
    inst = await _resolve_institution_for_email(db, email)
    allowed_domains = set(settings.allowed_student_domains_list)
    if allowed_domains and domain not in allowed_domains and inst == "EXTERNAL":
        raise AppError(
            "STUDENT_EMAIL_DOMAIN_NOT_ALLOWED",
            f"Student registration is currently restricted to {', '.join(sorted(allowed_domains))}.",
            status_code=400,
        )
    user = User(
        email=email,
        password_hash=hash_password(secrets.token_urlsafe(32)),
        is_email_verified=True,
        is_institutionally_verified=(inst in {"SSN", "SNUC"}),
        is_active=True,
        is_suspended=False,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    await db.flush()
    db.add(UserProfile(user_id=user.id, full_name=full_name, institution=inst))
    db.add(OAuthAccount(user_id=user.id, provider="google", provider_subject=sub, email=email))
    await assign_role_to_user(db, user_id=user.id, role_name=ROLE_STUDENT, assigned_by=None)
    await enqueue_notification(
        db,
        user_id=user.id,
        recipient_email=email,
        event_type="AUTH_WELCOME",
        template_id="AUTH_WELCOME",
        title="Welcome to SSN SNUC Tickets",
        subject="Welcome to SSN SNUC Tickets",
        body_paragraphs=[
            f"Hi {full_name}, your SSN SNUC Tickets student account is ready via Google Sign-In.",
            "Discover campus clubs, free events, workshops, and Instincts festival passes.",
        ],
        dedup_key=f"welcome:{user.id}",
    )
    await record_audit_log(
        db,
        action="USER_REGISTERED_GOOGLE",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
        after_json={"email": email, "institution": inst},
    )
    pair = await _mint_token_pair(db, user, device_info=device_info)
    await db.commit()
    return {"status": "LOGGED_IN", "tokens": pair.model_dump()}


async def confirm_google_account_link(db: AsyncSession, link_token: str, password: str, device_info: Optional[str] = None) -> dict:
    settings = get_settings()
    try:
        data = jwt.decode(link_token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.PyJWTError:
        raise UnauthorizedError("Invalid or expired link token.")
    if data.get("purpose") != "google_link_reauth":
        raise UnauthorizedError("Invalid link token purpose.")

    user = (await db.execute(select(User).where(User.id == UUID(data["uid"])))).scalar_one_or_none()
    if not user or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Incorrect password for account linking.", code="INVALID_CREDENTIALS")

    db.add(OAuthAccount(user_id=user.id, provider="google", provider_subject=data["sub"], email=data["email"]))
    user.is_email_verified = True
    user.last_login_at = datetime.now(timezone.utc)
    await record_audit_log(
        db,
        action="GOOGLE_ACCOUNT_LINKED_WITH_REAUTH",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
    )
    pair = await _mint_token_pair(db, user, device_info=device_info)
    await db.commit()
    return {"status": "LOGGED_IN", "tokens": pair.model_dump()}
