# Database Schema — SSN SNUC Tickets

**Engine:** PostgreSQL 16  
**ORM / Migrations:** SQLAlchemy 2.0 + Alembic  
**Monetary Representation:** Integer paise (`BIGINT` / `INTEGER`, 1 INR = 100 paise). Floating-point types are strictly prohibited for financial amounts.

---

## 1. Entity Groups Overview

### 1.1 Identity & Scoped RBAC
- `users`: Core account (`id` UUID, `email` unique CITEXT/lowercase, `password_hash` Argon2id, `is_email_verified`, `is_active`, `is_suspended`, `suspension_reason`, `last_login_at`, `created_at`, `updated_at`).
- `user_profiles`: Student/attendee details (`user_id` PK/FK, `full_name`, `phone`, `institution` [`SSN`, `SNUC`, `EXTERNAL`], `department`, `year_of_study`, `roll_number`, `avatar_url`).
- `roles`: Named system roles (`STUDENT`, `CLUB_ADMIN`, `EVENT_COORDINATOR`, `CHECKIN_VOLUNTEER`, `FINANCE_TEAM`, `LAKSHYA_TECH`, `FESTIVAL_ADMIN`, `SUPER_ADMIN`).
- `permissions`: Granular capability codes (e.g., `event:create`, `event:approve`, `payment:verify`, `merchant:configure`, `ticket:checkin`, `refund:process`).
- `role_permissions`: M2M mapping (`role_id`, `permission_id`).
- `user_role_assignments`: Multi-role, multi-scope assignments (`id`, `user_id`, `role_id`, `organization_id` nullable, `event_id` nullable, `festival_id` nullable, `assigned_by`, `is_active`, `created_at`).
- `refresh_tokens`: Rotating refresh token families (`id`, `user_id`, `token_hash` unique, `family_id`, `parent_token_id`, `device_info`, `expires_at`, `revoked_at`, `created_at`).
- `email_verification_codes`: Hashed OTPs for verification & password reset (`id`, `user_id`, `purpose` [`VERIFY_EMAIL`, `RESET_PASSWORD`], `code_hash`, `attempts`, `expires_at`, `consumed_at`, `created_at`).
- `institutional_email_domains`: Admin-configurable allowed domains (`id`, `domain` unique, `institution`, `is_active`, `created_by`, `created_at`).

### 1.2 Organizations & Clubs
- `organizations`: Clubs, departments, committees, festival teams (`id`, `name`, `slug` unique, `org_type`, `institution`, `description`, `logo_url`, `cover_url`, `contact_email`, `contact_phone`, `social_links` JSONB, `verification_status` [`PENDING`, `VERIFIED`, `REJECTED`], `is_active`, `created_at`, `updated_at`).
- `organization_members`: Explicit org membership/roles (`id`, `organization_id`, `user_id`, `role_title`, `is_active`, `created_at`). Unique `(organization_id, user_id)`.
- `organization_settings`: Org-level preferences (`organization_id` PK/FK, `default_contact_email`, `allow_coordinators_edit_events`, `settings_json` JSONB).

### 1.3 Festivals, Venues & Events
- `festivals`: Configurable festival module (e.g., Instincts) (`id`, `name`, `slug` unique, `edition`, `tagline`, `description`, `banner_url`, `logo_url`, `start_date`, `end_date`, `status` [`DRAFT`, `PUBLISHED`, `COMPLETED`, `ARCHIVED`], `is_featured`, `theme_config` JSONB, `created_by`, `created_at`).
- `festival_days`: Multi-day schedule metadata (`id`, `festival_id`, `day_number`, `title`, `date`, `description`).
- `venues`: Campus venues (`id`, `name`, `institution`, `building`, `capacity`, `map_hint`, `is_active`).
- `event_categories`: Configurable discovery categories (`id`, `name`, `slug` unique, `icon`, `sort_order`).
- `events`: Core event entity (`id`, `organization_id`, `festival_id` nullable, `festival_day_id` nullable, `category_id`, `venue_id` nullable, `custom_venue_name`, `title`, `slug` unique, `short_description`, `description`, `highlights` JSONB, `rules`, `eligibility_policy` [`SSN_ONLY`, `SNUC_ONLY`, `SSN_SNUC`, `ALL_INCLUDING_EXTERNAL`], `eligibility_notes`, `refund_policy`, `contact_name`, `contact_email`, `contact_phone`, `poster_url`, `banner_url`, `start_at`, `end_at`, `reg_open_at`, `reg_close_at`, `max_capacity`, `is_team_event`, `min_team_size`, `max_team_size`, `is_featured`, `is_waitlist_enabled`, `visibility` [`PUBLIC`, `INSTITUTION_ONLY`, `INVITE_ONLY`], `status` [`DRAFT`, `PENDING_APPROVAL`, `CHANGES_REQUESTED`, `PUBLISHED`, `REGISTRATION_CLOSED`, `CANCELLED`, `COMPLETED`, `ARCHIVED`], `published_at`, `created_by`, `created_at`, `updated_at`).
- `event_media`: Additional gallery media (`id`, `event_id`, `media_url`, `media_type`, `sort_order`).
- `event_faqs`: Event FAQs (`id`, `event_id`, `question`, `answer`, `sort_order`).
- `event_coordinators`: Event-level coordinator assignments (`id`, `event_id`, `user_id`, `assigned_by`, `created_at`).
- `event_checkpoints`: Physical check-in gates (`id`, `event_id` nullable, `festival_id` nullable, `name`, `description`, `is_active`).
- `event_approval_history`: Lifecycle transition log (`id`, `event_id`, `from_status`, `to_status`, `acted_by`, `comment`, `created_at`).
- `event_registration_forms`: Versioned custom forms (`id`, `event_id`, `version`, `is_active`, `created_at`).
- `registration_form_fields`: Dynamic fields (`id`, `form_id`, `field_key`, `label`, `field_type`, `is_required`, `options_json` JSONB, `validation_json` JSONB, `sort_order`).
- `saved_events`: Student bookmarks (`user_id`, `event_id`, `created_at`) composite PK.

