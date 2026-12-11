import re
from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.core.rbac_constants import ROLE_ADMIN
from app.core.security import hash_password
from app.models.identity import RefreshToken, Role, User, UserProfile, UserRoleAssignment
from app.models.organization import Organization, OrganizationMember, OrganizationSetting
from app.services.audit_service import record_audit_log
from app.services.notification_service import enqueue_notification
from app.services.rbac_service import assign_role_to_user, revoke_role_assignment_record


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return cleaned or "club"


async def list_clubs_with_accounts(db: AsyncSession) -> List[dict]:
    orgs = list((await db.execute(select(Organization).order_by(Organization.name.asc()))).scalars().all())
    admin_role = (await db.execute(select(Role).where(Role.name == ROLE_ADMIN))).scalar_one_or_none()

    results = []
    for org in orgs:
        admin_accounts = []
        if admin_role:
            rows = (
                await db.execute(
                    select(UserRoleAssignment, User)
                    .join(User, UserRoleAssignment.user_id == User.id)
                    .options(selectinload(User.profile))
                    .where(
                        UserRoleAssignment.role_id == admin_role.id,
                        UserRoleAssignment.organization_id == org.id,
                        UserRoleAssignment.is_active.is_(True),
                    )
                    .order_by(User.created_at.desc())
                )
            ).all()
            for assign, user in rows:
                admin_accounts.append(
                    {
                        "assignment_id": str(assign.id),
                        "user_id": str(user.id),
                        "full_name": user.profile.full_name if user.profile else (user.username or user.email),
                        "email": user.email,
                        "username": user.username,
                        "is_active": user.is_active,
                        "is_suspended": user.is_suspended,
                        "must_change_password": user.must_change_password,
                        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
                    }
                )

        member_count = int(
            (
                await db.execute(
                    select(func.count())
                    .select_from(OrganizationMember)
                    .where(OrganizationMember.organization_id == org.id, OrganizationMember.is_active.is_(True))
                )
            ).scalar_one()
            or 0
        )

        results.append(
            {
                "id": str(org.id),
                "name": org.name,
                "slug": org.slug,
                "org_type": org.org_type,
                "institution": org.institution,
                "description": org.description,
                "logo_url": org.logo_url,
                "contact_email": org.contact_email,
                "verification_status": org.verification_status,
                "is_active": org.is_active,
                "member_count": member_count,
                "admin_accounts": admin_accounts,
            }
        )
    return results


async def create_club_with_optional_admin(
    db: AsyncSession,
    *,
    name: str,
    slug: Optional[str],
    org_type: str,
    institution: str,
    description: Optional[str],
    logo_url: Optional[str],
    contact_email: Optional[str],
    is_active: bool,
    admin_full_name: Optional[str],
    admin_email: Optional[str],
    admin_username: Optional[str],
    temporary_password: Optional[str],
    actor: User,
) -> dict:
    base_slug = _slugify(slug or name)
    existing_slug = (await db.execute(select(Organization).where(Organization.slug == base_slug))).scalar_one_or_none()
    if existing_slug:
        raise ConflictError(f"Club identifier '{base_slug}' already exists.", code="CLUB_SLUG_EXISTS")

    org = Organization(
        name=name.strip(),
        slug=base_slug,
        org_type=org_type,
        institution=institution,
        description=description,
        logo_url=logo_url,
        contact_email=contact_email.strip().lower() if contact_email else None,
        verification_status="VERIFIED",
        is_active=is_active,
    )
    db.add(org)
    await db.flush()
    db.add(OrganizationSetting(organization_id=org.id, default_contact_email=org.contact_email))

    await record_audit_log(
        db,
        action="SUPER_ADMIN_CLUB_CREATED",
        entity_type="organization",
        entity_id=str(org.id),
        actor_user_id=actor.id,
        organization_id=org.id,
        after_json={"name": org.name, "slug": org.slug, "institution": org.institution},
    )

    admin_account_summary = None
    if admin_email or admin_username or temporary_password or admin_full_name:
        admin_account_summary = await _provision_club_admin_internal(
            db,
            org=org,
            full_name=admin_full_name or f"{org.name} Club Head",
            email=str(admin_email) if admin_email else None,
            username=admin_username,
            temporary_password=temporary_password,
            is_active=True,
            actor=actor,
        )

    await db.commit()
    return {
        "id": str(org.id),
        "name": org.name,
        "slug": org.slug,
        "org_type": org.org_type,
        "institution": org.institution,
        "verification_status": org.verification_status,
        "is_active": org.is_active,
        "admin_account": admin_account_summary,
    }


