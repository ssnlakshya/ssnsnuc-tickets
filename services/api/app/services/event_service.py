from datetime import datetime, timedelta, timezone
from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.models.event import (
    Event,
    EventApprovalHistory,
    EventCategory,
    EventCheckpoint,
    EventFaq,
    EventRegistrationForm,
    RegistrationFormField,
    SavedEvent,
    TicketEntitlement,
    TicketInventory,
    TicketType,
    Venue,
)
from app.models.festival import Festival
from app.models.identity import User
from app.models.organization import Organization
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
from app.services.audit_service import record_audit_log
from app.services.organization_service import slugify, to_org_summary
from app.services.rbac_service import require_scoped_permission


def _utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt


def _compute_cta_and_pricing(event: Event, now: datetime) -> Tuple[int, bool, int, str]:
    active_tickets = [t for t in event.ticket_types if t.is_active and t.is_visible]
    if active_tickets:
        min_price = min(t.price_paise for t in active_tickets)
        is_free = all(t.price_paise == 0 for t in active_tickets)
        total_avail = sum(t.inventory.available_count if t.inventory else 0 for t in active_tickets)
    else:
        min_price = 0
        is_free = True
        total_avail = event.max_capacity or 0

    if event.status == "CANCELLED":
        cta = "CANCELLED"
    elif event.status in {"REGISTRATION_CLOSED", "COMPLETED", "ARCHIVED"}:
        cta = "REGISTRATION_CLOSED"
    elif event.reg_open_at and now < _utc(event.reg_open_at):
        cta = "COMING_SOON"
    elif event.reg_close_at and now > _utc(event.reg_close_at):
        cta = "REGISTRATION_CLOSED"
    elif active_tickets and total_avail <= 0:
        cta = "JOIN_WAITLIST" if event.is_waitlist_enabled else "SOLD_OUT"
    else:
        cta = "REGISTER_FREE" if is_free else "BOOK_TICKETS"

    return min_price, is_free, total_avail, cta


def to_event_summary(event: Event) -> EventSummaryResponse:
    now = datetime.now(timezone.utc)
    min_price, is_free, total_avail, cta = _compute_cta_and_pricing(event, now)
    venue_name = event.venue.name if event.venue else event.custom_venue_name
    return EventSummaryResponse(
        id=event.id,
        title=event.title,
        slug=event.slug,
        short_description=event.short_description,
        poster_url=event.poster_url,
        banner_url=event.banner_url,
        category_name=event.category.name if event.category else None,
        category_slug=event.category.slug if event.category else None,
        organization_id=event.organization_id,
        organization_name=event.organization.name if event.organization else "SSN Lakshya",
        organization_slug=event.organization.slug if event.organization else "ssn-lakshya",
        festival_id=event.festival_id,
        festival_name=event.festival.name if event.festival else None,
        venue_name=venue_name,
        start_at=event.start_at,
        end_at=event.end_at,
        reg_open_at=event.reg_open_at,
        reg_close_at=event.reg_close_at,
        is_team_event=event.is_team_event,
        min_team_size=event.min_team_size,
        max_team_size=event.max_team_size,
        is_featured=event.is_featured,
        is_waitlist_enabled=event.is_waitlist_enabled,
        visibility=event.visibility,
        status=event.status,
        min_price_paise=min_price,
        is_free=is_free,
        total_available=total_avail,
        cta_state=cta,
    )


def _event_load_options():
    return [
        selectinload(Event.organization),
        selectinload(Event.festival),
        selectinload(Event.category),
        selectinload(Event.venue),
        selectinload(Event.ticket_types).selectinload(TicketType.inventory),
        selectinload(Event.faqs),
        selectinload(Event.registration_forms).selectinload(EventRegistrationForm.fields),
    ]