### 1.4 Ticketing & Bookings
- `ticket_types`: Ticket categories & festival passes (`id`, `event_id` nullable, `festival_id` nullable, `name`, `description`, `price_paise` integer >= 0, `total_capacity` integer > 0, `sales_start_at`, `sales_end_at`, `min_per_booking`, `max_per_booking`, `is_team_ticket`, `pricing_mode` [`PER_TICKET`, `PER_TEAM`], `eligibility_override`, `is_visible`, `is_active`, `sort_order`).
- `ticket_entitlements`: Defines which events/checkpoints a ticket type or festival pass grants access to (`id`, `ticket_type_id`, `event_id` nullable, `checkpoint_id` nullable, `max_checkins` integer default 1, `allow_reentry` boolean default false).
- `ticket_inventory`: Row-locked inventory counters (`ticket_type_id` PK/FK, `total_capacity`, `available_count`, `reserved_count`, `pending_verification_count`, `confirmed_count`, `cancelled_held_count`, `updated_at`).
  - **PostgreSQL CHECK invariant**: `available_count >= 0 AND reserved_count >= 0 AND pending_verification_count >= 0 AND confirmed_count >= 0 AND cancelled_held_count >= 0 AND (available_count + reserved_count + pending_verification_count + confirmed_count + cancelled_held_count) = total_capacity`.
- `bookings`: Order header (`id`, `booking_reference` unique e.g. `SSNSNUC-2026-XXXXXX`, `user_id`, `event_id` nullable, `festival_id` nullable, `booking_type` [`FREE`, `PAID`], `total_amount_paise`, `status` [`PENDING_PAYMENT`, `PENDING_VERIFICATION`, `CONFIRMED`, `EXPIRED`, `CANCELLED`, `REJECTED`, `REFUND_PENDING`, `REFUNDED`], `idempotency_key` unique per user, `reservation_expires_at`, `form_id` nullable, `form_responses_json` JSONB, `is_team_booking`, `team_name`, `confirmed_at`, `cancelled_at`, `cancellation_reason`, `created_at`, `updated_at`).
- `booking_items`: Line items (`id`, `booking_id`, `ticket_type_id`, `quantity`, `unit_price_paise`, `subtotal_paise`).
- `booking_attendees`: Individual / team member records (`id`, `booking_id`, `booking_item_id`, `user_id` nullable, `full_name`, `email`, `phone`, `institution`, `roll_number`, `is_team_leader`).
- `tickets`: Issued digital QR passes (`id`, `booking_id`, `booking_item_id`, `attendee_id`, `ticket_type_id`, `event_id` nullable, `festival_id` nullable, `ticket_reference` unique e.g. `TKT-XXXXXX`, `qr_token_hash` unique, `qr_payload_version`, `status` [`ACTIVE`, `USED`, `CANCELLED`, `REVOKED`, `EXPIRED`], `issued_at`, `revoked_at`, `revocation_reason`).
- `ticket_check_ins`: Immutable check-in events (`id`, `ticket_id`, `checkpoint_id`, `event_id` nullable, `checked_in_by`, `scan_method` [`QR`, `MANUAL_REF`], `checked_in_at`, `notes`).
  - Controlled uniqueness / re-entry check inside `FOR UPDATE` transaction on `tickets`.
