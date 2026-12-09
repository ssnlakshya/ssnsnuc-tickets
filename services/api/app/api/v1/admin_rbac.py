from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.exceptions import AppError, NotFoundError
from app.core.rbac_constants import LEGACY_ROLE_MAPPING, OFFICIAL_ROLES
from app.dependencies.auth import require_permission
from app.models.identity import InstitutionalEmailDomain, Role, User, UserRoleAssignment
from app.models.operations import AuditLog, FeatureFlag, SystemPolicy
from app.schemas.auth import (
    AssignRoleRequest,
    InstitutionalDomainRequest,
    RoleAssignmentSummary,
    SuspendUserRequest,
    UserResponse,
)
from app.schemas.common import MessageResponse, PaginatedResponse
from app.services import auth_service
from app.services.audit_service import record_audit_log
from app.services.rbac_service import assign_role_to_user, revoke_role_assignment_record

router = APIRouter(prefix="/admin", tags=["Administration & RBAC"])


@router.get("/users", response_model=PaginatedResponse[UserResponse])
async def list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None),
    _: User = Depends(require_permission("user:manage")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(User)
    count_stmt = select(func.count()).select_from(User)
    if search:
        pattern = f"%{search.strip().lower()}%"
        stmt = stmt.where(User.email.ilike(pattern))
        count_stmt = count_stmt.where(User.email.ilike(pattern))

    total = (await db.execute(count_stmt)).scalar_one()
    users = (
        await db.execute(stmt.order_by(User.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
    ).scalars().all()

    items = [await auth_service.build_user_response(db, u) for u in users]
    total_pages = max(1, (total + page_size - 1) // page_size) if total else 0
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size, total_pages=total_pages)


@router.post("/roles/assign", response_model=RoleAssignmentSummary)
async def assign_role(
    payload: AssignRoleRequest,
    actor: User = Depends(require_permission("role:assign")),
    db: AsyncSession = Depends(get_db),
):
    canonical = LEGACY_ROLE_MAPPING.get(payload.role_name.strip().upper(), payload.role_name.strip().upper())
    if canonical not in OFFICIAL_ROLES:
        raise AppError("INVALID_ROLE", f"Role must be one of {list(OFFICIAL_ROLES.keys())}.")

    target = (await db.execute(select(User).where(User.id == payload.user_id))).scalar_one_or_none()
    if not target:
        raise NotFoundError("Target user not found.")

    assignment = await assign_role_to_user(
        db,
        user_id=payload.user_id,
        role_name=canonical,
        assigned_by=actor.id,
        organization_id=payload.organization_id,
        event_id=payload.event_id,
        festival_id=payload.festival_id,
    )
    await record_audit_log(
        db,
        action="ROLE_ASSIGNED",
        entity_type="user_role_assignment",
        entity_id=str(assignment.id),
        actor_user_id=actor.id,
        organization_id=payload.organization_id,
        event_id=payload.event_id,
        after_json={
            "target_user_id": str(payload.user_id),
            "role_name": canonical,
        },
    )
    await db.commit()
    role_obj = (await db.execute(select(Role).where(Role.id == assignment.role_id))).scalar_one()
    return RoleAssignmentSummary(
        id=assignment.id,
        role_name=role_obj.name,
        organization_id=assignment.organization_id,
        event_id=assignment.event_id,
        festival_id=assignment.festival_id,
        is_active=assignment.is_active,
    )


@router.delete("/roles/assignments/{assignment_id}", response_model=MessageResponse)
async def revoke_role_assignment(
    assignment_id: UUID,
    actor: User = Depends(require_permission("role:assign")),
    db: AsyncSession = Depends(get_db),
):
    assignment = (
        await db.execute(select(UserRoleAssignment).where(UserRoleAssignment.id == assignment_id))
    ).scalar_one_or_none()
    if not assignment:
        raise NotFoundError("Role assignment not found.")
    await revoke_role_assignment_record(db, assignment, revoked_by=actor.id)
    await record_audit_log(
        db,
        action="ROLE_REVOKED",
        entity_type="user_role_assignment",
        entity_id=str(assignment.id),
        actor_user_id=actor.id,
    )
    await db.commit()
    return MessageResponse(message="Role assignment revoked.")


@router.patch("/users/{user_id}/suspend", response_model=UserResponse)
async def suspend_user(
    user_id: UUID,
    payload: SuspendUserRequest,
    actor: User = Depends(require_permission("user:manage")),
    db: AsyncSession = Depends(get_db),
):
    target = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not target:
        raise NotFoundError("User not found.")

    target.is_suspended = payload.is_suspended
    target.suspension_reason = payload.reason if payload.is_suspended else None
    await record_audit_log(
        db,
        action="USER_SUSPENSION_CHANGED",
        entity_type="user",
        entity_id=str(target.id),
        actor_user_id=actor.id,
        after_json={"is_suspended": payload.is_suspended, "reason": payload.reason},
    )
    await db.commit()
    return await auth_service.build_user_response(db, target)


@router.get("/institutional-domains")
async def list_institutional_domains(
    _: User = Depends(require_permission("policy:manage")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(InstitutionalEmailDomain).order_by(InstitutionalEmailDomain.domain))).scalars().all()
    return [
        {"id": str(r.id), "domain": r.domain, "institution": r.institution, "is_active": r.is_active}
        for r in rows
    ]


@router.post("/institutional-domains")
async def upsert_institutional_domain(
    payload: InstitutionalDomainRequest,
    actor: User = Depends(require_permission("policy:manage")),
    db: AsyncSession = Depends(get_db),
):
    domain_norm = payload.domain.strip().lower()
    existing = (
        await db.execute(select(InstitutionalEmailDomain).where(InstitutionalEmailDomain.domain == domain_norm))
    ).scalar_one_or_none()
    if existing:
        existing.institution = payload.institution
        existing.is_active = payload.is_active
        row = existing
    else:
        row = InstitutionalEmailDomain(
            domain=domain_norm,
            institution=payload.institution,
            is_active=payload.is_active,
            created_by=actor.id,
        )
        db.add(row)
    await record_audit_log(
        db,
        action="INSTITUTIONAL_DOMAIN_UPSERTED",
        entity_type="institutional_email_domain",
        entity_id=domain_norm,
        actor_user_id=actor.id,
        after_json=payload.model_dump(),
    )
    await db.commit()
    return {"id": str(row.id), "domain": row.domain, "institution": row.institution, "is_active": row.is_active}


@router.get("/audit-logs")
async def list_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    _: User = Depends(require_permission("audit:view")),
    db: AsyncSession = Depends(get_db),
):
    total = (await db.execute(select(func.count()).select_from(AuditLog))).scalar_one()
    rows = (
        await db.execute(select(AuditLog).order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
    ).scalars().all()
    items = [
        {
            "id": str(r.id),
            "actor_user_id": str(r.actor_user_id) if r.actor_user_id else None,
            "action": r.action,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "after_json": r.after_json,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/feature-flags")
async def list_feature_flags(
    _: User = Depends(require_permission("system:health")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(FeatureFlag).order_by(FeatureFlag.key))).scalars().all()
    return [{"key": r.key, "is_enabled": r.is_enabled, "description": r.description} for r in rows]


@router.get("/policies")
async def list_policies(
    _: User = Depends(require_permission("policy:manage")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(SystemPolicy).order_by(SystemPolicy.key))).scalars().all()
    return [{"key": r.key, "value_json": r.value_json, "description": r.description} for r in rows]