async def create_event(db: AsyncSession, payload: EventCreate, actor: User) -> Event:
    await require_scoped_permission(db, actor.id, "event:create", organization_id=payload.organization_id)

    org = (await db.execute(select(Organization).where(Organization.id == payload.organization_id))).scalar_one_or_none()
    if not org:
        raise NotFoundError("Organization not found.")

    base_slug = slugify(payload.slug or payload.title)
    slug = base_slug
    suffix = 1
    while (await db.execute(select(Event).where(Event.slug == slug))).scalar_one_or_none() is not None:
        suffix += 1
        slug = f"{base_slug}-{suffix}"

    if payload.end_at <= payload.start_at:
        raise AppError("INVALID_EVENT_DATES", "Event end time must be after start time.")

    event = Event(
        organization_id=payload.organization_id,
        festival_id=payload.festival_id,
        festival_day_id=payload.festival_day_id,
        category_id=payload.category_id,
        venue_id=payload.venue_id,
        custom_venue_name=payload.custom_venue_name,
        title=payload.title.strip(),
        slug=slug,
        short_description=payload.short_description,
        description=payload.description,
        highlights=payload.highlights,
        rules=payload.rules,
        eligibility_policy=payload.eligibility_policy,
        eligibility_notes=payload.eligibility_notes,
        refund_policy=payload.refund_policy,
        contact_name=payload.contact_name,
        contact_email=payload.contact_email or org.contact_email,
        contact_phone=payload.contact_phone or org.contact_phone,
        poster_url=payload.poster_url,
        banner_url=payload.banner_url,
        start_at=payload.start_at,
        end_at=payload.end_at,
        reg_open_at=payload.reg_open_at,
        reg_close_at=payload.reg_close_at,
        max_capacity=payload.max_capacity,
        is_team_event=payload.is_team_event,
        min_team_size=payload.min_team_size,
        max_team_size=payload.max_team_size,
        is_featured=payload.is_featured,
        is_waitlist_enabled=payload.is_waitlist_enabled,
        visibility=payload.visibility,
        status="DRAFT",
        created_by=actor.id,
    )
    db.add(event)
    await db.flush()

    # Default main gate checkpoint for event
    checkpoint = EventCheckpoint(event_id=event.id, festival_id=event.festival_id, name="Main Entry Gate")
    db.add(checkpoint)
    await db.flush()

    for idx, faq in enumerate(payload.faqs):
        db.add(EventFaq(event_id=event.id, question=faq.question, answer=faq.answer, sort_order=idx))

    if payload.registration_fields:
        form = EventRegistrationForm(event_id=event.id, version=1, is_active=True)
        db.add(form)
        await db.flush()
        for idx, field in enumerate(payload.registration_fields):
            db.add(
                RegistrationFormField(
                    form_id=form.id,
                    field_key=field.field_key,
                    label=field.label,
                    field_type=field.field_type,
                    is_required=field.is_required,
                    options_json=field.options_json,
                    sort_order=idx,
                )
            )

    for idx, tt_in in enumerate(payload.ticket_types):
        await _create_ticket_type_for_event(db, event.id, tt_in, sort_order=idx, default_checkpoint_id=checkpoint.id)

    await record_audit_log(
        db,
        action="EVENT_CREATED",
        entity_type="event",
        entity_id=str(event.id),
        actor_user_id=actor.id,
        organization_id=event.organization_id,
        event_id=event.id,
        after_json={"title": event.title, "status": event.status},
    )
    await db.commit()
    return await get_event_by_id_loaded(db, event.id)


async def _create_ticket_type_for_event(
    db: AsyncSession,
    event_id: UUID,
    tt_in: TicketTypeCreate,
    *,
    sort_order: int = 0,
    default_checkpoint_id: Optional[UUID] = None,
) -> TicketType:
    tt = TicketType(
        event_id=event_id,
        name=tt_in.name.strip(),
        description=tt_in.description,
        price_paise=tt_in.price_paise,
        total_capacity=tt_in.total_capacity,
        sales_start_at=tt_in.sales_start_at,
        sales_end_at=tt_in.sales_end_at,
        min_per_booking=tt_in.min_per_booking,
        max_per_booking=tt_in.max_per_booking,
        is_team_ticket=tt_in.is_team_ticket,
        pricing_mode=tt_in.pricing_mode,
        eligibility_override=tt_in.eligibility_override,
        is_visible=tt_in.is_visible,
        is_active=tt_in.is_active,
        sort_order=sort_order,
    )
    db.add(tt)
    await db.flush()
    db.add(
        TicketInventory(
            ticket_type_id=tt.id,
            total_capacity=tt.total_capacity,
            available_count=tt.total_capacity,
            reserved_count=0,
            pending_verification_count=0,
            confirmed_count=0,
            cancelled_held_count=0,
        )
    )
    db.add(
        TicketEntitlement(
            ticket_type_id=tt.id,
            event_id=event_id,
            checkpoint_id=default_checkpoint_id,
            max_checkins=1,
            allow_reentry=False,
        )
    )
    return tt


