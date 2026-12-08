from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.dependencies.auth import get_current_user, require_permission
from app.models.event import Event
from app.models.identity import User
from app.models.organization import Organization
from app.schemas.common import MessageResponse
from app.schemas.events import (
    OrganizationCreate,
    OrganizationSummaryResponse,
    OrganizationUpdate,
    OrgVerifyRequest,
)
from app.services import event_service, organization_service
from app.services.rbac_service import user_has_permission

router = APIRouter(prefix="/organizations", tags=["Organizations & Clubs"])


@router.get("", response_model=List[OrganizationSummaryResponse])
async def list_organizations(db: AsyncSession = Depends(get_db)):
    orgs = await organization_service.list_public_organizations(db)
    return [organization_service.to_org_summary(o) for o in orgs]


@router.get("/mine", response_model=List[OrganizationSummaryResponse])
async def list_my_organizations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    all_orgs = list((await db.execute(select(Organization).order_by(Organization.name.asc()))).scalars().all())
    allowed = []
    for org in all_orgs:
        if await user_has_permission(db, current_user.id, "org:manage", organization_id=org.id):
            allowed.append(organization_service.to_org_summary(org))
    return allowed


@router.get("/{slug}", response_model=dict)
async def get_organization_public(slug: str, db: AsyncSession = Depends(get_db)):
    org = (
        await db.execute(select(Organization).where(Organization.slug == slug, Organization.is_active.is_(True)))
    ).scalar_one_or_none()
    if not org:
        raise NotFoundError("Organization not found.")

    events = (
        await db.execute(
            select(Event)
            .options(*event_service._event_load_options())
            .where(Event.organization_id == org.id, Event.status == "PUBLISHED")
            .order_by(Event.start_at.asc())
        )
    ).scalars().all()

    return {
        "organization": organization_service.to_org_summary(org).model_dump(),
        "events": [event_service.to_event_summary(e).model_dump() for e in events],
    }


@router.post("", response_model=OrganizationSummaryResponse, status_code=status.HTTP_201_CREATED)
async def create_organization(
    payload: OrganizationCreate,
    actor: User = Depends(require_permission("org:approve")),
    db: AsyncSession = Depends(get_db),
):
    org = await organization_service.create_organization(db, payload, actor)
    return organization_service.to_org_summary(org)


@router.patch("/{org_id}", response_model=OrganizationSummaryResponse)
async def update_organization(
    org_id: UUID,
    payload: OrganizationUpdate,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    org = await organization_service.update_organization(db, org_id, payload, actor)
    return organization_service.to_org_summary(org)


@router.post("/{org_id}/admins/{user_id}", response_model=MessageResponse)
async def assign_club_admin(
    org_id: UUID,
    user_id: UUID,
    actor: User = Depends(require_permission("role:assign")),
    db: AsyncSession = Depends(get_db),
):
    await organization_service.assign_club_admin(db, org_id, user_id, actor)
    return MessageResponse(message="Club administrator assigned.")


@router.post("/{org_id}/verify", response_model=OrganizationSummaryResponse)
async def verify_organization(
    org_id: UUID,
    payload: OrgVerifyRequest,
    _: User = Depends(require_permission("org:approve")),
    db: AsyncSession = Depends(get_db),
):
    org = (await db.execute(select(Organization).where(Organization.id == org_id))).scalar_one_or_none()
    if not org:
        raise NotFoundError("Organization not found.")
    org.verification_status = payload.verification_status
    if payload.is_active is not None:
        org.is_active = payload.is_active
    await db.commit()
    return organization_service.to_org_summary(org)
