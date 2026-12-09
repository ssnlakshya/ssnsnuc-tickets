from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import AppError, ConflictError, NotFoundError, UnauthorizedError
from app.core.rbac_constants import ROLE_STUDENT
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    generate_otp_code,
    hash_password,
    sha256_hex,
    verify_password,
    verify_sha256_match,
)
from app.models.identity import (
    EmailVerificationCode,
    InstitutionalEmailDomain,
    RefreshToken,
    Role,
    RolePermission,
    User,
    UserProfile,
    UserRoleAssignment,
)
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    RoleAssignmentSummary,
    TokenPairResponse,
    UserProfileSchema,
    UserResponse,
)
from app.services.audit_service import record_audit_log
from app.services.email_service import send_email_sync
from app.services.email_templates import render_branded_email
from app.services.notification_service import enqueue_notification
from app.services.rbac_service import assign_role_to_user, extract_effective_permissions


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


async def build_user_response(db: AsyncSession, user: User) -> UserResponse:
    stmt = (
        select(User)
        .options(
            selectinload(User.profile),
            selectinload(User.role_assignments)
            .selectinload(UserRoleAssignment.role)
            .selectinload(Role.permissions)
            .selectinload(RolePermission.permission),
        )
        .where(User.id == user.id)
    )
    loaded = (await db.execute(stmt)).scalar_one()
    active_assignments = [ra for ra in loaded.role_assignments if ra.is_active]
    permissions = sorted(extract_effective_permissions(active_assignments))
    roles_summary = [
        RoleAssignmentSummary(
            id=ra.id,
            role_name=ra.role.name,
            organization_id=ra.organization_id,
            event_id=ra.event_id,
            festival_id=ra.festival_id,
            is_active=ra.is_active,
        )
        for ra in active_assignments
        if ra.role
    ]
    profile_schema = None
    if loaded.profile:
        profile_schema = UserProfileSchema(
            full_name=loaded.profile.full_name,
            phone=loaded.profile.phone,
            institution=loaded.profile.institution,
            department=loaded.profile.department,
            year_of_study=loaded.profile.year_of_study,
            roll_number=loaded.profile.roll_number,
            avatar_url=loaded.profile.avatar_url,
        )
    return UserResponse(
        id=loaded.id,
        email=loaded.email,
        is_email_verified=loaded.is_email_verified,
        is_active=loaded.is_active,
        is_suspended=loaded.is_suspended,
        last_login_at=loaded.last_login_at,
        created_at=loaded.created_at,
        profile=profile_schema,
        roles=roles_summary,
        permissions=permissions,
    )