async def add_ticket_type(db: AsyncSession, event_id: UUID, tt_in: TicketTypeCreate, actor: User) -> TicketType:
    event = (await db.execute(select(Event).where(Event.id == event_id))).scalar_one_or_none()
    if not event:
        raise NotFoundError("Event not found.")
    await require_scoped_permission(db, actor.id, "ticket:manage", organization_id=event.organization_id, event_id=event.id)
    cp = (await db.execute(select(EventCheckpoint).where(EventCheckpoint.event_id == event_id))).scalars().first()
    tt = await _create_ticket_type_for_event(db, event_id, tt_in, default_checkpoint_id=cp.id if cp else None)
    await db.commit()
    return (
        await db.execute(select(TicketType).options(selectinload(TicketType.inventory)).where(TicketType.id == tt.id))
    ).scalar_one()


async def update_event(db: AsyncSession, event_id: UUID, payload: EventUpdate, actor: User) -> Event:
    event = await get_event_by_id_loaded(db, event_id)
    await require_scoped_permission(db, actor.id, "event:edit", organization_id=event.organization_id, event_id=event.id)

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(event, k, v)

    await record_audit_log(
        db,
        action="EVENT_UPDATED",
        entity_type="event",
        entity_id=str(event.id),
        actor_user_id=actor.id,
        organization_id=event.organization_id,
        event_id=event.id,
        after_json={k: str(v) for k, v in updates.items()},
    )
    await db.commit()
    return await get_event_by_id_loaded(db, event.id)


async def submit_event_for_approval(db: AsyncSession, event_id: UUID, actor: User) -> Event:
    event = await get_event_by_id_loaded(db, event_id)
    await require_scoped_permission(db, actor.id, "event:submit", organization_id=event.organization_id, event_id=event.id)
    if event.status not in {"DRAFT", "CHANGES_REQUESTED"}:
        raise ConflictError(f"Cannot submit event from status '{event.status}'.")

    prev = event.status
    event.status = "PENDING_APPROVAL"
    db.add(EventApprovalHistory(event_id=event.id, from_status=prev, to_status="PENDING_APPROVAL", acted_by=actor.id))
    await record_audit_log(
        db,
        action="EVENT_SUBMITTED_FOR_APPROVAL",
        entity_type="event",
        entity_id=str(event.id),
        actor_user_id=actor.id,
        organization_id=event.organization_id,
        event_id=event.id,
    )
    await db.commit()
    return await get_event_by_id_loaded(db, event.id)


async def decide_event_approval(db: AsyncSession, event_id: UUID, payload: EventApprovalDecision, actor: User) -> Event:
    event = await get_event_by_id_loaded(db, event_id)
    await require_scoped_permission(db, actor.id, "event:approve", organization_id=event.organization_id)

    prev = event.status
    mapping = {
        "APPROVE": "PUBLISHED",
        "REQUEST_CHANGES": "CHANGES_REQUESTED",
        "REJECT": "DRAFT",
        "CANCEL": "CANCELLED",
    }
    target = mapping[payload.decision]
    event.status = target
    if target == "PUBLISHED" and not event.published_at:
        event.published_at = datetime.now(timezone.utc)

    db.add(
        EventApprovalHistory(
            event_id=event.id,
            from_status=prev,
            to_status=target,
            acted_by=actor.id,
            comment=payload.comment,
        )
    )
    await record_audit_log(
        db,
        action=f"EVENT_APPROVAL_{payload.decision}",
        entity_type="event",
        entity_id=str(event.id),
        actor_user_id=actor.id,
        organization_id=event.organization_id,
        event_id=event.id,
        after_json={"from": prev, "to": target, "comment": payload.comment},
    )
    await db.commit()
    return await get_event_by_id_loaded(db, event.id)


async def get_event_by_id_loaded(db: AsyncSession, event_id: UUID) -> Event:
    stmt = select(Event).options(*_event_load_options()).where(Event.id == event_id)
    ev = (await db.execute(stmt)).scalar_one_or_none()
    if not ev:
        raise NotFoundError("Event not found.")
    return ev


