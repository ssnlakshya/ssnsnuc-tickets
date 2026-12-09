from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import AppError, ConflictError, NotFoundError, UnauthorizedError
from app.core.rbac_constants import ROLE_ADMIN, ROLE_CLUB_MEMBER, ROLE_STUDENT, ROLE_SUPER_ADMIN
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    generate_otp_code,
    hash_password,
    hmac_otp_hex,
    sha256_hex,
    verify_hmac_otp,
    verify_password,
    verify_sha256_match,
)
from app.models.identity import (
    EmailVerificationChallenge,
    EmailVerificationCode,
    InstitutionalEmailDomain,
    RefreshToken,
    RegistrationAuthorization,
    Role,
    RolePermission,
    User,
    UserProfile,
    UserRoleAssignment,
)
from app.models.organization import ClubMemberInvitation, Organization, OrganizationMember
from app.schemas.auth import (
    CompleteRegistrationRequest,
    LoginRequest,
    RegistrationAuthorizationResponse,
    RoleAssignmentSummary,
    TokenPairResponse,
    UserMembershipSummary,
    UserProfileSchema,
    UserResponse,
    WorkspaceAvailability,
)
from app.services.audit_service import record_audit_log
from app.services.email_service import send_priority_email_async
from app.services.email_templates import render_otp_email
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
    role_names = {r.role_name for r in roles_summary}

    membership_rows = (
        await db.execute(
            select(OrganizationMember, Organization)
            .join(Organization, OrganizationMember.organization_id == Organization.id)
            .where(
                OrganizationMember.user_id == loaded.id,
                OrganizationMember.is_active.is_(True),
            )
            .order_by(Organization.name.asc())
        )
    ).all()
    memberships = [
        UserMembershipSummary(
            organization_id=org.id,
            organization_name=org.name,
            organization_slug=org.slug,
            role_title=mem.role_title,
        )
        for mem, org in membership_rows
    ]

    is_super_admin = ROLE_SUPER_ADMIN in role_names
    is_admin = ROLE_ADMIN in role_names
    is_member = ROLE_CLUB_MEMBER in role_names
    default_route = "/super-admin" if is_super_admin else ("/admin" if is_admin else "/")
    workspaces = WorkspaceAvailability(
        student=True,
        operations=is_super_admin or is_admin or is_member or bool(memberships),
        admin=is_super_admin or is_admin,
        super_admin=is_super_admin,
        default_route=default_route,
    )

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
        username=loaded.username,
        is_email_verified=loaded.is_email_verified,
        is_institutionally_verified=loaded.is_institutionally_verified,
        must_change_password=loaded.must_change_password,
        is_active=loaded.is_active,
        is_suspended=loaded.is_suspended,
        last_login_at=loaded.last_login_at,
        created_at=loaded.created_at,
        profile=profile_schema,
        roles=roles_summary,
        permissions=permissions,
        memberships=memberships,
        workspaces=workspaces,
    )


