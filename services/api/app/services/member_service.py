from datetime import datetime, timedelta, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.core.rbac_constants import ROLE_CLUB_MEMBER
from app.core.security import generate_opaque_token, sha256_hex
from app.models.event import Event
from app.models.identity import Role, User, UserProfile, UserRoleAssignment
from app.models.organization import ClubMemberInvitation, EventStaffAssignment, Organization, OrganizationMember
from app.models.ticketing import TicketCheckIn
from app.services.audit_service import record_audit_log
from app.services.email_service import send_email_sync
from app.services.email_templates import render_branded_email, render_club_member_added_email
from app.services.notification_service import enqueue_notification
from app.services.rbac_service import assign_role_to_user, require_scoped_permission, revoke_role_assignment_record


def _utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


async def list_organization_members(
    db: AsyncSession,
    org_id: UUID,
    actor: User,
    *,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    await require_scoped_permission(db, actor.id, "member:manage", organization_id=org_id)
    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    if not org:
        raise NotFoundError("Organization not found.")

    stmt = (
        select(OrganizationMember, User)
        .join(User, OrganizationMember.user_id == User.id)
        .options(selectinload(User.profile))
        .where(OrganizationMember.organization_id == org_id)
        .order_by(OrganizationMember.is_active.desc(), OrganizationMember.created_at.desc())
    )
    if search:
        pat = f"%{search.strip()}%"
        stmt = stmt.where(or_(User.email.ilike(pat), OrganizationMember.role_title.ilike(pat)))

    all_rows = (await db.execute(stmt)).all()
    total = len(all_rows)
    page_rows = all_rows[(page - 1) * page_size : page * page_size]

    items = []
    for member, user in page_rows:
        # Assigned events for this member in this org
        staff_rows = (
            await db.execute(
                select(EventStaffAssignment, Event)
                .join(Event, EventStaffAssignment.event_id == Event.id)
                .where(
                    EventStaffAssignment.organization_id == org_id,
                    EventStaffAssignment.user_id == user.id,
                    EventStaffAssignment.is_active.is_(True),
                )
            )
        ).all()
        scan_count = (
            await db.execute(
                select(func.count())
                .select_from(TicketCheckIn)
                .join(Event, TicketCheckIn.event_id == Event.id)
                .where(Event.organization_id == org_id, TicketCheckIn.checked_in_by == user.id)
            )
        ).scalar_one()

        items.append(
            {
                "member_id": str(member.id),
                "user_id": str(user.id),
                "full_name": user.profile.full_name if user.profile else user.email,
                "email": user.email,
                "role_title": member.role_title,
                "is_active": member.is_active,
                "created_at": member.created_at.isoformat(),
                "revoked_at": member.revoked_at.isoformat() if member.revoked_at else None,
                "assigned_events": [{"event_id": str(ev.id), "title": ev.title} for _, ev in staff_rows],
                "total_scans": int(scan_count or 0),
            }
        )

    invitations = list(
        (
            await db.execute(
                select(ClubMemberInvitation)
                .where(ClubMemberInvitation.organization_id == org_id, ClubMemberInvitation.status == "PENDING")
                .order_by(ClubMemberInvitation.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pending_invitations": [
            {
                "id": str(inv.id),
                "email": inv.email,
                "status": inv.status,
                "expires_at": inv.expires_at.isoformat(),
                "created_at": inv.created_at.isoformat(),
            }
            for inv in invitations
        ],
    }


async def add_or_invite_club_member(
    db: AsyncSession,
    org_id: UUID,
    email: str,
    role_title: str,
    actor: User,
) -> dict:
    await require_scoped_permission(db, actor.id, "member:manage", organization_id=org_id)
    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    if not org:
        raise NotFoundError("Organization not found.")

    norm_email = email.strip().lower()
    existing_user = (
        await db.execute(select(User).options(selectinload(User.profile)).where(User.email == norm_email))
    ).scalar_one_or_none()

    if existing_user:
        if not existing_user.is_active or existing_user.is_suspended:
            raise AppError("USER_UNAVAILABLE", "Cannot add an inactive or suspended user.")

        member = (
            await db.execute(
                select(OrganizationMember).where(
                    OrganizationMember.organization_id == org_id,
                    OrganizationMember.user_id == existing_user.id,
                )
            )
        ).scalar_one_or_none()

        if member and member.is_active:
            raise ConflictError("User is already an active member of this club.", code="ALREADY_CLUB_MEMBER")

        if member:
            member.is_active = True
            member.role_title = role_title
            member.assigned_by = actor.id
            member.revoked_at = None
            member.revoked_by = None
        else:
            member = OrganizationMember(
                organization_id=org_id,
                user_id=existing_user.id,
                role_title=role_title,
                assigned_by=actor.id,
                is_active=True,
            )
            db.add(member)
            await db.flush()

        await assign_role_to_user(
            db,
            user_id=existing_user.id,
            role_name=ROLE_CLUB_MEMBER,
            assigned_by=actor.id,
            organization_id=org_id,
        )
        await record_audit_log(
            db,
            action="CLUB_MEMBER_ADDED",
            entity_type="organization_member",
            entity_id=str(member.id),
            actor_user_id=actor.id,
            organization_id=org_id,
            after_json={"user_id": str(existing_user.id), "email": norm_email, "role_title": role_title},
        )
        student_name = existing_user.profile.full_name if existing_user.profile else norm_email
        subj, text_body, html_body = render_club_member_added_email(
            student_name=student_name,
            club_name=org.name,
            web_url=get_settings().WEB_URL,
        )
        await enqueue_notification(
            db,
            user_id=existing_user.id,
            recipient_email=norm_email,
            event_type="CLUB_MEMBER_ADDED",
            template_id="CLUB_MEMBER_ADDED",
            title=f"Added to {org.name}",
            subject=subj,
            body_paragraphs=[
                f"Hi {student_name},",
                f"You have been assigned as a Club Member of {org.name} on SSN SNUC Tickets.",
                "You can now access the Club Operations workspace using your existing student account.",
            ],
            cta_label="Open Club Operations",
            cta_url=f"{get_settings().WEB_URL.rstrip('/')}/operations",
            send_email=False,
        )
        send_email_sync(norm_email, subj, text_body, html_body)
        await db.commit()
        return {"mode": "ADDED_DIRECTLY", "member_id": str(member.id), "email": norm_email, "status": "ACTIVE"}

    # User not yet registered -> create expiring single-use invitation
    now = datetime.now(timezone.utc)
    await db.execute(
        update(ClubMemberInvitation)
        .where(
            ClubMemberInvitation.organization_id == org_id,
            ClubMemberInvitation.email == norm_email,
            ClubMemberInvitation.status == "PENDING",
        )
        .values(status="REVOKED")
    )

    raw_token = generate_opaque_token(32)
    inv = ClubMemberInvitation(
        organization_id=org_id,
        email=norm_email,
        token_hash=sha256_hex(raw_token),
        status="PENDING",
        invited_by=actor.id,
        expires_at=now + timedelta(days=7),
    )
    db.add(inv)
    await db.flush()
    await record_audit_log(
        db,
        action="CLUB_MEMBER_INVITED",
        entity_type="club_member_invitation",
        entity_id=str(inv.id),
        actor_user_id=actor.id,
        organization_id=org_id,
        after_json={"email": norm_email},
    )
    web_url = get_settings().WEB_URL.rstrip("/")
    invite_url = f"{web_url}/register?invite={raw_token}&email={norm_email}"
    inv_subj = f"Invitation to join {org.name} — SSN SNUC Tickets"
    inv_text, inv_html = render_branded_email(
        subject=inv_subj,
        headline=f"You are invited to join {org.name}",
        body_paragraphs=[
            f"You have been invited to join {org.name} as a Club Member on SSN SNUC Tickets.",
            f"Register and verify your email ({norm_email}) to activate your student account and accept this invitation.",
            f"Invitation token: {raw_token}",
        ],
        cta_label="Register & Accept Invitation",
        cta_url=invite_url,
    )
    send_email_sync(norm_email, inv_subj, inv_text, inv_html)
    await db.commit()
    return {
        "mode": "INVITED",
        "invitation_id": str(inv.id),
        "email": norm_email,
        "status": "PENDING",
        "dev_invite_token": raw_token if get_settings().ENVIRONMENT != "production" else None,
    }


async def accept_club_invitation(db: AsyncSession, raw_token: str, current_user: User) -> dict:
    now = datetime.now(timezone.utc)
    token_hash = sha256_hex(raw_token.strip())
    inv = (
        await db.execute(select(ClubMemberInvitation).where(ClubMemberInvitation.token_hash == token_hash).with_for_update())
    ).scalar_one_or_none()
    if not inv or inv.status != "PENDING":
        raise AppError("INVALID_INVITATION", "Invitation token is invalid or already used.")
    if _utc(inv.expires_at) < now:
        inv.status = "EXPIRED"
        await db.commit()
        raise AppError("INVITATION_EXPIRED", "Invitation token has expired.")
    if inv.email.lower() != current_user.email.lower():
        raise ForbiddenError("This invitation was issued for a different email address.")

    inv.status = "ACCEPTED"
    inv.accepted_by_user_id = current_user.id
    inv.accepted_at = now

    member = (
        await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == inv.organization_id,
                OrganizationMember.user_id == current_user.id,
            )
        )
    ).scalar_one_or_none()
    if member:
        member.is_active = True
        member.revoked_at = None
        member.revoked_by = None
    else:
        member = OrganizationMember(
            organization_id=inv.organization_id,
            user_id=current_user.id,
            role_title="Club Member",
            assigned_by=inv.invited_by,
            is_active=True,
        )
        db.add(member)

    await assign_role_to_user(
        db,
        user_id=current_user.id,
        role_name=ROLE_CLUB_MEMBER,
        assigned_by=inv.invited_by,
        organization_id=inv.organization_id,
    )
    await record_audit_log(
        db,
        action="CLUB_INVITATION_ACCEPTED",
        entity_type="club_member_invitation",
        entity_id=str(inv.id),
        actor_user_id=current_user.id,
        organization_id=inv.organization_id,
    )
    await db.commit()
    return {"status": "ACCEPTED", "organization_id": str(inv.organization_id)}


async def remove_club_member(db: AsyncSession, org_id: UUID, member_id: UUID, actor: User) -> None:
    """
    Revokes Club Member permissions & event staff assignments for this organization.
    NEVER disables or deletes the user's STUDENT account or personal tickets/bookings!
    """
    await require_scoped_permission(db, actor.id, "member:manage", organization_id=org_id)
    member = (
        await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.id == member_id,
                OrganizationMember.organization_id == org_id,
            )
        )
    ).scalar_one_or_none()
    if not member:
        raise NotFoundError("Club member record not found.")

    now = datetime.now(timezone.utc)
    member.is_active = False
    member.revoked_at = now
    member.revoked_by = actor.id

    # Revoke CLUB_MEMBER role assignment scoped to this org
    cm_role = (await db.execute(select(Role).where(Role.name == ROLE_CLUB_MEMBER))).scalar_one_or_none()
    if cm_role:
        assignments = list(
            (
                await db.execute(
                    select(UserRoleAssignment).where(
                        UserRoleAssignment.user_id == member.user_id,
                        UserRoleAssignment.role_id == cm_role.id,
                        UserRoleAssignment.organization_id == org_id,
                        UserRoleAssignment.is_active.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )
        for a in assignments:
            await revoke_role_assignment_record(db, a, revoked_by=actor.id)

    # Revoke all active event staff assignments for this user inside this org
    await db.execute(
        update(EventStaffAssignment)
        .where(
            EventStaffAssignment.organization_id == org_id,
            EventStaffAssignment.user_id == member.user_id,
            EventStaffAssignment.is_active.is_(True),
        )
        .values(is_active=False, revoked_at=now, revoked_by=actor.id)
    )

    await record_audit_log(
        db,
        action="CLUB_MEMBER_REVOKED",
        entity_type="organization_member",
        entity_id=str(member.id),
        actor_user_id=actor.id,
        organization_id=org_id,
        after_json={"user_id": str(member.user_id)},
    )
    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    target_user = (await db.execute(select(User).where(User.id == member.user_id))).scalar_one_or_none()
    if org and target_user:
        await enqueue_notification(
            db,
            user_id=target_user.id,
            recipient_email=target_user.email,
            event_type="CLUB_MEMBER_REMOVED",
            template_id="CLUB_MEMBER_REMOVED",
            title=f"Club Member Access Removed — {org.name}",
            subject=f"Club Member update — {org.name}",
            body_paragraphs=[
                f"Your Club Member access for {org.name} has been removed by a Club Admin.",
                "Your student account, personal bookings, and event tickets remain completely unaffected.",
            ],
        )
    await db.commit()


async def list_event_staff(db: AsyncSession, event_id: UUID, actor: User) -> List[dict]:
    ev = (await db.execute(select(Event).where(Event.id == event_id))).scalar_one_or_none()
    if not ev:
        raise NotFoundError("Event not found.")
    await require_scoped_permission(db, actor.id, "staff:assign", organization_id=ev.organization_id, event_id=ev.id)

    rows = (
        await db.execute(
            select(EventStaffAssignment, User)
            .join(User, EventStaffAssignment.user_id == User.id)
            .options(selectinload(User.profile))
            .where(EventStaffAssignment.event_id == event_id, EventStaffAssignment.is_active.is_(True))
            .order_by(EventStaffAssignment.assigned_at.desc())
        )
    ).all()
    return [
        {
            "id": str(a.id),
            "user_id": str(u.id),
            "full_name": u.profile.full_name if u.profile else u.email,
            "email": u.email,
            "can_scan": a.can_scan,
            "assigned_at": a.assigned_at.isoformat(),
        }
        for a, u in rows
    ]


async def assign_staff_to_event(db: AsyncSession, event_id: UUID, user_id: UUID, can_scan: bool, actor: User) -> dict:
    ev = (await db.execute(select(Event).where(Event.id == event_id))).scalar_one_or_none()
    if not ev:
        raise NotFoundError("Event not found.")
    await require_scoped_permission(db, actor.id, "staff:assign", organization_id=ev.organization_id, event_id=ev.id)

    # Ensure target user is an active member of the event's organization
    member = (
        await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == ev.organization_id,
                OrganizationMember.user_id == user_id,
                OrganizationMember.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if not member:
        raise AppError(
            "NOT_A_CLUB_MEMBER",
            "User must be an active member of this organization before being assigned to its events.",
        )

    existing = (
        await db.execute(
            select(EventStaffAssignment).where(
                EventStaffAssignment.event_id == event_id,
                EventStaffAssignment.user_id == user_id,
                EventStaffAssignment.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if existing:
        existing.can_scan = can_scan
        await db.commit()
        return {"id": str(existing.id), "event_id": str(event_id), "user_id": str(user_id), "can_scan": can_scan}

    assignment = EventStaffAssignment(
        organization_id=ev.organization_id,
        event_id=event_id,
        user_id=user_id,
        can_scan=can_scan,
        assigned_by=actor.id,
        is_active=True,
    )
    db.add(assignment)
    await db.flush()
    await record_audit_log(
        db,
        action="EVENT_STAFF_ASSIGNED",
        entity_type="event_staff_assignment",
        entity_id=str(assignment.id),
        actor_user_id=actor.id,
        organization_id=ev.organization_id,
        event_id=event_id,
        after_json={"user_id": str(user_id), "can_scan": can_scan},
    )
    target_user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if target_user:
        await enqueue_notification(
            db,
            user_id=target_user.id,
            recipient_email=target_user.email,
            event_type="EVENT_STAFF_ASSIGNED",
            template_id="EVENT_STAFF_ASSIGNED",
            title=f"Assigned to Event — {ev.title}",
            subject=f"Event operations assignment: {ev.title}",
            body_paragraphs=[
                f"You have been assigned as event staff for {ev.title}.",
                "Open Club Operations to view event details and launch the QR scanner.",
            ],
            cta_label="Open Club Operations",
            cta_url=f"{get_settings().WEB_URL.rstrip('/')}/operations",
            dedup_key=f"staff-assigned:{assignment.id}",
        )
    await db.commit()
    return {"id": str(assignment.id), "event_id": str(event_id), "user_id": str(user_id), "can_scan": can_scan}


async def revoke_event_staff(db: AsyncSession, event_id: UUID, user_id: UUID, actor: User) -> None:
    ev = (await db.execute(select(Event).where(Event.id == event_id))).scalar_one_or_none()
    if not ev:
        raise NotFoundError("Event not found.")
    await require_scoped_permission(db, actor.id, "staff:assign", organization_id=ev.organization_id, event_id=ev.id)

    assignment = (
        await db.execute(
            select(EventStaffAssignment).where(
                EventStaffAssignment.event_id == event_id,
                EventStaffAssignment.user_id == user_id,
                EventStaffAssignment.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if not assignment:
        raise NotFoundError("Active event staff assignment not found.")

    assignment.is_active = False
    assignment.revoked_at = datetime.now(timezone.utc)
    assignment.revoked_by = actor.id
    await record_audit_log(
        db,
        action="EVENT_STAFF_REVOKED",
        entity_type="event_staff_assignment",
        entity_id=str(assignment.id),
        actor_user_id=actor.id,
        organization_id=ev.organization_id,
        event_id=event_id,
        after_json={"user_id": str(user_id)},
    )
    target_user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if target_user:
        await enqueue_notification(
            db,
            user_id=target_user.id,
            recipient_email=target_user.email,
            event_type="EVENT_STAFF_REVOKED",
            template_id="EVENT_STAFF_REVOKED",
            title=f"Event Assignment Revoked — {ev.title}",
            subject=f"Event operations update: {ev.title}",
            body_paragraphs=[
                f"Your ticket scanning assignment for {ev.title} has been revoked.",
                "Your personal student account and ticket bookings remain active.",
            ],
            dedup_key=f"staff-revoked:{assignment.id}",
        )
    await db.commit()
