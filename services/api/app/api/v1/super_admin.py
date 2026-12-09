from datetime import datetime, timezone
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import require_permission
from app.models.identity import RefreshToken, User
from app.schemas.common import MessageResponse
from app.services import super_admin_service
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/super-admin", tags=["Super Admin & Club Provisioning"])


class SuperAdminCreateClubRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    slug: Optional[str] = Field(default=None, max_length=160)
    org_type: str = Field(default="CLUB", max_length=40)
    institution: Literal["SSN", "SNUC", "BOTH"] = "SSN"
    description: Optional[str] = None
    logo_url: Optional[str] = Field(default=None, max_length=500)
    contact_email: Optional[EmailStr] = None
    is_active: bool = True
    admin_full_name: Optional[str] = Field(default=None, max_length=160)
    admin_email: Optional[str] = Field(default=None, max_length=255)
    admin_username: Optional[str] = Field(default=None, max_length=80)
    temporary_password: Optional[str] = Field(default=None, min_length=8, max_length=128)


class ProvisionClubAdminRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: Optional[str] = Field(default=None, max_length=255)
    username: Optional[str] = Field(default=None, max_length=80)
    temporary_password: str = Field(min_length=8, max_length=128)
    is_active: bool = True


class UpdateClubAdminRequest(BaseModel):
    is_active: Optional[bool] = None
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    revoke_admin_role: bool = False


class ResetClubAdminAccessRequest(BaseModel):
    temporary_password: str = Field(min_length=8, max_length=128)


@router.get("/clubs")
async def list_clubs(
    _: User = Depends(require_permission("org:approve")),
    db: AsyncSession = Depends(get_db),
):
    return await super_admin_service.list_clubs_with_accounts(db)


@router.post("/clubs", status_code=status.HTTP_201_CREATED)
async def create_club(
    payload: SuperAdminCreateClubRequest,
    actor: User = Depends(require_permission("org:approve")),
    db: AsyncSession = Depends(get_db),
):
    return await super_admin_service.create_club_with_optional_admin(
        db,
        name=payload.name,
        slug=payload.slug,
        org_type=payload.org_type,
        institution=payload.institution,
        description=payload.description,
        logo_url=payload.logo_url,
        contact_email=payload.contact_email,
        is_active=payload.is_active,
        admin_full_name=payload.admin_full_name,
        admin_email=payload.admin_email,
        admin_username=payload.admin_username,
        temporary_password=payload.temporary_password,
        actor=actor,
    )


@router.post("/clubs/{club_id}/accounts", status_code=status.HTTP_201_CREATED)
async def create_club_admin_account(
    club_id: UUID,
    payload: ProvisionClubAdminRequest,
    actor: User = Depends(require_permission("role:assign")),
    db: AsyncSession = Depends(get_db),
):
    return await super_admin_service.provision_club_admin_account(
        db,
        club_id=club_id,
        full_name=payload.full_name,
        email=payload.email,
        username=payload.username,
        temporary_password=payload.temporary_password,
        is_active=payload.is_active,
        actor=actor,
    )


@router.patch("/clubs/{club_id}/accounts/{user_id}")
async def update_club_admin_account(
    club_id: UUID,
    user_id: UUID,
    payload: UpdateClubAdminRequest,
    actor: User = Depends(require_permission("role:assign")),
    db: AsyncSession = Depends(get_db),
):
    return await super_admin_service.update_club_admin_account(
        db,
        club_id=club_id,
        user_id=user_id,
        is_active=payload.is_active,
        full_name=payload.full_name,
        revoke_admin_role=payload.revoke_admin_role,
        actor=actor,
    )


@router.post("/clubs/{club_id}/accounts/{user_id}/reset-access")
async def reset_club_admin_access(
    club_id: UUID,
    user_id: UUID,
    payload: ResetClubAdminAccessRequest,
    actor: User = Depends(require_permission("role:assign")),
    db: AsyncSession = Depends(get_db),
):
    return await super_admin_service.reset_club_admin_access(
        db,
        club_id=club_id,
        user_id=user_id,
        temporary_password=payload.temporary_password,
        actor=actor,
    )


@router.post("/users/{user_id}/revoke-sessions", response_model=MessageResponse)
async def revoke_user_sessions(
    user_id: UUID,
    actor: User = Depends(require_permission("user:manage")),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    await record_audit_log(
        db,
        action="SUPER_ADMIN_REVOKED_USER_SESSIONS",
        entity_type="user",
        entity_id=str(user_id),
        actor_user_id=actor.id,
    )
    await db.commit()
    return MessageResponse(message="All active sessions for this user have been revoked.")