async def _is_allowed_student_domain(db: AsyncSession, email_domain: str) -> tuple[bool, bool]:
    """Returns (is_allowed_for_registration, is_institutional_domain)."""
    settings = get_settings()
    inst_row = (
        await db.execute(
            select(InstitutionalEmailDomain).where(
                InstitutionalEmailDomain.domain == email_domain,
                InstitutionalEmailDomain.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    allowed = set(settings.allowed_student_domains_list)
    if email_domain in allowed:
        return True, bool(inst_row)
    return False, bool(inst_row)


async def _issue_challenge_otp(
    db: AsyncSession,
    *,
    email: str,
    purpose: str,
    ip_address: Optional[str] = None,
    enforce_cooldown: bool = True,
) -> EmailVerificationChallenge:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    norm_email = email.strip().lower()

    if enforce_cooldown:
        latest = (
            await db.execute(
                select(EmailVerificationChallenge)
                .where(
                    EmailVerificationChallenge.email == norm_email,
                    EmailVerificationChallenge.purpose == purpose,
                )
                .order_by(EmailVerificationChallenge.created_at.desc())
            )
        ).scalars().first()
        if latest and (now - _ensure_utc(latest.created_at)).total_seconds() < settings.OTP_RESEND_COOLDOWN_SECONDS:
            raise AppError(
                "OTP_RESEND_COOLDOWN",
                f"Please wait {settings.OTP_RESEND_COOLDOWN_SECONDS} seconds before requesting a new OTP.",
                status_code=429,
            )

    hour_ago = now - timedelta(hours=1)
    email_hour_count = int(
        (
            await db.execute(
                select(func.count())
                .select_from(EmailVerificationChallenge)
                .where(
                    EmailVerificationChallenge.email == norm_email,
                    EmailVerificationChallenge.purpose == purpose,
                    EmailVerificationChallenge.created_at >= hour_ago,
                )
            )
        ).scalar_one()
        or 0
    )
    if email_hour_count >= settings.OTP_MAX_RESENDS_PER_HOUR:
        raise AppError(
            "OTP_RATE_LIMITED",
            "Too many verification code requests for this email. Please try again later.",
            status_code=429,
        )

    if ip_address:
        ip_hour_count = int(
            (
                await db.execute(
                    select(func.count())
                    .select_from(EmailVerificationChallenge)
                    .where(
                        EmailVerificationChallenge.ip_address == ip_address,
                        EmailVerificationChallenge.purpose == purpose,
                        EmailVerificationChallenge.created_at >= hour_ago,
                    )
                )
            ).scalar_one()
            or 0
        )
        if ip_hour_count >= max(settings.OTP_MAX_RESENDS_PER_HOUR * 3, 15):
            raise AppError(
                "OTP_RATE_LIMITED",
                "Too many verification code requests from this network. Please try again later.",
                status_code=429,
            )

    # Invalidate previous unconsumed challenges for same email & purpose
    await db.execute(
        update(EmailVerificationChallenge)
        .where(
            EmailVerificationChallenge.email == norm_email,
            EmailVerificationChallenge.purpose == purpose,
            EmailVerificationChallenge.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )

    otp = generate_otp_code(settings.OTP_LENGTH)
    challenge = EmailVerificationChallenge(
        email=norm_email,
        purpose=purpose,
        otp_hmac=hmac_otp_hex(norm_email, purpose, otp),
        ip_address=ip_address,
        expires_at=now + timedelta(seconds=settings.OTP_EXPIRY_SECONDS),
    )
    db.add(challenge)
    await db.flush()

    subject, plain_text, body_html = render_otp_email(
        otp=otp,
        expiry_seconds=settings.OTP_EXPIRY_SECONDS,
        purpose=purpose,
    )
    ok, err = await send_priority_email_async(norm_email, subject, plain_text, body_html)
    if not ok:
        await db.rollback()
        raise AppError(
            "SMTP_DELIVERY_FAILED",
            err or "Could not send verification email right now. Please try again shortly.",
            status_code=503,
        )

    return challenge


async def request_student_registration_otp(
    db: AsyncSession,
    email: str,
    *,
    ip_address: Optional[str] = None,
) -> None:
    norm_email = email.strip().lower()
    email_domain = norm_email.split("@")[-1]
    allowed, _ = await _is_allowed_student_domain(db, email_domain)
    if not allowed:
        allowed_list = ", ".join(get_settings().allowed_student_domains_list)
        raise AppError(
            "STUDENT_EMAIL_DOMAIN_NOT_ALLOWED",
            f"Please register using an allowed student email domain ({allowed_list}).",
            status_code=400,
        )

    existing = (await db.execute(select(User).where(User.email == norm_email))).scalar_one_or_none()
    if existing:
        raise ConflictError("An account with this email already exists. Please sign in.", code="EMAIL_ALREADY_REGISTERED")

    await _issue_challenge_otp(
        db,
        email=norm_email,
        purpose="REGISTER_STUDENT",
        ip_address=ip_address,
        enforce_cooldown=True,
    )
    await db.commit()


async def verify_student_registration_otp(
    db: AsyncSession,
    email: str,
    otp: str,
) -> RegistrationAuthorizationResponse:
    settings = get_settings()
    norm_email = email.strip().lower()
    now = datetime.now(timezone.utc)

    stmt = (
        select(EmailVerificationChallenge)
        .where(
            EmailVerificationChallenge.email == norm_email,
            EmailVerificationChallenge.purpose == "REGISTER_STUDENT",
            EmailVerificationChallenge.consumed_at.is_(None),
        )
        .order_by(EmailVerificationChallenge.created_at.desc())
        .with_for_update()
    )
    challenge = (await db.execute(stmt)).scalars().first()
    if not challenge or _ensure_utc(challenge.expires_at) < now:
        raise AppError("OTP_EXPIRED", "Verification code is invalid or expired.")
    if challenge.attempts >= settings.OTP_MAX_ATTEMPTS:
        raise AppError("OTP_LOCKED", "Maximum OTP attempts exceeded. Please request a new code.")

    if not verify_hmac_otp(norm_email, "REGISTER_STUDENT", otp.strip(), challenge.otp_hmac):
        challenge.attempts += 1
        await db.commit()
        raise AppError("OTP_INVALID", "Incorrect verification code.")

    challenge.consumed_at = now

    raw_reg_token = generate_opaque_token(32)
    reg_auth = RegistrationAuthorization(
        email=norm_email,
        token_hash=sha256_hex(raw_reg_token),
        challenge_id=challenge.id,
        expires_at=now + timedelta(seconds=settings.REGISTRATION_TOKEN_EXPIRY_SECONDS),
    )
    db.add(reg_auth)
    await db.commit()

    return RegistrationAuthorizationResponse(
        registration_token=raw_reg_token,
        email=norm_email,
        expires_in_seconds=settings.REGISTRATION_TOKEN_EXPIRY_SECONDS,
    )


async def complete_student_registration(
    db: AsyncSession,
    payload: CompleteRegistrationRequest,
) -> TokenPairResponse:
    if payload.confirm_password is not None and payload.password != payload.confirm_password:
        raise AppError("PASSWORD_MISMATCH", "Password and confirm password do not match.")

    now = datetime.now(timezone.utc)
    token_hash = sha256_hex(payload.registration_token.strip())
    reg_auth = (
        await db.execute(
            select(RegistrationAuthorization)
            .where(RegistrationAuthorization.token_hash == token_hash)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if not reg_auth or reg_auth.consumed_at is not None or _ensure_utc(reg_auth.expires_at) < now:
        raise AppError(
            "REGISTRATION_AUTHORIZATION_INVALID",
            "Your email verification session has expired or was already used. Please verify your email again.",
        )

    norm_email = reg_auth.email.strip().lower()
    existing = (await db.execute(select(User).where(User.email == norm_email))).scalar_one_or_none()
    if existing:
        raise ConflictError("An account with this email already exists.", code="EMAIL_ALREADY_REGISTERED")

    email_domain = norm_email.split("@")[-1]
    _, is_inst_domain = await _is_allowed_student_domain(db, email_domain)

    # Consume authorization atomically inside the same transaction creating the user
    reg_auth.consumed_at = now

    user = User(
        email=norm_email,
        password_hash=hash_password(payload.password),
        is_email_verified=True,
        is_institutionally_verified=is_inst_domain,
        must_change_password=False,
        is_active=True,
        is_suspended=False,
        last_login_at=now,
    )
    db.add(user)
    await db.flush()

    profile = UserProfile(
        user_id=user.id,
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip() if payload.phone else None,
        institution=payload.institution,
        department=payload.department.strip() if payload.department else None,
        year_of_study=payload.year_of_study.strip() if payload.year_of_study else None,
        roll_number=payload.roll_number.strip() if payload.roll_number else None,
    )
    db.add(profile)
    await db.flush()

    # Public registration is strictly locked to STUDENT role
    await assign_role_to_user(db, user_id=user.id, role_name=ROLE_STUDENT, assigned_by=None)

    # If a valid pending invitation token was carried through registration, accept it now that the student is verified
    if payload.invite_token:
        inv_hash = sha256_hex(payload.invite_token.strip())
        inv = (
            await db.execute(
                select(ClubMemberInvitation)
                .where(ClubMemberInvitation.token_hash == inv_hash, ClubMemberInvitation.status == "PENDING")
                .with_for_update()
            )
        ).scalar_one_or_none()
        if inv and _ensure_utc(inv.expires_at) >= now and inv.email.lower() == norm_email:
            inv.status = "ACCEPTED"
            inv.accepted_by_user_id = user.id
            inv.accepted_at = now
            db.add(
                OrganizationMember(
                    organization_id=inv.organization_id,
                    user_id=user.id,
                    role_title="Club Member",
                    assigned_by=inv.invited_by,
                    is_active=True,
                )
            )
            await assign_role_to_user(
                db,
                user_id=user.id,
                role_name=ROLE_CLUB_MEMBER,
                assigned_by=inv.invited_by,
                organization_id=inv.organization_id,
            )

    await enqueue_notification(
        db,
        user_id=user.id,
        recipient_email=user.email,
        event_type="AUTH_WELCOME",
        template_id="AUTH_WELCOME",
        title="Welcome to SSN SNUC Tickets",
        subject="Welcome to SSN SNUC Tickets",
        body_paragraphs=[
            f"Hi {profile.full_name}, your SSN SNUC Tickets student account is now active.",
            "Discover upcoming SSN & SNUC events, book tickets, and access your digital QR passes.",
        ],
        cta_label="Explore Events",
        cta_url=get_settings().WEB_URL,
        dedup_key=f"welcome:{user.id}",
    )
    await record_audit_log(
        db,
        action="USER_REGISTERED",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
        after_json={"email": norm_email, "institution": payload.institution},
    )

    pair = await _mint_token_pair(db, user, device_info="web-registration")
    await db.commit()
    return pair


async def resend_otp(db: AsyncSession, email: str, purpose: str, *, ip_address: Optional[str] = None) -> None:
    norm_email = email.strip().lower()
    canonical_purpose = "REGISTER_STUDENT" if purpose in {"REGISTER_STUDENT", "VERIFY_EMAIL"} else "RESET_PASSWORD"

    if canonical_purpose == "REGISTER_STUDENT":
        existing = (await db.execute(select(User).where(User.email == norm_email))).scalar_one_or_none()
        if existing:
            return
        email_domain = norm_email.split("@")[-1]
        allowed, _ = await _is_allowed_student_domain(db, email_domain)
        if not allowed:
            return
    else:
        user = (await db.execute(select(User).where(User.email == norm_email))).scalar_one_or_none()
        if not user:
            return

    await _issue_challenge_otp(
        db,
        email=norm_email,
        purpose=canonical_purpose,
        ip_address=ip_address,
        enforce_cooldown=True,
    )
    await db.commit()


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
    ident = (payload.identifier or payload.email or "").strip().lower()
    user = (
        await db.execute(select(User).where(or_(User.email == ident, User.username == ident)))
    ).scalar_one_or_none()
    if not user or not verify_password(payload.password, user.password_hash):
        raise UnauthorizedError("Invalid credentials.", code="INVALID_CREDENTIALS")
    if not user.is_active:
        raise UnauthorizedError("Account is inactive.", code="ACCOUNT_INACTIVE")
    if user.is_suspended:
        raise UnauthorizedError(user.suspension_reason or "Account is suspended.", code="ACCOUNT_SUSPENDED")
    if not user.is_email_verified:
        raise AppError("EMAIL_NOT_VERIFIED", "Please verify your email address before signing in.", status_code=403)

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
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == row.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        await db.commit()
        raise UnauthorizedError(
            "Refresh token reuse detected. All sessions in this family have been revoked.",
            code="TOKEN_REUSE_DETECTED",
        )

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


async def logout_session(db: AsyncSession, raw_refresh_token: Optional[str], user_id: UUID) -> None:
    if not raw_refresh_token:
        return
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


async def change_password(
    db: AsyncSession,
    user: User,
    *,
    current_password: str,
    new_password: str,
) -> None:
    if not verify_password(current_password, user.password_hash):
        raise UnauthorizedError("Current password is incorrect.", code="INVALID_CREDENTIALS")
    now = datetime.now(timezone.utc)
    user.password_hash = hash_password(new_password)
    user.must_change_password = False
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    await record_audit_log(
        db,
        action="USER_PASSWORD_CHANGED",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=user.id,
    )
    await db.commit()


async def reset_password_with_otp(db: AsyncSession, email: str, otp: str, new_password: str) -> None:
    settings = get_settings()
    normalized_email = email.strip().lower()
    user = (await db.execute(select(User).where(User.email == normalized_email))).scalar_one_or_none()
    if not user:
        raise NotFoundError("Account not found.")

    now = datetime.now(timezone.utc)
    challenge = (
        await db.execute(
            select(EmailVerificationChallenge)
            .where(
                EmailVerificationChallenge.email == normalized_email,
                EmailVerificationChallenge.purpose == "RESET_PASSWORD",
                EmailVerificationChallenge.consumed_at.is_(None),
            )
            .order_by(EmailVerificationChallenge.created_at.desc())
            .with_for_update()
        )
    ).scalars().first()

    if challenge:
        if _ensure_utc(challenge.expires_at) < now:
            raise AppError("OTP_EXPIRED", "Password reset OTP is invalid or expired.")
        if challenge.attempts >= settings.OTP_MAX_ATTEMPTS:
            raise AppError("OTP_LOCKED", "Maximum OTP attempts exceeded.")
        if not verify_hmac_otp(normalized_email, "RESET_PASSWORD", otp.strip(), challenge.otp_hmac):
            challenge.attempts += 1
            await db.commit()
            raise AppError("OTP_INVALID", "Incorrect reset OTP.")
        challenge.consumed_at = now
    else:
        code_row = (
            await db.execute(
                select(EmailVerificationCode)
                .where(
                    EmailVerificationCode.user_id == user.id,
                    EmailVerificationCode.purpose == "RESET_PASSWORD",
                    EmailVerificationCode.consumed_at.is_(None),
                )
                .order_by(EmailVerificationCode.created_at.desc())
            )
        ).scalar_one_or_none()
        if not code_row or _ensure_utc(code_row.expires_at) < now:
            raise AppError("OTP_EXPIRED", "Password reset OTP is invalid or expired.")
        if code_row.attempts >= settings.OTP_MAX_ATTEMPTS:
            raise AppError("OTP_LOCKED", "Maximum OTP attempts exceeded.")
        if not verify_sha256_match(otp.strip(), code_row.code_hash):
            code_row.attempts += 1
            await db.commit()
            raise AppError("OTP_INVALID", "Incorrect reset OTP.")
        code_row.consumed_at = now

    user.password_hash = hash_password(new_password)
    user.must_change_password = False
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
