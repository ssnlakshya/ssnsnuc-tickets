import re
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.core.rbac_constants import ROLE_ADMIN
from app.models.identity import User
from app.models.organization import Organization, OrganizationMember, OrganizationSetting
from app.schemas.events import OrganizationCreate, OrganizationSummaryResponse, OrganizationUpdate
from app.services.audit_service import record_audit_log
from app.services.rbac_service import assign_role_to_user, require_scoped_permission


def slugify(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return s or "org"


def to_org_summary(org: Organization) -> OrganizationSummaryResponse:
    return OrganizationSummaryResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        org_type=org.org_type,
        institution=org.institution,
        description=org.description,
        logo_url=org.logo_url,
        cover_url=org.cover_url,
        contact_email=org.contact_email,
        contact_phone=org.contact_phone,
        social_links=org.social_links,
        verification_status=org.verification_status,
        is_active=org.is_active,
    )


async def create_organization(db: AsyncSession, payload: OrganizationCreate, actor: User) -> Organization:
    slug = slugify(payload.slug or payload.name)
    existing = (await db.execute(select(Organization).where(Organization.slug == slug))).scalar_one_or_none()
    if existing:
        raise ConflictError(f"Organization slug '{slug}' already exists.")

    org = Organization(
        name=payload.name.strip(),
        slug=slug,
        org_type=payload.org_type,
        institution=payload.institution,
        description=payload.description,
        logo_url=payload.logo_url,
        cover_url=payload.cover_url,
        contact_email=payload.contact_email,
        contact_phone=payload.contact_phone,
        social_links=payload.social_links,
        verification_status="VERIFIED",
        is_active=True,
    )
    db.add(org)
    await db.flush()
    db.add(OrganizationSetting(organization_id=org.id, default_contact_email=payload.contact_email))
    db.add(OrganizationMember(organization_id=org.id, user_id=actor.id, role_title="Founder/Admin"))
    await record_audit_log(
        db,
        action="ORGANIZATION_CREATED",
        entity_type="organization",
        entity_id=str(org.id),
        actor_user_id=actor.id,
        organization_id=org.id,
        after_json={"name": org.name, "slug": org.slug},
    )
    await db.commit()
    return org


async def update_organization(
    db: AsyncSession,
    org_id: UUID,
    payload: OrganizationUpdate,
    actor: User,
) -> Organization:
    await require_scoped_permission(db, actor.id, "org:manage", organization_id=org_id)
    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    if not org:
        raise NotFoundError("Organization not found.")

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(org, k, v)

    await record_audit_log(
        db,
        action="ORGANIZATION_UPDATED",
        entity_type="organization",
        entity_id=str(org.id),
        actor_user_id=actor.id,
        organization_id=org.id,
        after_json=updates,
    )
    await db.commit()
    return org


async def assign_club_admin(db: AsyncSession, org_id: UUID, user_id: UUID, actor: User) -> None:
    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    if not org:
        raise NotFoundError("Organization not found.")

    await assign_role_to_user(
        db,
        user_id=user_id,
        role_name=ROLE_ADMIN,
        assigned_by=actor.id,
        organization_id=org_id,
    )
    member = (
        await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == org_id,
                OrganizationMember.user_id == user_id,
            )
        )
    ).scalar_one_or_none()
    if not member:
        db.add(OrganizationMember(organization_id=org_id, user_id=user_id, role_title="Club Head", assigned_by=actor.id))
    else:
        member.is_active = True
        member.role_title = "Club Head"
    await db.commit()


async def list_public_organizations(db: AsyncSession) -> List[Organization]:
    stmt = (
        select(Organization)
        .where(Organization.is_active.is_(True), Organization.verification_status == "VERIFIED")
        .order_by(Organization.name.asc())
    )
    return list((await db.execute(stmt)).scalars().all())
