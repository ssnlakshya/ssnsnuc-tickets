from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies.auth import get_current_user, get_optional_current_user, require_permission
from app.models.event import Event, SavedEvent
from app.models.identity import User
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.events import (
    EventApprovalDecision,
    EventCreate,
    EventDetailResponse,
    EventSummaryResponse,
    EventUpdate,
    ExploreResponse,
    TicketTypeCreate,
    TicketTypeResponse,
)
from app.services import event_service, member_service, reconciliation
from app.services.rbac_service import user_has_permission

router = APIRouter(prefix="/events", tags=["Events & Discovery"])


class AssignEventStaffRequest(BaseModel):
    user_id: UUID
    can_scan: bool = True


@router.get("/explore", response_model=ExploreResponse)
async def get_explore(db: AsyncSession = Depends(get_db)):
    return await event_service.build_explore_feed(db)


@router.get("", response_model=PaginatedResponse[EventSummaryResponse])
async def search_events(
    q: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    club: Optional[str] = Query(default=None),
    institution: Optional[str] = Query(default=None),
    venue_id: Optional[UUID] = Query(default=None),
    is_free: Optional[bool] = Query(default=None),
    min_price_paise: Optional[int] = Query(default=None, ge=0),
    max_price_paise: Optional[int] = Query(default=None, ge=0),
    availability: Optional[str] = Query(default=None),
    festival: Optional[str] = Query(default=None),
    participation: Optional[str] = Query(default=None),
    date_range: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    items, total = await event_service.search_published_events(
        db,
        q=q,
        category=category,
        club=club,
        institution=institution,
        venue_id=venue_id,
        is_free=is_free,
        min_price_paise=min_price_paise,
        max_price_paise=max_price_paise,
        availability=availability,
        festival_slug=festival,
        participation=participation,
        date_range=date_range,
        page=page,
        page_size=page_size,
    )
    total_pages = max(1, (total + page_size - 1) // page_size) if total else 0
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size, total_pages=total_pages)


@router.get("/manage", response_model=List[EventSummaryResponse])
async def list_manageable_events(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Event).options(*event_service._event_load_options()).order_by(Event.created_at.desc())
    if status_filter:
        stmt = stmt.where(Event.status == status_filter)
    events = list((await db.execute(stmt)).scalars().all())
    visible = []
    for ev in events:
        can_approve = await user_has_permission(db, current_user.id, "event:approve", organization_id=ev.organization_id)
        can_edit = await user_has_permission(
            db, current_user.id, "event:edit", organization_id=ev.organization_id, event_id=ev.id
        )
        if can_approve or can_edit:
            visible.append(event_service.to_event_summary(ev))
    return visible


@router.get("/saved", response_model=List[EventSummaryResponse])
async def list_saved_events(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    saved_ids = list(
        (await db.execute(select(SavedEvent.event_id).where(SavedEvent.user_id == current_user.id))).scalars().all()
    )
    if not saved_ids:
        return []
    events = (
        await db.execute(
            select(Event)
            .options(*event_service._event_load_options())
            .where(Event.id.in_(saved_ids), Event.status == "PUBLISHED")
        )
    ).scalars().all()
    return [event_service.to_event_summary(e) for e in events]


@router.get("/{event_id}/manage-detail", response_model=EventDetailResponse)
async def get_event_manage_detail(
    event_id: UUID,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await event_service.get_event_detail_for_manager(db, event_id, actor)


@router.get("/{event_id}/registrations")
async def get_event_registrations(
    event_id: UUID,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    q: Optional[str] = Query(default=None),
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await event_service.list_event_registrations(db, event_id, actor, status_filter=status_filter, q=q)


@router.post("/{event_id}/registrations/verify-csv")
async def verify_event_registrations_csv(
    event_id: UUID,
    file: UploadFile = File(...),
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    raw_bytes = await file.read()
    return await event_service.verify_event_registrations_csv(
        db,
        event_id,
        raw_bytes,
        file.filename or "attendees.csv",
        actor,
    )


@router.post("/{event_id}/bank-statement")
async def upload_event_bank_statement_csv(
    event_id: UUID,
    file: UploadFile = File(...),
    bank_profile: Optional[str] = Form(default="GENERIC"),
    column_mapping_json: Optional[str] = Form(default=None),
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    raw_bytes = await file.read()
    return await reconciliation.process_event_bank_statement_csv(
        db,
        event_id=event_id,
        file_bytes=raw_bytes,
        filename=file.filename or "bank-statement.csv",
        column_mapping_json=column_mapping_json,
        bank_profile=bank_profile,
        actor=actor,
    )


@router.post("/{event_id}/reconcile-existing")
async def reconcile_existing_event_bank_records(
    event_id: UUID,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await reconciliation.reconcile_existing_transactions_for_event(
        db,
        event_id=event_id,
        actor=actor,
    )


@router.get("/{slug_or_id}", response_model=EventDetailResponse)
async def get_event_detail(
    slug_or_id: str,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await event_service.get_event_detail_by_slug_or_id(db, slug_or_id, current_user)


@router.post("", response_model=EventSummaryResponse, status_code=status.HTTP_201_CREATED)
async def create_event(
    payload: EventCreate,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ev = await event_service.create_event(db, payload, actor)
    return event_service.to_event_summary(ev)


@router.patch("/{event_id}", response_model=EventSummaryResponse)
async def update_event(
    event_id: UUID,
    payload: EventUpdate,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ev = await event_service.update_event(db, event_id, payload, actor)
    return event_service.to_event_summary(ev)


@router.post("/{event_id}/publish", response_model=EventSummaryResponse)
async def publish_event(
    event_id: UUID,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ev = await event_service.publish_event(db, event_id, actor)
    return event_service.to_event_summary(ev)


@router.post("/{event_id}/submit", response_model=EventSummaryResponse)
async def submit_event(
    event_id: UUID,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ev = await event_service.submit_event_for_approval(db, event_id, actor)
    return event_service.to_event_summary(ev)


@router.post("/{event_id}/approval", response_model=EventSummaryResponse)
async def approve_or_reject_event(
    event_id: UUID,
    payload: EventApprovalDecision,
    actor: User = Depends(require_permission("event:approve")),
    db: AsyncSession = Depends(get_db),
):
    ev = await event_service.decide_event_approval(db, event_id, payload, actor)
    return event_service.to_event_summary(ev)


@router.post("/{event_id}/ticket-types", response_model=TicketTypeResponse, status_code=status.HTTP_201_CREATED)
async def add_ticket_type(
    event_id: UUID,
    payload: TicketTypeCreate,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tt = await event_service.add_ticket_type(db, event_id, payload, actor)
    return TicketTypeResponse(
        id=tt.id,
        event_id=tt.event_id,
        festival_id=tt.festival_id,
        name=tt.name,
        description=tt.description,
        price_paise=tt.price_paise,
        total_capacity=tt.total_capacity,
        available_count=tt.inventory.available_count if tt.inventory else tt.total_capacity,
        reserved_count=tt.inventory.reserved_count if tt.inventory else 0,
        pending_verification_count=tt.inventory.pending_verification_count if tt.inventory else 0,
        confirmed_count=tt.inventory.confirmed_count if tt.inventory else 0,
        min_per_booking=tt.min_per_booking,
        max_per_booking=tt.max_per_booking,
        is_team_ticket=tt.is_team_ticket,
        pricing_mode=tt.pricing_mode,
        is_visible=tt.is_visible,
        is_active=tt.is_active,
    )


@router.post("/{event_id}/save", response_model=MessageResponse)
async def save_event(
    event_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    existing = (
        await db.execute(select(SavedEvent).where(SavedEvent.user_id == current_user.id, SavedEvent.event_id == event_id))
    ).scalar_one_or_none()
    if not existing:
        db.add(SavedEvent(user_id=current_user.id, event_id=event_id))
        await db.commit()
    return MessageResponse(message="Event saved.")


@router.delete("/{event_id}/save", response_model=MessageResponse)
async def unsave_event(
    event_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    existing = (
        await db.execute(select(SavedEvent).where(SavedEvent.user_id == current_user.id, SavedEvent.event_id == event_id))
    ).scalar_one_or_none()
    if existing:
        await db.delete(existing)
        await db.commit()
    return MessageResponse(message="Event removed from saved.")


@router.get("/{event_id}/staff")
async def list_event_staff(
    event_id: UUID,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await member_service.list_event_staff(db, event_id, actor)


@router.post("/{event_id}/staff")
async def assign_event_staff(
    event_id: UUID,
    payload: AssignEventStaffRequest,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await member_service.assign_staff_to_event(db, event_id, payload.user_id, payload.can_scan, actor)


@router.delete("/{event_id}/staff/{user_id}", response_model=MessageResponse)
async def revoke_event_staff(
    event_id: UUID,
    user_id: UUID,
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await member_service.revoke_event_staff(db, event_id, user_id, actor)
    return MessageResponse(message="Event scanner assignment revoked.")