async def _provision_club_admin_internal(
    db: AsyncSession,
    *,
    org: Organization,
    full_name: str,
    email: Optional[str],
    username: Optional[str],
    temporary_password: Optional[str],
    is_active: bool,
    actor: User,
) -> dict:
    norm_email = email.strip().lower() if email and email.strip() else None
    norm_username = username.strip().lower() if username and username.strip() else None
    if norm_username and "@" in norm_username:
        if not norm_email:
            norm_email = norm_username
        norm_username = None

    if not norm_email:
        raise AppError("EMAIL_REQUIRED", "Official email address is compulsory when provisioning a Club Admin.")

    existing = (await db.execute(select(User).options(selectinload(User.profile)).where(User.email == norm_email))).scalar_one_or_none()
    if norm_username:
        username_owner = (await db.execute(select(User).where(User.username == norm_username))).scalar_one_or_none()
        if username_owner and (not existing or username_owner.id != existing.id):
            raise ConflictError("This username is already assigned to another account.", code="USERNAME_TAKEN")

    promoted_existing = False
    if existing:
        user = existing
        promoted_existing = True
        if is_active:
            user.is_active = True
            user.is_suspended = False
        if norm_username and not user.username:
            user.username = norm_username
        if not user.profile:
            org_inst = org.institution if org.institution in {"SSN", "SNUC"} else "SSN"
            db.add(UserProfile(user_id=user.id, full_name=full_name.strip(), institution=org_inst))
            await db.flush()
    else:
        if not temporary_password or len(temporary_password) < 8:
            raise AppError(
                "PASSWORD_REQUIRED",
                "Temporary password (minimum 8 characters) is required when creating a new Club Admin account.",
            )
        user = User(
            email=norm_email,
            username=norm_username,
            password_hash=hash_password(temporary_password),
            is_email_verified=True,
            is_institutionally_verified=False,
            must_change_password=True,
            is_active=is_active,
            is_suspended=False,
        )
        db.add(user)
        await db.flush()

        org_inst = org.institution if org.institution in {"SSN", "SNUC"} else "SSN"
        db.add(
            UserProfile(
                user_id=user.id,
                full_name=full_name.strip(),
                institution=org_inst,
            )
        )
        await db.flush()

    assignment = await assign_role_to_user(
        db,
        user_id=user.id,
        role_name=ROLE_ADMIN,
        assigned_by=actor.id,
        organization_id=org.id,
    )

    existing_member = (
        await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == org.id,
                OrganizationMember.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if existing_member:
        existing_member.is_active = True
        existing_member.role_title = "Club Head"
    else:
        db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role_title="Club Head", is_active=True))

    await record_audit_log(
        db,
        action="CLUB_ADMIN_PROMOTED_EXISTING_USER" if promoted_existing else "CLUB_ADMIN_PROVISIONED",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=actor.id,
        organization_id=org.id,
        after_json={
            "email": norm_email,
            "username": user.username,
            "organization_id": str(org.id),
            "promoted_existing_user": promoted_existing,
            "must_change_password": user.must_change_password,
        },
    )

    display_name = existing.profile.full_name if (existing and existing.profile) else full_name.strip()
    if promoted_existing:
        await enqueue_notification(
            db,
            user_id=user.id,
            recipient_email=norm_email,
            event_type="CLUB_ADMIN_PROVISIONED",
            template_id="CLUB_ADMIN_PROVISIONED",
            title=f"Club Admin Access Granted — {org.name}",
            subject=f"You are now a Club Admin for {org.name} — SSN SNUC Tickets",
            body_paragraphs=[
                f"Hi {display_name},",
                f"Your existing SSN SNUC Tickets account ({norm_email}) has been granted Club Admin privileges for {org.name}.",
                "Sign in with your existing password to access the Club Admin Dashboard alongside your Student features.",
            ],
            cta_label="Open Club Admin Dashboard",
            cta_url=f"{get_settings().WEB_URL.rstrip('/')}/admin",
            dedup_key=f"club-admin-promoted:{user.id}:{org.id}",
        )
    else:
        await enqueue_notification(
            db,
            user_id=user.id,
            recipient_email=norm_email,
            event_type="CLUB_ADMIN_PROVISIONED",
            template_id="CLUB_ADMIN_PROVISIONED",
            title=f"Club Admin Access Provisioned — {org.name}",
            subject=f"Club Admin access provisioned for {org.name} — SSN SNUC Tickets",
            body_paragraphs=[
                f"Hi {display_name},",
                f"An official Club Admin account has been provisioned for {org.name} on SSN SNUC Tickets.",
                "Obtain your temporary credential directly from the SSN Lakshya Super Admin and change your password immediately after your first login.",
            ],
            cta_label="Sign in to SSN SNUC Tickets",
            cta_url=f"{get_settings().WEB_URL.rstrip('/')}/login",
            dedup_key=f"club-admin-provisioned:{user.id}:{org.id}",
        )

    return {
        "assignment_id": str(assignment.id),
        "user_id": str(user.id),
        "full_name": display_name,
        "email": norm_email,
        "username": user.username,
        "is_active": user.is_active,
        "must_change_password": user.must_change_password,
        "promoted_existing_user": promoted_existing,
    }


