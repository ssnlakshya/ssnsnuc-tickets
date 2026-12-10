from datetime import date, datetime, timezone
from typing import Literal, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import require_permission
from app.models.identity import RefreshToken, User
from app.schemas.common import MessageResponse
from app.schemas.payments import (
    BatchApproveRequest,
    FinanceApproveRequest,
    FinanceHoldRequest,
    FinanceRejectRequest,
)
from app.services import super_admin_service, verification_service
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


@router.get("/payments/summary")
async def get_super_admin_payment_summary(
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    _: User = Depends(require_permission("payment:view_queue")),
    db: AsyncSession = Depends(get_db),
):
    return await verification_service.get_finance_summary(db, date_from=date_from, date_to=date_to)


@router.get("/payments")
async def list_super_admin_payments(
    q: Optional[str] = Query(default=None),
    event_id: Optional[UUID] = Query(default=None),
    organization_id: Optional[UUID] = Query(default=None),
    status: Optional[str] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    duplicate_only: bool = Query(default=False),
    overdue_only: bool = Query(default=False),
    sort: Literal["oldest_pending", "newest"] = Query(default="oldest_pending"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _: User = Depends(require_permission("payment:view_queue")),
    db: AsyncSession = Depends(get_db),
):
    return await verification_service.list_payments_paginated(
        db,
        q=q,
        event_id=event_id,
        organization_id=organization_id,
        status_filter=status,
        date_from=date_from,
        date_to=date_to,
        duplicate_only=duplicate_only,
        overdue_only=overdue_only,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/payments/{payment_id}")
async def get_super_admin_payment_detail(
    payment_id: UUID,
    _: User = Depends(require_permission("payment:view_queue")),
    db: AsyncSession = Depends(get_db),
):
    return await verification_service.get_payment_detail(db, payment_id)


@router.post("/payments/batch-approve")
async def batch_approve_super_admin_payments(
    payload: BatchApproveRequest,
    reviewer: User = Depends(require_permission("payment:verify")),
    db: AsyncSession = Depends(get_db),
):
    return await verification_service.batch_approve_payments(
        db, payload.items, payload.internal_notes, reviewer
    )


@router.post("/payments/{payment_id}/approve")
async def approve_super_admin_payment(
    payment_id: UUID,
    payload: FinanceApproveRequest,
    reviewer: User = Depends(require_permission("payment:verify")),
    db: AsyncSession = Depends(get_db),
):
    return await verification_service.approve_payment(
        db,
        payment_id,
        payload.merchant_transaction_id,
        payload.internal_notes,
        reviewer,
        confirmed_bank_utr=payload.confirmed_bank_utr,
        confirmed_amount_paise=payload.confirmed_amount_paise,
        transaction_date=payload.transaction_date,
        transaction_timestamp=payload.transaction_timestamp,
        verification_evidence_ref=payload.verification_evidence_ref,
        confirm_bank_record_checked=payload.confirm_bank_record_checked,
    )


@router.post("/payments/{payment_id}/reject")
async def reject_super_admin_payment(
    payment_id: UUID,
    payload: FinanceRejectRequest,
    reviewer: User = Depends(require_permission("payment:verify")),
    db: AsyncSession = Depends(get_db),
):
    return await verification_service.reject_payment(
        db, payment_id, payload.reason, payload.allow_resubmission, payload.internal_notes, reviewer
    )


@router.post("/payments/{payment_id}/hold")
async def hold_super_admin_payment(
    payment_id: UUID,
    payload: FinanceHoldRequest,
    reviewer: User = Depends(require_permission("payment:verify")),
    db: AsyncSession = Depends(get_db),
):
    return await verification_service.hold_payment(
        db, payment_id, payload.reason, payload.allow_utr_correction, payload.internal_notes, reviewer
    )