async def get_event_detail_by_slug_or_id(db: AsyncSession, slug_or_id: str, user: Optional[User] = None) -> EventDetailResponse:
    stmt = select(Event).options(*_event_load_options())
    try:
        uid = UUID(slug_or_id)
        stmt = stmt.where(Event.id == uid)
    except ValueError:
        stmt = stmt.where(Event.slug == slug_or_id)

    ev = (await db.execute(stmt)).scalar_one_or_none()
    if not ev or (ev.status not in {"PUBLISHED", "REGISTRATION_CLOSED", "COMPLETED"}):
        raise NotFoundError("Published event not found.")

    summary = to_event_summary(ev)
    tickets = [
        TicketTypeResponse(
            id=t.id,
            event_id=t.event_id,
            festival_id=t.festival_id,
            name=t.name,
            description=t.description,
            price_paise=t.price_paise,
            total_capacity=t.total_capacity,
            available_count=t.inventory.available_count if t.inventory else t.total_capacity,
            reserved_count=t.inventory.reserved_count if t.inventory else 0,
            pending_verification_count=t.inventory.pending_verification_count if t.inventory else 0,
            confirmed_count=t.inventory.confirmed_count if t.inventory else 0,
            min_per_booking=t.min_per_booking,
            max_per_booking=t.max_per_booking,
            is_team_ticket=t.is_team_ticket,
            pricing_mode=t.pricing_mode,
            is_visible=t.is_visible,
            is_active=t.is_active,
        )
        for t in ev.ticket_types
        if t.is_visible and t.is_active
    ]

    active_form = next((f for f in ev.registration_forms if f.is_active), None)
    reg_fields = []
    if active_form:
        reg_fields = [
            {
                "id": str(fld.id),
                "field_key": fld.field_key,
                "label": fld.label,
                "field_type": fld.field_type,
                "is_required": fld.is_required,
                "options_json": fld.options_json,
            }
            for fld in active_form.fields
        ]

    related_stmt = (
        select(Event)
        .options(*_event_load_options())
        .where(Event.status == "PUBLISHED", Event.id != ev.id)
        .order_by(Event.start_at.asc())
        .limit(4)
    )
    related = [to_event_summary(r) for r in (await db.execute(related_stmt)).scalars().all()]

    is_saved = False
    if user:
        saved_row = (
            await db.execute(
                select(SavedEvent).where(SavedEvent.user_id == user.id, SavedEvent.event_id == ev.id)
            )
        ).scalar_one_or_none()
        is_saved = saved_row is not None

    return EventDetailResponse(
        **summary.model_dump(),
        description=ev.description,
        highlights=ev.highlights,
        rules=ev.rules,
        eligibility_policy=ev.eligibility_policy,
        eligibility_notes=ev.eligibility_notes,
        refund_policy=ev.refund_policy,
        contact_name=ev.contact_name,
        contact_email=ev.contact_email,
        contact_phone=ev.contact_phone,
        max_capacity=ev.max_capacity,
        ticket_types=tickets,
        faqs=[{"id": str(f.id), "question": f.question, "answer": f.answer} for f in ev.faqs],
        registration_form_id=active_form.id if active_form else None,
        registration_fields=reg_fields,
        related_events=related,
        is_saved=is_saved,
    )


async def search_published_events(
    db: AsyncSession,
    *,
    q: Optional[str] = None,
    category: Optional[str] = None,
    club: Optional[str] = None,
    institution: Optional[str] = None,
    venue_id: Optional[UUID] = None,
    is_free: Optional[bool] = None,
    min_price_paise: Optional[int] = None,
    max_price_paise: Optional[int] = None,
    availability: Optional[str] = None,
    festival_slug: Optional[str] = None,
    participation: Optional[str] = None,
    date_range: Optional[str] = None,
    page: int = 1,
    page_size: int = 12,
) -> tuple[List[EventSummaryResponse], int]:
    stmt = select(Event).options(*_event_load_options()).where(Event.status == "PUBLISHED")

    if q:
        pat = f"%{q.strip()}%"
        stmt = stmt.where(or_(Event.title.ilike(pat), Event.short_description.ilike(pat), Event.description.ilike(pat)))

    if participation == "team":
        stmt = stmt.where(Event.is_team_event.is_(True))
    elif participation == "individual":
        stmt = stmt.where(Event.is_team_event.is_(False))

    if venue_id:
        stmt = stmt.where(Event.venue_id == venue_id)

    now = datetime.now(timezone.utc)
    if date_range == "today":
        end_today = now.replace(hour=23, minute=59, second=59)
        stmt = stmt.where(Event.start_at >= now - timedelta(hours=6), Event.start_at <= end_today)
    elif date_range == "weekend":
        days_until_sat = (5 - now.weekday()) % 7
        sat = (now + timedelta(days=days_until_sat)).replace(hour=0, minute=0, second=0)
        sun_end = sat + timedelta(days=2)
        stmt = stmt.where(Event.start_at >= sat, Event.start_at <= sun_end)
    elif date_range == "upcoming":
        stmt = stmt.where(Event.start_at >= now)

    all_matching = list((await db.execute(stmt.order_by(Event.start_at.asc()))).scalars().all())
    filtered: List[EventSummaryResponse] = []
    for ev in all_matching:
        if category and (not ev.category or ev.category.slug != category):
            continue
        if club and (not ev.organization or (ev.organization.slug != club and str(ev.organization.id) != club)):
            continue
        if institution and ev.organization and ev.organization.institution not in {institution, "BOTH"}:
            continue
        if festival_slug and (not ev.festival or ev.festival.slug != festival_slug):
            continue

        summary = to_event_summary(ev)
        if is_free is True and not summary.is_free:
            continue
        if is_free is False and summary.is_free:
            continue
        if min_price_paise is not None and summary.min_price_paise < min_price_paise:
            continue
        if max_price_paise is not None and summary.min_price_paise > max_price_paise:
            continue
        if availability == "available" and summary.total_available <= 0:
            continue
        filtered.append(summary)

    total = len(filtered)
    start_idx = (page - 1) * page_size
    return filtered[start_idx : start_idx + page_size], total


