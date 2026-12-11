export type Institution = "SSN" | "SNUC" | "EXTERNAL";

export type RoleName =
  | "SUPER_ADMIN"
  | "ADMIN"
  | "CLUB_MEMBER"
  | "STUDENT";

export interface UserProfile {
  full_name: string;
  phone?: string | null;
  institution: Institution;
  department?: string | null;
  year_of_study?: string | null;
  roll_number?: string | null;
  avatar_url?: string | null;
}

export interface RoleAssignmentSummary {
  id: string;
  role_name: RoleName | string;
  organization_id?: string | null;
  event_id?: string | null;
  festival_id?: string | null;
  is_active: boolean;
}

export interface UserMembershipSummary {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  role_title: string;
}

export interface WorkspaceAvailability {
  student: boolean;
  operations: boolean;
  admin: boolean;
  super_admin: boolean;
  default_route: string;
}

export interface User {
  id: string;
  email: string;
  username?: string | null;
  is_email_verified: boolean;
  is_institutionally_verified?: boolean;
  must_change_password?: boolean;
  is_active: boolean;
  is_suspended: boolean;
  last_login_at?: string | null;
  created_at: string;
  profile?: UserProfile | null;
  roles: RoleAssignmentSummary[];
  permissions: string[];
  memberships?: UserMembershipSummary[];
  workspaces?: WorkspaceAvailability;
}

export interface RegistrationAuthorizationResponse {
  registration_token: string;
  email: string;
  expires_in_seconds: number;
}

export interface TokenPairResponse {
  access_token: string;
  refresh_token: string;
  token_type: "bearer";
  expires_in_seconds: number;
  user: User;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  };
}

export interface OrganizationSummary {
  id: string;
  name: string;
  slug: string;
  org_type: string;
  institution: string;
  description?: string | null;
  logo_url?: string | null;
  cover_url?: string | null;
  contact_email?: string | null;
  contact_phone?: string | null;
  social_links?: Record<string, unknown> | null;
  verification_status: string;
  is_active: boolean;
}

export interface TicketTypeSummary {
  id: string;
  event_id?: string | null;
  festival_id?: string | null;
  name: string;
  description?: string | null;
  price_paise: number;
  total_capacity: number;
  available_count: number;
  reserved_count?: number;
  pending_verification_count?: number;
  confirmed_count?: number;
  min_per_booking: number;
  max_per_booking: number;
  is_team_ticket: boolean;
  pricing_mode: string;
  is_visible: boolean;
  is_active: boolean;
}

export interface EventSummary {
  id: string;
  title: string;
  slug: string;
  short_description?: string | null;
  poster_url?: string | null;
  banner_url?: string | null;
  payment_qr_url?: string | null;
  payment_upi_id?: string | null;
  payment_instructions?: string | null;
  category_name?: string | null;
  category_slug?: string | null;
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  festival_id?: string | null;
  festival_name?: string | null;
  venue_name?: string | null;
  start_at: string;
  end_at: string;
  reg_open_at?: string | null;
  reg_close_at?: string | null;
  is_team_event: boolean;
  min_team_size: number;
  max_team_size: number;
  is_featured: boolean;
  is_waitlist_enabled: boolean;
  visibility: string;
  status: string;
  min_price_paise: number;
  is_free: boolean;
  total_available: number;
  cta_state: string;
}

export interface EventDetail extends EventSummary {
  description?: string | null;
  highlights?: string[] | null;
  rules?: string | null;
  eligibility_policy: string;
  eligibility_notes?: string | null;
  refund_policy?: string | null;
  contact_name?: string | null;
  contact_email?: string | null;
  contact_phone?: string | null;
  max_capacity?: number | null;
  ticket_types: TicketTypeSummary[];
  faqs: Array<{ id: string; question: string; answer: string }>;
  registration_form_id?: string | null;
  registration_fields: Array<{
    id: string;
    field_key: string;
    label: string;
    field_type: string;
    is_required: boolean;
    options_json?: string[] | null;
  }>;
  related_events: EventSummary[];
  is_saved: boolean;
}

