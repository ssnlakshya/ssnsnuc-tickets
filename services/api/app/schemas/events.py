from datetime import datetime
from typing import Any, List, Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    slug: Optional[str] = Field(default=None, max_length=160)
    org_type: Literal[
        "CLUB",
        "TECHNICAL_CLUB",
        "CULTURAL_CLUB",
        "DEPARTMENT",
        "COMMITTEE",
        "FESTIVAL_TEAM",
        "INSTITUTIONAL",
    ] = "CLUB"
    institution: Literal["SSN", "SNUC", "BOTH"] = "SSN"
    description: Optional[str] = None
    logo_url: Optional[str] = None
    cover_url: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    social_links: Optional[dict[str, Any]] = None


class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    description: Optional[str] = None
    logo_url: Optional[str] = None
    cover_url: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    social_links: Optional[dict[str, Any]] = None


class OrganizationSummaryResponse(BaseModel):
    id: UUID
    name: str
    slug: str
    org_type: str
    institution: str
    description: Optional[str] = None
    logo_url: Optional[str] = None
    cover_url: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    social_links: Optional[dict[str, Any]] = None
    verification_status: str
    is_active: bool


class OrgVerifyRequest(BaseModel):
    verification_status: Literal["VERIFIED", "REJECTED"]
    is_active: Optional[bool] = None


class TicketTypeCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    description: Optional[str] = None
    price_paise: int = Field(ge=0, default=0)
    total_capacity: int = Field(gt=0)
    sales_start_at: Optional[datetime] = None
    sales_end_at: Optional[datetime] = None
    min_per_booking: int = Field(ge=1, default=1)
    max_per_booking: int = Field(ge=1, default=5)
    is_team_ticket: bool = False
    pricing_mode: Literal["PER_TICKET", "PER_TEAM"] = "PER_TICKET"
    eligibility_override: Optional[str] = None
    is_visible: bool = True
    is_active: bool = True


class TicketTypeResponse(BaseModel):
    id: UUID
    event_id: Optional[UUID] = None
    festival_id: Optional[UUID] = None
    name: str
    description: Optional[str] = None
    price_paise: int
    total_capacity: int
    available_count: int
    reserved_count: int = 0
    pending_verification_count: int = 0
    confirmed_count: int = 0
    min_per_booking: int
    max_per_booking: int
    is_team_ticket: bool
    pricing_mode: str
    is_visible: bool
    is_active: bool


class EventFaqInput(BaseModel):
    question: str = Field(min_length=2, max_length=400)
    answer: str = Field(min_length=1)


class RegistrationFieldInput(BaseModel):
    field_key: str = Field(min_length=1, max_length=80)
    label: str = Field(min_length=1, max_length=200)
    field_type: Literal[
        "SHORT_TEXT",
        "LONG_TEXT",
        "NUMBER",
        "DROPDOWN",
        "MULTI_CHOICE",
        "CHECKBOX",
        "DATE",
        "EMAIL",
        "PHONE",
    ] = "SHORT_TEXT"
    is_required: bool = False
    options_json: Optional[List[str]] = None


class EventCreate(BaseModel):
    organization_id: UUID
    festival_id: Optional[UUID] = None
    festival_day_id: Optional[UUID] = None
    category_id: Optional[UUID] = None
    venue_id: Optional[UUID] = None
    custom_venue_name: Optional[str] = None
    title: str = Field(min_length=3, max_length=200)
    slug: Optional[str] = None
    short_description: Optional[str] = Field(default=None, max_length=400)
    description: Optional[str] = None
    highlights: Optional[List[str]] = None
    rules: Optional[str] = None
    eligibility_policy: Literal["SSN_ONLY", "SNUC_ONLY", "SSN_SNUC", "ALL_INCLUDING_EXTERNAL"] = "SSN_SNUC"
    eligibility_notes: Optional[str] = None
    refund_policy: Optional[str] = None
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    poster_url: Optional[str] = None
    banner_url: Optional[str] = None
    payment_qr_url: Optional[str] = None
    payment_upi_id: Optional[str] = Field(default=None, max_length=160)
    payment_instructions: Optional[str] = None
    start_at: datetime
    end_at: datetime
    reg_open_at: Optional[datetime] = None
    reg_close_at: Optional[datetime] = None
    max_capacity: Optional[int] = Field(default=None, gt=0)
    is_team_event: bool = False
    min_team_size: int = Field(default=1, ge=1)
    max_team_size: int = Field(default=1, ge=1)
    is_featured: bool = False
    is_waitlist_enabled: bool = False
    visibility: Literal["PUBLIC", "INSTITUTION_ONLY", "INVITE_ONLY"] = "PUBLIC"
    publish_immediately: bool = True
    ticket_types: List[TicketTypeCreate] = []
    faqs: List[EventFaqInput] = []
    registration_fields: List[RegistrationFieldInput] = []