- `waitlist_entries`: Waitlist queue (`id`, `event_id`, `ticket_type_id`, `user_id`, `status` [`WAITING`, `NOTIFIED`, `CONVERTED`, `EXPIRED`], `created_at`).

### 1.5 Centralized UPI Payment & Bank CSV Reconciliation
- `merchant_configurations`: Central SSN Lakshya UPI merchant config (`id`, `version` unique, `merchant_display_name`, `merchant_upi_id`, `merchant_qr_url`, `payment_instructions`, `environment` [`DEVELOPMENT`, `PRODUCTION`], `is_active`, `updated_by`, `created_at`).
  - Partial unique index: `UNIQUE (is_active) WHERE is_active = true` (only one active merchant configuration at a time).
- `payment_attempts`: (`id`, `booking_id`, `attempt_reference` unique, `merchant_config_id`, `merchant_snapshot_json` JSONB, `expected_amount_paise`, `upi_intent_uri`, `callback_received`, `callback_status`, `returned_utr_raw`, `returned_utr_normalized`, `status` [`INITIATED`, `AWAITING_UPI_RESPONSE`, `AWAITING_RECONCILIATION`, `MATCH_SUGGESTED`, `UNDER_REVIEW`, `APPROVED`, `FAILED`, `CANCELLED`, `REJECTED`, `RESUBMISSION_REQUIRED`, `EXPIRED`, `UNMATCHED`, `REFUND_PENDING`, `REFUNDED`], `review_locked_by` nullable, `review_lock_expires_at` nullable, `submitted_at`, `created_at`, `updated_at`).
- `payment_callback_events`: Raw/sanitized callback log (`id`, `payment_attempt_id` nullable, `attempt_reference_raw`, `idempotency_hash` unique, `source_app`, `client_status`, `returned_txn_ref`, `returned_txn_id`, `raw_payload_json` JSONB, `processing_status` [`PROCESSED`, `UNMATCHED_ATTEMPT`, `IGNORED_DUPLICATE`, `MALFORMED`, `LATE_AFTER_EXPIRY`], `received_at`).
- `bank_import_batches`: CSV upload batches (`id`, `filename`, `file_hash` unique, `bank_profile`, `column_mapping_json` JSONB, `total_rows`, `valid_rows`, `invalid_rows`, `duplicate_rows`, `status` [`PREVIEW`, `IMPORTED`, `ROLLED_BACK`], `uploaded_by`, `confirmed_at`, `created_at`).
- `bank_import_rows`: Raw & parsed row audit (`id`, `batch_id`, `row_number`, `raw_row_json` JSONB, `row_fingerprint`, `validation_status` [`VALID`, `INVALID`, `DUPLICATE`], `validation_error`, `merchant_transaction_id` nullable).
- `merchant_transactions`: Normalized bank credit/debit entries (`id`, `import_batch_id`, `transaction_date`, `transaction_timestamp`, `direction` [`CREDIT`, `DEBIT`], `amount_paise`, `utr_raw`, `normalized_utr`, `bank_txn_id`, `remarks`, `payer_info`, `beneficiary_info`, `account_identifier`, `dedup_fingerprint` unique, `reconciliation_status` [`UNMATCHED`, `SUGGESTED`, `MATCHED`, `APPROVED`, `UNRELATED`, `DUPLICATE`], `created_at`).
  - Partial unique index on `normalized_utr` WHERE `normalized_utr IS NOT NULL AND reconciliation_status != 'DUPLICATE'`.
- `payment_reconciliation_records`: Candidate matches (`id`, `payment_attempt_id`, `merchant_transaction_id`, `match_tier` [`STRONG`, `POSSIBLE`, `AMBIGUOUS`, `MANUAL`], `confidence_score`, `match_reasons_json` JSONB, `resolution_status` [`SUGGESTED`, `ACCEPTED`, `REJECTED`, `SUPERSEDED`], `resolved_by`, `resolved_at`, `created_at`).
- `payment_verifications`: Authoritative finance decisions (`id`, `booking_id`, `payment_attempt_id`, `merchant_transaction_id` nullable, `decision` [`APPROVED`, `REJECTED`, `INFO_REQUESTED`], `rejection_reason`, `internal_notes`, `reviewer_id`, `decided_at`).
  - **Critical Partial Unique Indexes**:
    1. `UNIQUE (merchant_transaction_id) WHERE decision = 'APPROVED'` — prevents one bank credit from ever approving two bookings.
    2. `UNIQUE (booking_id) WHERE decision = 'APPROVED'` — prevents double approval of a booking.