async def build_explore_feed(db: AsyncSession) -> ExploreResponse:
    published_stmt = select(Event).options(*_event_load_options()).where(Event.status == "PUBLISHED").order_by(Event.start_at.asc())
    events = list((await db.execute(published_stmt)).scalars().all())
    summaries = [to_event_summary(e) for e in events]

    now = datetime.now(timezone.utc)
    today_end = now.replace(hour=23, minute=59, second=59)
    days_until_sat = (5 - now.weekday()) % 7
    sat_start = (now + timedelta(days=days_until_sat)).replace(hour=0, minute=0, second=0)
    sun_end = sat_start + timedelta(days=2)

    # Trending ranked by confirmed + reserved demand
    def _demand(ev: Event) -> int:
        return sum((t.inventory.confirmed_count + t.inventory.pending_verification_count) if t.inventory else 0 for t in ev.ticket_types)

    trending_events = [to_event_summary(e) for e in sorted(events, key=_demand, reverse=True)[:8]]
    recently_announced = [to_event_summary(e) for e in sorted(events, key=lambda x: x.published_at or x.created_at, reverse=True)[:8]]

    orgs = list(
        (
            await db.execute(
                select(Organization).where(Organization.is_active.is_(True), Organization.verification_status == "VERIFIED").order_by(Organization.name.asc())
            )
        )
        .scalars()
        .all()
    )
    fests = list((await db.execute(select(Festival).where(Festival.status == "PUBLISHED").order_by(Festival.start_date.asc()))).scalars().all())
    cats = list((await db.execute(select(EventCategory).order_by(EventCategory.sort_order.asc()))).scalars().all())
    venues = list((await db.execute(select(Venue).where(Venue.is_active.is_(True)).order_by(Venue.name.asc()))).scalars().all())

    return ExploreResponse(
        featured=[s for s in summaries if s.is_featured][:6] or summaries[:4],
        upcoming=[s for s in summaries if _utc(s.start_at) >= now][:10],
        trending=trending_events,
        happening_today=[s for s in summaries if now - timedelta(hours=6) <= _utc(s.start_at) <= today_end][:8],
        this_weekend=[s for s in summaries if sat_start <= _utc(s.start_at) <= sun_end][:8],
        free_events=[s for s in summaries if s.is_free][:8],
        technical=[s for s in summaries if s.category_slug == "technical"][:8],
        cultural=[s for s in summaries if s.category_slug == "cultural"][:8],
        workshops=[s for s in summaries if s.category_slug == "workshops"][:8],
        competitions=[s for s in summaries if s.category_slug == "competitions"][:8],
        sports=[s for s in summaries if s.category_slug == "sports"][:8],
        recently_announced=recently_announced,
        clubs=[to_org_summary(o) for o in orgs],
        festivals=[
            {
                "id": str(f.id),
                "name": f.name,
                "slug": f.slug,
                "edition": f.edition,
                "tagline": f.tagline,
                "banner_url": f.banner_url,
                "start_date": f.start_date.isoformat(),
                "end_date": f.end_date.isoformat(),
            }
            for f in fests
        ],
        categories=[{"id": str(c.id), "name": c.name, "slug": c.slug, "icon": c.icon} for c in cats],
        venues=[{"id": str(v.id), "name": v.name, "institution": v.institution} for v in venues],
    )