export interface ExploreResponse {
  featured: EventSummary[];
  upcoming: EventSummary[];
  trending: EventSummary[];
  happening_today: EventSummary[];
  this_weekend: EventSummary[];
  free_events: EventSummary[];
  technical: EventSummary[];
  cultural: EventSummary[];
  workshops: EventSummary[];
  competitions: EventSummary[];
  sports: EventSummary[];
  recently_announced: EventSummary[];
  clubs: OrganizationSummary[];
  festivals: Array<{
    id: string;
    name: string;
    slug: string;
    edition?: string | null;
    tagline?: string | null;
    banner_url?: string | null;
    start_date: string;
    end_date: string;
  }>;
  categories: Array<{ id: string; name: string; slug: string; icon?: string | null }>;
  venues: Array<{ id: string; name: string; institution: string }>;
}

export interface TicketPass {
  id: string;
  ticket_reference: string;
  qr_token?: string | null;
  status: string;
  attendee_name: string;
  attendee_email?: string | null;
  event_id?: string | null;
  event_title?: string | null;
  festival_id?: string | null;
  festival_name?: string | null;
  organization_name?: string | null;
  venue_name?: string | null;
  event_start_at?: string | null;
  ticket_type_name: string;
  booking_reference: string;
  issued_at: string;
}

export interface BookingItemSummary {
  ticket_type_id: string;
  ticket_type_name: string;
  quantity: number;
  unit_price_paise: number;
  subtotal_paise: number;
}

export interface BookingSummary {
  id: string;
  booking_reference: string;
  event_id?: string | null;
  event_title?: string | null;
  festival_id?: string | null;
  festival_name?: string | null;
  booking_type: "FREE" | "PAID";
  total_amount_paise: number;
  status: string;
  reservation_expires_at?: string | null;
  is_team_booking: boolean;
  team_name?: string | null;
  created_at: string;
  confirmed_at?: string | null;
  items?: BookingItemSummary[];
  payment_attempt?: PaymentAttempt | null;
  tickets: TicketPass[];
}

export interface AuthProvidersConfig {
  google_oauth_enabled: boolean;
  allowed_student_domains: string[];
}

export interface PaymentAttempt {
  id: string;
  booking_id: string;
  attempt_reference: string;
  status: string;
  expected_amount_paise: number;
  upi_intent_uri: string;
  merchant_display_name: string;
  merchant_upi_id: string;
  merchant_qr_url?: string | null;
  payment_instructions?: string | null;
  callback_received: boolean;
  callback_status?: string | null;
  returned_utr_normalized?: string | null;
  submitted_utr_raw?: string | null;
  submitted_utr_normalized?: string | null;
  acknowledged_by_student?: boolean;
  verification_deadline_at?: string | null;
  hold_reason?: string | null;
  is_late_payment?: boolean;
  utr_submission_count?: number;
  duplicate_utr_flagged?: boolean;
  submitted_at?: string | null;
  created_at: string;
}

export interface SubmitUtrResponse {
  attempt_id: string;
  booking_id: string;
  booking_reference: string;
  booking_status: string;
  payment_status: string;
  submitted_utr_normalized: string;
  expected_amount_paise: number;
  submitted_at: string;
  verification_deadline_at?: string | null;
  is_late_payment: boolean;
  duplicate_utr_flagged: boolean;
  message: string;
}

export interface BookingPaymentStatus {
  booking_id: string;
  booking_reference: string;
  booking_status: string;
  event_id?: string | null;
  event_slug?: string | null;
  event_title?: string | null;
  event_poster_url?: string | null;
  event_venue_name?: string | null;
  event_start_at?: string | null;
  organization_name?: string | null;
  buyer_name?: string | null;
  buyer_email?: string | null;
  buyer_phone?: string | null;
  buyer_institution?: string | null;
  items?: BookingItemSummary[];
  expected_amount_paise: number;
  reservation_expires_at?: string | null;
  active_attempt?: PaymentAttempt | null;
  latest_decision?: string | null;
  latest_rejection_reason?: string | null;
  latest_hold_reason?: string | null;
  tickets_available: boolean;
  can_submit_utr: boolean;
  can_correct_utr: boolean;
  terminal: boolean;
}