- `refunds`: Manual refund tracking (`id`, `booking_id`, `payment_verification_id` nullable, `requested_by`, `refund_amount_paise`, `reason`, `status` [`REQUESTED`, `APPROVED`, `PROCESSING`, `COMPLETED`, `REJECTED`], `refund_utr`, `processed_by`, `processed_at`, `notes`, `created_at`, `updated_at`).

### 1.6 Operations, Outbox & Audit
- `notifications`: In-app notification feed + outbox (`id`, `user_id`, `event_type`, `title`, `body`, `payload_json` JSONB, `dedup_key` unique nullable, `is_read`, `read_at`, `created_at`).
- `notification_deliveries`: Per-channel delivery state (`id`, `notification_id`, `channel` [`IN_APP`, `EMAIL`, `PUSH`], `status` [`PENDING`, `SENT`, `FAILED`], `attempts`, `last_error`, `sent_at`).
- `audit_logs`: Immutable audit log (`id`, `actor_user_id` nullable, `action`, `entity_type`, `entity_id`, `organization_id` nullable, `event_id` nullable, `before_json` JSONB, `after_json` JSONB, `ip_address`, `user_agent`, `created_at`).
- `file_uploads`: Tracked S3/MinIO uploads (`id`, `uploader_id`, `bucket`, `object_key` unique, `content_type`, `size_bytes`, `visibility` [`PUBLIC`, `PRIVATE`], `created_at`).
- `feature_flags`: System toggles (`key` PK, `is_enabled`, `description`, `updated_by`, `updated_at`).
- `system_policies`: Configurable timeouts & rules (`key` PK, `value_json` JSONB, `description`, `updated_by`, `updated_at`) — holds `unpaid_reservation_minutes` (default 15), `verification_overdue_hours` (default 24), etc.

---

## 2. Critical Transaction Boundaries

1. **Booking Creation (Free)**:
   - `BEGIN` -> `SELECT ticket_inventory FOR UPDATE` -> verify `available_count >= qty` -> decrement `available_count`, increment `confirmed_count` -> insert `bookings(CONFIRMED)`, `booking_items`, `booking_attendees`, `tickets` (with SHA-256 `qr_token_hash`), `notifications` -> `COMMIT`.
2. **Paid Booking Reservation & Attempt Creation**:
   - `BEGIN` -> `SELECT ticket_inventory FOR UPDATE` -> verify `available_count >= qty` -> decrement `available_count`, increment `reserved_count` -> read active `merchant_configurations` -> insert `bookings(PENDING_PAYMENT)` with snapshot + `payment_attempts(INITIATED)` -> `COMMIT`.
3. **UPI Callback / Payment Submission**:
   - `BEGIN` -> `SELECT payment_attempts FOR UPDATE` -> record `payment_callback_events` idempotently -> if booking is `PENDING_PAYMENT`, move `ticket_inventory`: `reserved_count -= qty`, `pending_verification_count += qty`, move booking to `PENDING_VERIFICATION` and attempt to `AWAITING_RECONCILIATION` (never `CONFIRMED`!). If booking already `EXPIRED`, record `LATE_AFTER_EXPIRY` without touching inventory -> `COMMIT`.
4. **Finance Payment Approval**:
   - `BEGIN` -> `SELECT payment_attempts, bookings, merchant_transactions, ticket_inventory FOR UPDATE` -> verify reviewer lock or acquire lock -> verify `merchant_transaction` is `CREDIT`, `amount_paise == expected_amount_paise`, and not already approved -> insert `payment_verifications(APPROVED)` (enforced by unique indexes) -> update `merchant_transactions(APPROVED)`, `payment_attempts(APPROVED)`, `bookings(CONFIRMED)` -> move `ticket_inventory`: `pending_verification_count` (or `reserved_count` if matched prior to callback) `-= qty`, `confirmed_count += qty` -> idempotently generate `tickets` -> enqueue outbox `notifications` & `audit_logs` -> `COMMIT`.
5. **Reservation Expiry Worker**:
   - `BEGIN` -> select `bookings` where `status = 'PENDING_PAYMENT'` AND `reservation_expires_at < now()` `FOR UPDATE SKIP LOCKED` -> move `reserved_count -= qty`, `available_count += qty` -> mark booking `EXPIRED` and attempt `EXPIRED` -> `COMMIT`.
6. **QR Check-In**:
   - `BEGIN` -> hash incoming token -> `SELECT tickets FOR UPDATE` -> verify `status == 'ACTIVE'` and booking `CONFIRMED` and checkpoint entitlement valid -> count existing `ticket_check_ins` for `(ticket_id, checkpoint_id)` against `max_checkins` -> insert `ticket_check_ins` -> update `tickets.status = 'USED'` if single-entry exhausted -> `COMMIT`.