async def provision_club_admin_account(
    db: AsyncSession,
    *,
    club_id: UUID,
    full_name: str,
    email: Optional[str],
    username: Optional[str],
    temporary_password: Optional[str],
    is_active: bool,
    actor: User,
) -> dict:
    org = (await db.execute(select(Organization).where(Organization.id == club_id))).scalar_one_or_none()
    if not org:
        raise NotFoundError("Club / organization not found.")

    summary = await _provision_club_admin_internal(
        db,
        org=org,
        full_name=full_name,
        email=email,
        username=username,
        temporary_password=temporary_password,
        is_active=is_active,
        actor=actor,
    )
    await db.commit()
    return summary


async def update_club_admin_account(
    db: AsyncSession,
    *,
    club_id: UUID,
    user_id: UUID,
    is_active: Optional[bool],
    full_name: Optional[str],
    revoke_admin_role: bool,
    actor: User,
) -> dict:
    org = (await db.execute(select(Organization).where(Organization.id == club_id))).scalar_one_or_none()
    if not org:
        raise NotFoundError("Club / organization not found.")

    user = (
        await db.execute(select(User).options(selectinload(User.profile)).where(User.id == user_id))
    ).scalar_one_or_none()
    if not user:
        raise NotFoundError("Account not found.")

    now = datetime.now(timezone.utc)
    if is_active is not None:
        user.is_active = is_active
        if not is_active:
            await db.execute(
                update(RefreshToken)
                .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
                .values(revoked_at=now)
            )
    if full_name and user.profile:
        user.profile.full_name = full_name.strip()

    if revoke_admin_role:
        admin_role = (await db.execute(select(Role).where(Role.name == ROLE_ADMIN))).scalar_one_or_none()
        if admin_role:
            assignments = (
                await db.execute(
                    select(UserRoleAssignment).where(
                        UserRoleAssignment.user_id == user.id,
                        UserRoleAssignment.role_id == admin_role.id,
                        UserRoleAssignment.organization_id == club_id,
                        UserRoleAssignment.is_active.is_(True),
                    )
                )
            ).scalars().all()
            for a in assignments:
                await revoke_role_assignment_record(db, a, revoked_by=actor.id)

    await record_audit_log(
        db,
        action="CLUB_ADMIN_ACCOUNT_UPDATED",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=actor.id,
        organization_id=club_id,
        after_json={"is_active": user.is_active, "revoke_admin_role": revoke_admin_role},
    )
    await db.commit()
    return {
        "user_id": str(user.id),
        "email": user.email,
        "username": user.username,
        "full_name": user.profile.full_name if user.profile else user.email,
        "is_active": user.is_active,
        "must_change_password": user.must_change_password,
    }


async def reset_club_admin_access(
    db: AsyncSession,
    *,
    club_id: UUID,
    user_id: UUID,
    temporary_password: str,
    actor: User,
) -> dict:
    org = (await db.execute(select(Organization).where(Organization.id == club_id))).scalar_one_or_none()
    if not org:
        raise NotFoundError("Club / organization not found.")

    user = (
        await db.execute(select(User).options(selectinload(User.profile)).where(User.id == user_id))
    ).scalar_one_or_none()
    if not user:
        raise NotFoundError("Account not found.")

    now = datetime.now(timezone.utc)
    user.password_hash = hash_password(temporary_password)
    user.must_change_password = True
    user.is_active = True
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )

    await record_audit_log(
        db,
        action="CLUB_ADMIN_ACCESS_RESET",
        entity_type="user",
        entity_id=str(user.id),
        actor_user_id=actor.id,
        organization_id=club_id,
        after_json={"sessions_revoked": True, "must_change_password": True},
    )

    if user.email and not user.email.endswith(".local"):
        await enqueue_notification(
            db,
            user_id=user.id,
            recipient_email=user.email,
            event_type="CLUB_ADMIN_ACCESS_RESET",
            template_id="CLUB_ADMIN_ACCESS_RESET",
            title=f"Club Admin Credentials Reset — {org.name}",
            subject=f"Your Club Admin credentials were reset — {org.name}",
            body_paragraphs=[
                f"Hi {user.profile.full_name if user.profile else user.email},",
                f"Your Club Admin access for {org.name} was reset by a Super Admin and all previous sessions were signed out.",
                "Contact the SSN Lakshya Super Admin for your new temporary password and update it on login.",
            ],
            cta_label="Sign in",
            cta_url=f"{get_settings().WEB_URL.rstrip('/')}/login",
            dedup_key=f"club-admin-reset:{user.id}:{int(now.timestamp())}",
        )

    await db.commit()
    return {
        "user_id": str(user.id),
        "must_change_password": True,
        "sessions_revoked": True,
    }
