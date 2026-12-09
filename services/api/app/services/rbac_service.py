from datetime import datetime, timezone
from typing import List, Optional, Set
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.rbac_constants import LEGACY_ROLE_MAPPING, ROLE_ADMIN, ROLE_SUPER_ADMIN
from app.models.event import Event
from app.models.identity import Role, RolePermission, UserRoleAssignment
from app.models.organization import EventStaffAssignment


async def get_user_role_assignments(db: AsyncSession, user_id: UUID) -> List[UserRoleAssignment]:
    stmt = (
        select(UserRoleAssignment)
        .options(
            selectinload(UserRoleAssignment.role)
            .selectinload(Role.permissions)
            .selectinload(RolePermission.permission)
        )
        .where(UserRoleAssignment.user_id == user_id, UserRoleAssignment.is_active.is_(True))
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


def extract_effective_permissions(assignments: List[UserRoleAssignment]) -> Set[str]:
    perms: Set[str] = set()
    for assignment in assignments:
        if not assignment.role:
            continue
        for rp in assignment.role.permissions:
            if rp.permission:
                perms.add(rp.permission.code)
    return perms


async def is_super_admin(db: AsyncSession, user_id: UUID) -> bool:
    assignments = await get_user_role_assignments(db, user_id)
    return any(a.role and a.role.name == ROLE_SUPER_ADMIN for a in assignments)


async def user_has_permission(
    db: AsyncSession,
    user_id: UUID,
    permission_code: str,
    *,
    organization_id: Optional[UUID] = None,
    event_id: Optional[UUID] = None,
    festival_id: Optional[UUID] = None,
) -> bool:
    assignments = await get_user_role_assignments(db, user_id)
    for assignment in assignments:
        if not assignment.role:
            continue
        role_perms = {rp.permission.code for rp in assignment.role.permissions if rp.permission}
        if permission_code not in role_perms and assignment.role.name != ROLE_SUPER_ADMIN:
            continue

        # Global assignment (no scope restrictions) grants across all scopes
        if (
            assignment.organization_id is None
            and assignment.event_id is None
            and assignment.festival_id is None
        ):
            return True

        # Scoped match
        if organization_id is not None and assignment.organization_id == organization_id:
            return True
        if event_id is not None and assignment.event_id == event_id:
            return True
        if festival_id is not None and assignment.festival_id == festival_id:
            return True

    return False


async def user_can_scan_event(db: AsyncSession, user_id: UUID, event_id: UUID) -> bool:
    """
    Deny-by-default check-in scanner authorization:
    - Global SUPER_ADMIN -> allowed.
    - Scoped ADMIN for the event's organization -> allowed.
    - CLUB_MEMBER -> allowed ONLY if an active EventStaffAssignment(event_id, user_id, can_scan=True) exists!
      Club membership alone does NOT grant access to every event.
    """
    ev = (await db.execute(select(Event).where(Event.id == event_id))).scalar_one_or_none()
    if not ev:
        return False

    assignments = await get_user_role_assignments(db, user_id)
    for a in assignments:
        if not a.role:
            continue
        if a.role.name == ROLE_SUPER_ADMIN:
            return True
        if a.role.name == ROLE_ADMIN and (a.organization_id == ev.organization_id or a.event_id == ev.id):
            return True

    staff = (
        await db.execute(
            select(EventStaffAssignment).where(
                EventStaffAssignment.event_id == event_id,
                EventStaffAssignment.user_id == user_id,
                EventStaffAssignment.is_active.is_(True),
                EventStaffAssignment.can_scan.is_(True),
            )
        )
    ).scalar_one_or_none()
    return staff is not None


async def require_scoped_permission(
    db: AsyncSession,
    user_id: UUID,
    permission_code: str,
    *,
    organization_id: Optional[UUID] = None,
    event_id: Optional[UUID] = None,
    festival_id: Optional[UUID] = None,
) -> None:
    allowed = await user_has_permission(
        db,
        user_id,
        permission_code,
        organization_id=organization_id,
        event_id=event_id,
        festival_id=festival_id,
    )
    if not allowed:
        raise ForbiddenError(f"Missing required permission '{permission_code}' for this scope.")


async def assign_role_to_user(
    db: AsyncSession,
    *,
    user_id: UUID,
    role_name: str,
    assigned_by: Optional[UUID],
    organization_id: Optional[UUID] = None,
    event_id: Optional[UUID] = None,
    festival_id: Optional[UUID] = None,
) -> UserRoleAssignment:
    canonical_name = LEGACY_ROLE_MAPPING.get(role_name.strip().upper(), role_name.strip().upper())
    role_res = await db.execute(select(Role).where(Role.name == canonical_name))
    role = role_res.scalar_one_or_none()
    if not role:
        raise NotFoundError(f"Role '{role_name}' does not exist.")

    existing_stmt = select(UserRoleAssignment).where(
        UserRoleAssignment.user_id == user_id,
        UserRoleAssignment.role_id == role.id,
        UserRoleAssignment.organization_id == organization_id,
        UserRoleAssignment.event_id == event_id,
        UserRoleAssignment.festival_id == festival_id,
    )
    existing = (await db.execute(existing_stmt)).scalar_one_or_none()
    if existing:
        existing.is_active = True
        existing.assigned_by = assigned_by
        existing.revoked_at = None
        existing.revoked_by = None
        await db.flush()
        return existing

    assignment = UserRoleAssignment(
        user_id=user_id,
        role_id=role.id,
        organization_id=organization_id,
        event_id=event_id,
        festival_id=festival_id,
        assigned_by=assigned_by,
        is_active=True,
    )
    db.add(assignment)
    await db.flush()
    return assignment


async def revoke_role_assignment_record(
    db: AsyncSession,
    assignment: UserRoleAssignment,
    *,
    revoked_by: Optional[UUID],
) -> None:
    assignment.is_active = False
    assignment.revoked_at = datetime.now(timezone.utc)
    assignment.revoked_by = revoked_by
    await db.flush()