class EventUpdate(BaseModel):
    category_id: Optional[UUID] = None
    venue_id: Optional[UUID] = None
    custom_venue_name: Optional[str] = None
    title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    short_description: Optional[str] = Field(default=None, max_length=400)
    description: Optional[str] = None
    highlights: Optional[List[str]] = None
    rules: Optional[str] = None
    eligibility_policy: Optional[Literal["SSN_ONLY", "SNUC_ONLY", "SSN_SNUC", "ALL_INCLUDING_EXTERNAL"]] = None
    eligibility_notes: Optional[str] = None
    refund_policy: Optional[str] = None
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    poster_url: Optional[str] = None
    banner_url: Optional[str] = None
    payment_qr_url: Optional[str] = None
    payment_upi_id: Optional[str] = Field(default=None, max_length=160)
    payment_instructions: Optional[str] = None
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    reg_open_at: Optional[datetime] = None
    reg_close_at: Optional[datetime] = None
    max_capacity: Optional[int] = None
    is_team_event: Optional[bool] = None
    min_team_size: Optional[int] = None
    max_team_size: Optional[int] = None
    is_featured: Optional[bool] = None
    is_waitlist_enabled: Optional[bool] = None
    visibility: Optional[Literal["PUBLIC", "INSTITUTION_ONLY", "INVITE_ONLY"]] = None


class EventApprovalDecision(BaseModel):
    decision: Literal["APPROVE", "REQUEST_CHANGES", "REJECT", "CANCEL"]
    comment: Optional[str] = Field(default=None, max_length=1000)


class EventSummaryResponse(BaseModel):
    id: UUID
    title: str
    slug: str
    short_description: Optional[str] = None
    poster_url: Optional[str] = None
    banner_url: Optional[str] = None
    payment_qr_url: Optional[str] = None
    payment_upi_id: Optional[str] = None
    payment_instructions: Optional[str] = None
    category_name: Optional[str] = None
    category_slug: Optional[str] = None
    organization_id: UUID
    organization_name: str
    organization_slug: str
    festival_id: Optional[UUID] = None
    festival_name: Optional[str] = None
    venue_name: Optional[str] = None
    start_at: datetime
    end_at: datetime
    reg_open_at: Optional[datetime] = None
    reg_close_at: Optional[datetime] = None
    is_team_event: bool
    min_team_size: int
    max_team_size: int
    is_featured: bool
    is_waitlist_enabled: bool
    visibility: str
    status: str
    min_price_paise: int
    is_free: bool
    total_available: int
    cta_state: str


class EventDetailResponse(EventSummaryResponse):
    description: Optional[str] = None
    highlights: Optional[List[str]] = None
    rules: Optional[str] = None
    eligibility_policy: str
    eligibility_notes: Optional[str] = None
    refund_policy: Optional[str] = None
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    max_capacity: Optional[int] = None
    ticket_types: List[TicketTypeResponse] = []
    faqs: List[dict] = []
    registration_form_id: Optional[UUID] = None
    registration_fields: List[dict] = []
    related_events: List[EventSummaryResponse] = []
    is_saved: bool = False


class ExploreResponse(BaseModel):
    featured: List[EventSummaryResponse]
    upcoming: List[EventSummaryResponse]
    trending: List[EventSummaryResponse]
    happening_today: List[EventSummaryResponse]
    this_weekend: List[EventSummaryResponse]
    free_events: List[EventSummaryResponse]
    technical: List[EventSummaryResponse]
    cultural: List[EventSummaryResponse]
    workshops: List[EventSummaryResponse]
    competitions: List[EventSummaryResponse]
    sports: List[EventSummaryResponse]
    recently_announced: List[EventSummaryResponse]
    clubs: List[OrganizationSummaryResponse]
    festivals: List[dict]
    categories: List[dict]
    venues: List[dict]