async def _issue_otp(db: AsyncSession, user: User, purpose: str, *, enforce_cooldown: bool = False) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    if enforce_cooldown:
        latest = (
            await db.execute(
                select(EmailVerificationCode)
                .where(
                    EmailVerificationCode.user_id == user.id,
                    EmailVerificationCode.purpose == purpose,
                )
                .order_by(EmailVerificationCode.created_at.desc())
            )
        ).scalars().first()
        if latest and (now - _ensure_utc(latest.created_at)).total_seconds() < settings.OTP_RESEND_COOLDOWN_SECONDS:
            raise AppError(
                "OTP_RESEND_COOLDOWN",
                f"Please wait {settings.OTP_RESEND_COOLDOWN_SECONDS} seconds before requesting a new OTP.",
                status_code=429,
            )

    await db.execute(
        update(EmailVerificationCode)
        .where(
            EmailVerificationCode.user_id == user.id,
            EmailVerificationCode.purpose == purpose,
            EmailVerificationCode.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    otp = generate_otp_code(6)
    record = EmailVerificationCode(
        user_id=user.id,
        purpose=purpose,
        code_hash=sha256_hex(otp),
        expires_at=now + timedelta(seconds=settings.OTP_EXPIRY_SECONDS),
    )
    db.add(record)
    await db.flush()

    subject = "Verify your SSN SNUC Tickets email" if purpose == "VERIFY_EMAIL" else "Reset your SSN SNUC Tickets password"
    headline = "Email Verification Code" if purpose == "VERIFY_EMAIL" else "Password Reset Code"
    mins = max(1, settings.OTP_EXPIRY_SECONDS // 60)
    plain_text, body_html = render_branded_email(
        subject=subject,
        headline=headline,
        body_paragraphs=[
            f"Your 6-digit verification code is: {otp}",
            f"This code expires in {mins} minutes. Never share this code with anyone.",
        ],
    )
    send_email_sync(user.email, subject, plain_text, body_html)
    return otp


async def register_student(db: AsyncSession, payload: RegisterRequest) -> tuple[User, str]:
    normalized_email = payload.email.strip().lower()
    existing = (await db.execute(select(User).where(User.email == normalized_email))).scalar_one_or_none()
    if existing:
        raise ConflictError("An account with this email already exists.", code="EMAIL_ALREADY_REGISTERED")

    # Validate institutional domain if user claims SSN or SNUC and active domains are configured
    email_domain = normalized_email.split("@")[-1]
    if payload.institution in {"SSN", "SNUC"}:
        active_domains = list(
            (await db.execute(select(InstitutionalEmailDomain).where(InstitutionalEmailDomain.is_active.is_(True)))).scalars().all()
        )
        if active_domains:
            matching = [d for d in active_domains if d.domain.lower() == email_domain and d.institution == payload.institution]
            if not matching:
                raise AppError(
                    "INSTITUTIONAL_DOMAIN_MISMATCH",
                    f"Email domain '{email_domain}' is not configured for {payload.institution}. Select EXTERNAL or use an institutional email.",
                )

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        is_email_verified=False,
        is_active=True,
        is_suspended=False,
    )
    db.add(user)
    await db.flush()

    profile = UserProfile(
        user_id=user.id,
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip() if payload.phone else None,
        institution=payload.institution,
        department=payload.department,
        year_of_study=payload.year_of_study,
        roll_number=payload.roll_number,
    )
    db.add(profile)
    await db.flush()

    # Public registration is strictly locked to STUDENT role
    await assign_role_to_user(db, user_id=user.id, role_name=ROLE_STUDENT, assigned_by=None)
    otp = await _issue_otp(db, user, "VERIFY_EMAIL")
    await record_audit_log(
        db,
        action="USER_REGISTERED",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
        after_json={"email": normalized_email, "institution": payload.institution},
    )
    await db.commit()
    return user, otp


async def verify_email_otp(db: AsyncSession, email: str, otp: str) -> User:
    settings = get_settings()
    normalized_email = email.strip().lower()
    user = (await db.execute(select(User).where(User.email == normalized_email))).scalar_one_or_none()
    if not user:
        raise NotFoundError("Account not found.")

    now = datetime.now(timezone.utc)
    stmt = (
        select(EmailVerificationCode)
        .where(
            EmailVerificationCode.user_id == user.id,
            EmailVerificationCode.purpose == "VERIFY_EMAIL",
            EmailVerificationCode.consumed_at.is_(None),
        )
        .order_by(EmailVerificationCode.created_at.desc())
    )
    code_row = (await db.execute(stmt)).scalar_one_or_none()
    if not code_row or _ensure_utc(code_row.expires_at) < now:
        raise AppError("OTP_EXPIRED", "Verification code is invalid or expired.")
    if code_row.attempts >= settings.OTP_MAX_ATTEMPTS:
        raise AppError("OTP_LOCKED", "Maximum OTP attempts exceeded. Please request a new code.")

    if not verify_sha256_match(otp, code_row.code_hash):
        code_row.attempts += 1
        await db.commit()
        raise AppError("OTP_INVALID", "Incorrect verification code.")

    code_row.consumed_at = now
    first_verify = not user.is_email_verified
    user.is_email_verified = True
    if first_verify:
        await enqueue_notification(
            db,
            user_id=user.id,
            recipient_email=user.email,
            event_type="AUTH_WELCOME",
            template_id="AUTH_WELCOME",
            title="Welcome to SSN SNUC Tickets",
            subject="Welcome to SSN SNUC Tickets",
            body_paragraphs=[
                "Your email has been verified and your student account is now active.",
                "Browse upcoming SSN & SNUC events, register in one tap, and access your digital QR passes.",
            ],
            dedup_key=f"welcome:{user.id}",
        )
    await record_audit_log(
        db,
        action="USER_EMAIL_VERIFIED",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
    )
    await db.commit()
    return user


async def resend_otp(db: AsyncSession, email: str, purpose: str) -> Optional[str]:
    normalized_email = email.strip().lower()
    user = (await db.execute(select(User).where(User.email == normalized_email))).scalar_one_or_none()
    if not user:
        return None
    otp = await _issue_otp(db, user, purpose, enforce_cooldown=True)
    await db.commit()
    return otp


async def _mint_token_pair(
    db: AsyncSession,
    user: User,
    *,
    family_id: Optional[UUID] = None,
    parent_token_id: Optional[UUID] = None,
    device_info: Optional[str] = None,
) -> TokenPairResponse:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    fam = family_id or uuid4()
    raw_refresh = generate_opaque_token(48)
    refresh_row = RefreshToken(
        user_id=user.id,
        token_hash=sha256_hex(raw_refresh),
        family_id=fam,
        parent_token_id=parent_token_id,
        device_info=device_info,
        expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(refresh_row)
    await db.flush()

    access_token = create_access_token(user.id, session_family_id=fam)
    user_resp = await build_user_response(db, user)
    return TokenPairResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in_seconds=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=user_resp,
    )


async def login_user(db: AsyncSession, payload: LoginRequest) -> TokenPairResponse:
    normalized_email = payload.email.strip().lower()
    user = (await db.execute(select(User).where(User.email == normalized_email))).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise UnauthorizedError("Invalid email or password.", code="INVALID_CREDENTIALS")
    if not user.is_active:
        raise UnauthorizedError("Account is inactive.", code="ACCOUNT_INACTIVE")
    if user.is_suspended:
        raise UnauthorizedError(user.suspension_reason or "Account is suspended.", code="ACCOUNT_SUSPENDED")
    if not user.is_email_verified:
        raise AppError("EMAIL_NOT_VERIFIED", "Please verify your email address with the OTP sent to you.", status_code=403)

    user.last_login_at = datetime.now(timezone.utc)
    pair = await _mint_token_pair(db, user, device_info=payload.device_info)
    await record_audit_log(
        db,
        action="USER_LOGIN",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
    )
    await db.commit()
    return pair


async def rotate_refresh_token(db: AsyncSession, raw_refresh_token: str, device_info: Optional[str] = None) -> TokenPairResponse:
    now = datetime.now(timezone.utc)
    token_hash = sha256_hex(raw_refresh_token)
    row = (await db.execute(select(RefreshToken).where(RefreshToken.token_hash == token_hash))).scalar_one_or_none()
    if not row:
        raise UnauthorizedError("Invalid refresh token.", code="INVALID_REFRESH_TOKEN")

    if row.revoked_at is not None:
        # Refresh token reuse detected -> revoke entire token family!
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == row.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await db.commit()
        raise UnauthorizedError("Refresh token reuse detected. All sessions in this family have been revoked.", code="TOKEN_REUSE_DETECTED")

    if _ensure_utc(row.expires_at) < now:
        raise UnauthorizedError("Refresh token expired.", code="REFRESH_TOKEN_EXPIRED")

    user = (await db.execute(select(User).where(User.id == row.user_id))).scalar_one_or_none()
    if not user or not user.is_active or user.is_suspended:
        raise UnauthorizedError("User account is unavailable.", code="ACCOUNT_UNAVAILABLE")

    row.revoked_at = now
    pair = await _mint_token_pair(
        db,
        user,
        family_id=row.family_id,
        parent_token_id=row.id,
        device_info=device_info or row.device_info,
    )
    await db.commit()
    return pair


async def logout_session(db: AsyncSession, raw_refresh_token: str, user_id: UUID) -> None:
    now = datetime.now(timezone.utc)
    token_hash = sha256_hex(raw_refresh_token)
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.token_hash == token_hash, RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    await db.commit()


async def logout_all_devices(db: AsyncSession, user_id: UUID) -> None:
    now = datetime.now(timezone.utc)
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    await record_audit_log(
        db,
        action="USER_LOGOUT_ALL",
        entity_type="user",
        entity_id=str(user_id),
        actor_user_id=user_id,
    )
    await db.commit()


async def reset_password_with_otp(db: AsyncSession, email: str, otp: str, new_password: str) -> None:
    normalized_email = email.strip().lower()
    user = (await db.execute(select(User).where(User.email == normalized_email))).scalar_one_or_none()
    if not user:
        raise NotFoundError("Account not found.")

    now = datetime.now(timezone.utc)
    stmt = (
        select(EmailVerificationCode)
        .where(
            EmailVerificationCode.user_id == user.id,
            EmailVerificationCode.purpose == "RESET_PASSWORD",
            EmailVerificationCode.consumed_at.is_(None),
        )
        .order_by(EmailVerificationCode.created_at.desc())
    )
    code_row = (await db.execute(stmt)).scalar_one_or_none()
    if not code_row or _ensure_utc(code_row.expires_at) < now:
        raise AppError("OTP_EXPIRED", "Password reset OTP is invalid or expired.")
    if code_row.attempts >= 5:
        raise AppError("OTP_LOCKED", "Maximum OTP attempts exceeded.")
    if not verify_sha256_match(otp, code_row.code_hash):
        code_row.attempts += 1
        await db.commit()
        raise AppError("OTP_INVALID", "Incorrect reset OTP.")

    code_row.consumed_at = now
    user.password_hash = hash_password(new_password)
    # Revoke all existing sessions on password reset
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    await record_audit_log(
        db,
        action="USER_PASSWORD_RESET",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
    )
    await db.commit()
