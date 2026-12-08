# MASTER DEVELOPMENT PROMPT — SSNSNUC TICKETS

## 1. Role and objective

Act as a senior software architect, full-stack developer, mobile application engineer, UI/UX designer, database architect, security engineer and QA engineer.



Build a complete, production-oriented college event discovery and ticketing platform named **SSN SNUC Tickets**, managed by SSN Lakshya for SSN College of Engineering and Shiv Nadar University Chennai.



The product should provide a college-specific event discovery and ticketing experience inspired by District.in.



Students must be able to discover events, register for free events, book paid tickets, receive digital QR tickets and access events organized by college clubs, departments, committees and festival teams.



This must be a real functional application, not a static prototype or simple CRUD project.

### Core product requirements

- Student-facing mobile application.
- Student-facing responsive web application.
- Web administration portal.
- Centralized merchant UPI payment system.
- Bank statement CSV reconciliation.
- Finance-controlled payment approval.
- Digital QR ticket generation.
- QR scanning and event check-in.
- Club, event and festival management.
- Instincts and multi-event festival passes.
- Role-based access control.
- Financial and operational analytics.

---

## 2. Antigravity execution instructions

Operate as an autonomous engineering agent.



Before implementing:

1. Inspect the entire existing workspace and repository.
2. Identify existing code, configurations and reusable components.
3. Do not overwrite functional code unnecessarily.
4. Create a comprehensive implementation plan.
5. Design the architecture and database schema.
6. Identify security risks, concurrency issues and business logic requirements.
7. Divide development into independently testable phases.
8. Maintain an implementation checklist.
9. Test web applications in a browser.
10. Test mobile applications using an emulator or physical device.
11. Run backend and database tests.
12. Document implementation progress and known limitations.

Maintain:

- `README.md`
- `ARCHITECTURE.md`
- `IMPLEMENTATION_PLAN.md`
- `DATABASE_SCHEMA.md`
- `API_DOCUMENTATION.md`
- `SECURITY.md`
- `PAYMENT_WORKFLOW.md`
- `CSV_RECONCILIATION.md`
- `DEPLOYMENT.md`
- `TESTING.md`
- `PROGRESS.md`
- `AGENTS.md`

### Execution rules

- Do not stop after creating architecture or a plan. Implement the application phase by phase.
- Do not claim a feature is complete unless it has actually been implemented and tested.
- Do not use fake payment approvals, fake analytics or mock production APIs.
- Seed data is permitted only in development and demonstration environments.
- Ask for approval before destructive database operations, production deployments, live payment configuration or irreversible changes.
- If an external integration cannot be reliably implemented, explain the limitation and provide a working fallback.
- Prioritize correctness, security and working functionality over unnecessary complexity.

---

## 3. Technology stack

Use the following stack unless an existing workspace constraint requires a documented change.

### 3.1 Student mobile application

- React Native
- Expo
- TypeScript with strict mode
- Expo Router
- TanStack Query
- Zustand
- React Hook Form
- Zod
- Expo Camera for QR scanning
- Expo SecureStore
- Expo Notifications
- React Native Reanimated

Support Android and iOS through a shared codebase.

### 3.2 Student web application

- Next.js App Router
- TypeScript
- Tailwind CSS
- shadcn/ui
- TanStack Query
- React Hook Form
- Zod

The student web application must provide the same essential student functionality as the mobile application.



It must be fully responsive and work properly on:

- Desktop browsers
- Laptop browsers
- Tablets
- Mobile browsers

Do not simply stretch the mobile interface onto desktop. Build a responsive consumer-facing experience appropriate for each screen size.

### 3.3 Administration web portal

- Next.js App Router
- TypeScript
- Tailwind CSS
- shadcn/ui
- TanStack Query
- TanStack Table
- React Hook Form
- Zod
- Recharts

The administration portal must support desktop, tablet and mobile browsers.

### 3.4 Backend

- Python
- FastAPI
- SQLAlchemy 2.0
- Pydantic v2
- Alembic
- PostgreSQL
- Redis where required
- Celery or an appropriate background job framework
- JWT authentication
- Argon2id password hashing
- OpenAPI documentation
- Pytest

Use PostgreSQL transactions and constraints for critical booking, payment and ticket operations.

### 3.5 CSV processing

Use Python and Pandas where appropriate for bank statement CSV processing.



Implement a dedicated reconciliation service. Do not place all CSV processing logic inside API route handlers.

### 3.6 Storage

Use S3-compatible object storage for:

- Event posters
- Club logos
- Event banners
- Supporting documents
- Generated ticket PDFs
- Optional exceptional payment evidence

Use MinIO locally and AWS S3 or Cloudflare R2 in production.



Normal payment submissions must not require screenshots.

### 3.7 Infrastructure

- Docker
- Docker Compose
- GitHub Actions
- Environment-based configuration
- Structured logging
- Health checks
- Database migrations
- Automated tests
- Database backup and restoration strategy

Prefer free and open-source technologies wherever practical.

---

## 4. Repository structure

Use a modular monorepo.
```
ssnsnuc-tickets/
├── apps/
│   ├── mobile/
│   ├── student-web/
│   └── admin-web/
├── services/
│   └── api/
│       ├── app/
│       │   ├── core/
│       │   ├── models/
│       │   ├── schemas/
│       │   ├── repositories/
│       │   ├── services/
│       │   ├── api/
│       │   ├── dependencies/
│       │   ├── workers/
│       │   └── utils/
│       ├── alembic/
│       └── tests/
├── packages/
│   ├── api-client/
│   ├── shared-types/
│   └── design-tokens/
├── infrastructure/
├── scripts/
├── docs/
├── .github/workflows/
├── docker-compose.yml
├── .env.example
├── AGENTS.md
└── README.md
```

All three applications must communicate with the same FastAPI backend.



Maintain a single source of truth for API contracts. Generate TypeScript API types from the FastAPI OpenAPI specification wherever practical.



Do not duplicate business logic across the mobile and web applications.

---

## 5. Product branding and UI/UX

Application identifier: `ssnsnuc-tickets`



Display name: **SSN SNUC Tickets**



Managed by: **SSN Lakshya**



Use District.in as the primary UX reference.



Study its:

- Event discovery
- Event cards
- Poster presentation
- Search and filtering
- Event details
- Ticket selection
- Checkout experience
- Digital tickets
- Navigation patterns

Do not copy proprietary branding, assets, source code or exact layouts.



Create an original SSN Lakshya visual identity.

### Design requirements

- Premium consumer-facing interface.
- Modern typography.
- Large immersive event posters.
- Rounded event cards.
- Clean spacing and visual hierarchy.
- Smooth animations.
- Skeleton loading states.
- Bottom-sheet interactions on mobile.
- Clear call-to-action buttons.
- Light and dark mode.
- Accessible contrast.
- Responsive layouts.
- Proper loading, empty, error and success states.
- Minimal checkout friction.

Avoid making the student-facing interface resemble an ERP or generic administrative dashboard.



Use configurable branding until official SSN Lakshya assets are provided.

---

## 6. User roles and permissions

Implement granular role-based access control with organization-level and event-level permission scopes.



A user may hold multiple roles.

### Student / Attendee

- Discover published events.
- Search and filter events.
- View event details.
- Register for free events.
- Book paid tickets.
- Launch an external UPI application.
- View payment verification status.
- Access confirmed digital tickets.
- View QR passes.
- Download tickets.
- View booking history.
- Save favorite events.
- Receive notifications.
- Manage profile.

**Important:** Students must not normally be required to manually enter UTR or upload payment screenshots.

### Club Administrator

- Manage assigned club profile.
- Create events.
- Upload event posters.
- Configure ticket categories.
- Set ticket prices and capacities.
- Submit events for publication approval.
- Manage assigned coordinators.
- View event registrations.
- View event-specific financial summaries.
- Export attendee lists.
- View event analytics.

Club administrators must not modify merchant configuration or approve payments by default.

### Event Coordinator

- Manage assigned events.
- Update permitted event information.
- View registrations.
- Manage attendees.
- View check-in statistics.
- Assign authorized volunteers where permitted.

### Check-in Volunteer

- Access assigned events only.
- Scan attendee QR tickets.
- Validate tickets.
- Perform check-in.
- View limited attendee information.
- Identify invalid, cancelled and already-used tickets.

### Finance Team

- View payment verification queue.
- Upload actual merchant bank statement CSV files.
- Review imported transactions.
- View suggested payment matches.
- Resolve unmatched transactions.
- Approve or reject payment submissions.
- Detect duplicate transaction references.
- Manage reconciliation.
- Record refunds.
- Export financial reports.
- View transaction audit history.

### Lakshya Tech Team

- Manage system configurations.
- Manage users and permissions.
- Monitor application health.
- Manage operational issues.
- Access payment verification only when explicitly authorized.
- Review audit logs.

### Festival Administrator

- Manage festivals such as Instincts.
- Create and manage festival events.
- Assign coordinators.
- Manage festival passes.
- Configure festival access rules.
- View festival-wide analytics.

### Super Administrator

- Manage organizations and users.
- Manage roles and permissions.
- Approve clubs and events.
- Suspend users and organizations.
- Manage centralized merchant configuration.
- Manage system-wide policies.
- Access system-wide analytics.
- Manage feature flags.
- Review audit logs.

Enforce every permission on the backend. Frontend route protection alone is insufficient.

---

## 7. Authentication and onboarding

Implement:

- Email registration.
- Email verification using OTP.
- Secure password login.
- Password reset.
- Access and refresh tokens.
- Refresh token rotation.
- Session revocation.
- Logout from all devices.
- Account suspension.
- Optional future institutional SSO.

Student profile fields:

- Full name
- Email address
- Phone number
- Institution: SSN or SNUC
- Department
- Year of study
- Registration or roll number
- Profile picture

Allow administrators to configure accepted institutional email domains. Do not hardcode domains without confirmation.



Support external attendees through event-level eligibility policies when enabled.



Never allow public users to self-assign privileged roles.

---

## 8. Student application

Implement five primary navigation tabs:

1. Explore
2. Search
3. My Tickets
4. Saved
5. Profile

### Explore page

Include:

- SSN Lakshya branding.
- Search bar.
- Featured event carousel.
- Upcoming events.
- Trending events based on actual platform data.
- Happening today.
- This weekend.
- Free events.
- Technical events.
- Cultural events.
- Workshops.
- Competitions.
- Sports events.
- Club collections.
- Festival collections.
- Instincts section.
- Recently announced events.

All sections must use backend data.

### Event discovery

Support filters for:

- Date
- Category
- Club
- Institution
- Venue
- Free or paid
- Price range
- Availability
- Festival
- Individual or team participation

Implement server-side pagination and debounced search.

### Event details

Display:

- Event title and poster.
- Organizer and club.
- Date and time.
- Venue.
- Description and highlights.
- Rules and regulations.
- Eligibility criteria.
- Registration deadline.
- Ticket categories.
- Pricing.
- Availability where enabled.
- Contact information.
- Refund and cancellation policy.
- FAQs.
- Related events.
- Share and save options.

Provide an appropriate CTA:

- Register for Free
- Book Tickets
- Sold Out
- Registration Closed
- Coming Soon
- Join Waitlist, when enabled

---

## 9. Club and organization management

Support:

- Student clubs.
- Technical clubs.
- Cultural clubs.
- Departments.
- College committees.
- Festival organizing teams.
- Institutional organizations.

Each organization must have:

- Name and slug.
- Description.
- Logo and cover image.
- Contact information.
- Social links.
- Assigned administrators.
- Assigned coordinators.
- Verification status.
- Active or inactive status.
- Public organization page.
- Upcoming and past events.

Organizations must only access their own authorized resources.



Implement organization isolation in service and authorization layers.

---

## 10. Event creation and management

Support:

- Free events.
- Paid events.
- Hybrid events with free and paid ticket categories.
- Individual events.
- Team events.
- Multi-day events.
- Festival events.
- Invite-only events.
- Workshops.
- Competitions.
- General admission events.

Event fields:

- Event name and slug.
- Short and detailed descriptions.
- Category.
- Organization.
- Festival association.
- Poster and gallery images.
- Venue.
- Start and end date/time.
- Registration opening and closing dates.
- Eligibility.
- Rules.
- FAQs.
- Contact details.
- Maximum capacity.
- Ticket categories.
- Custom registration questions.
- Refund policy.
- Visibility.
- Publication status.

Event lifecycle:
```
DRAFT
  → PENDING_APPROVAL
  → PUBLISHED
  → REGISTRATION_CLOSED
  → COMPLETED
  → ARCHIVED
```

Support rejection, requested changes and cancellation.



Events must not become publicly visible until approved where approval is required.



Record event modifications in audit logs.

---

## 11. Ticket categories and inventory

Support multiple ticket categories per event.



Examples:

- Free Registration
- General Admission
- Early Bird
- Regular Pass
- Premium Pass
- VIP Pass
- Workshop Pass
- Team Pass
- Day 1 Pass
- Day 2 Pass
- Festival Combo Pass

Each category must support:

- Name and description.
- Price in INR.
- Total capacity.
- Sales opening and closing dates.
- Maximum quantity per user.
- Minimum quantity where applicable.
- Eligibility restrictions.
- Visibility and active status.
- Per-ticket or per-team pricing.
- Associated access entitlements.

Store money as integer paise or an appropriate exact numeric representation. Never use floating-point arithmetic for money.



Prevent overselling using PostgreSQL transactions, row-level locking and database constraints.



Track inventory states independently:

- Available
- Temporarily reserved
- Pending payment verification
- Confirmed
- Cancelled
- Released

Never rely on frontend availability checks.

---

# 12. CENTRALIZED UPI PAYMENT SYSTEM — IMPORTANT

## 12.1 Initial payment model

The initial version must NOT integrate an automated payment gateway.



All paid events across all clubs and festivals must use one centralized official merchant UPI account managed by authorized SSN Lakshya administrators.



Clubs must not configure their own:

- UPI IDs.
- Payment QR codes.
- Merchant accounts.
- Payment destinations.

All collections go to the centralized merchant account.



Club-wise financial reports represent accounting attribution, not separate merchant accounts or automatic payouts.

### Central merchant configuration

Store:

- Merchant display name.
- Merchant UPI ID.
- Official merchant QR image.
- Payment instructions.
- Configuration version.
- Active status.
- Last updated by.
- Last updated timestamp.

Only explicitly authorized administrators may change these values.



Require re-authentication for sensitive merchant configuration changes and maintain audit history.



Every booking must retain a snapshot of the merchant configuration used during checkout.



Never expose development merchant credentials in production.

## 12.2 Required payment approach

The intended payment experience is:



**UPI Intent / Deep Link → Attempted Callback Capture → Backend Payment Attempt → Bank CSV Reconciliation → Finance Approval → Booking Confirmation → QR Ticket Generation.**



Do not make the student manually enter UTR as the normal workflow.



Do not require payment screenshot uploads as the normal workflow.

### Important technical limitation

UPI Intent and callback behavior varies between UPI applications, devices and operating systems.



Some applications may return transaction references such as UTR/RRN or other transaction details. Others may return only a status or limited response fields. Some may not return a useful callback at all.



**Never assume that every UPI application will return a UTR/RRN.**



Build the integration defensively and test it with real supported UPI applications and devices.



Do not promise universal transaction reference extraction.



A callback is not authoritative proof that money reached the merchant account.

## 12.3 Paid booking workflow

When a student books a paid event:

1. Student selects a ticket category and quantity.
2. Backend validates eligibility and inventory.
3. Backend calculates the exact payable amount.
4. Backend creates a unique booking reference.
5. Backend creates a payment attempt associated with that booking.
6. Backend reserves the required inventory.
7. Application displays the centralized merchant name, UPI ID, payable amount and booking reference.
8. Application offers a UPI Intent/deep link to open an installed UPI application.
9. The payment intent must contain the official merchant UPI ID, exact amount and booking reference/payment note wherever supported.
10. Student completes or cancels the transaction in the external UPI application.
11. Student returns to the ticketing application.
12. Application processes the available callback or deep-link response, if one is returned.
13. Application sends the callback payload to FastAPI.
14. Backend validates and stores the received callback information against the payment attempt.
15. If UTR/RRN or other transaction reference is returned, store it after normalization.
16. If only limited status information is returned, store only what is actually provided.
17. If no usable callback is returned, keep the payment awaiting reconciliation.
18. Student sees a clear status such as **Payment submitted / Awaiting bank verification** or **Awaiting reconciliation**.
19. Finance uploads the actual merchant bank statement CSV.
20. Backend parses and normalizes the merchant transactions.
21. Backend suggests possible matches between bank transactions and payment attempts.
22. Finance reviews the suggested match and supporting transaction information.
23. Finance explicitly approves or rejects the payment.
24. Only after approval does the booking become confirmed.
25. Generate the digital QR ticket.
26. Send the student an in-app and email confirmation.

### Student-facing status messages

Do not display "Payment successful" merely because:

- The UPI application returned a success response.
- A deep link returned to the application.
- A callback contains a success status.
- The student claims to have paid.

Use accurate statuses such as:

- Opening UPI app
- Awaiting payment response
- Payment response received
- Awaiting bank reconciliation
- Submitted for verification
- Under finance review
- Payment confirmed
- Payment rejected
- Action required
- Booking expired

Only display **Payment confirmed** after authorized finance approval.

## 12.4 Callback handling

Implement a dedicated payment callback/deep-link handling layer.



Requirements:

- Generate a unique payment attempt ID.
- Associate each callback with its payment attempt and booking.
- Validate callback structure.
- Store the original callback payload safely for audit/debugging, with sensitive data minimized.
- Normalize available transaction references.
- Record callback timestamps and source application details when available.
- Handle duplicate callbacks idempotently.
- Handle malformed callback payloads.
- Handle cancellation and failure responses.
- Handle delayed callbacks.
- Handle missing transaction references.
- Handle callbacks received after booking expiry.
- Prevent client-side callback manipulation from approving payments.

A callback must never directly confirm a booking or generate a ticket.



If a callback cannot be reliably associated with a payment attempt, keep it unresolved for review.



Do not trust arbitrary client-supplied status values.

## 12.5 Bank statement CSV reconciliation

CSV reconciliation is a core part of the initial payment workflow.



Finance administrators must be able to download the actual merchant bank statement and upload it through the finance dashboard.



Do not assume a universal bank CSV format.



Build a configurable CSV import system that can accommodate different bank statement column names and formats.

### CSV import process

1. Finance selects the bank/account configuration where applicable.
2. Finance uploads the bank statement CSV.
3. Backend validates file type and size.
4. Backend reads and previews the CSV.
5. System identifies or requests mapping for relevant columns.
6. Backend normalizes the data.
7. System displays an import preview with valid, invalid and duplicate rows.
8. Finance confirms the import.
9. Backend stores the import batch and normalized transaction records.
10. Reconciliation service searches for candidate payment attempts.
11. Dashboard displays suggested matches, unmatched transactions and ambiguous matches.
12. Finance reviews the candidates.
13. Finance explicitly approves or rejects a payment match.

### Normalize available fields

Depending on the actual bank CSV, support:

- Transaction date.
- Transaction timestamp.
- Credit/debit direction.
- Amount.
- UTR/RRN/reference number.
- Transaction description or remarks.
- Payer information, if available.
- Beneficiary information, if available.
- Account identifier, where appropriate.
- Bank-provided transaction ID.

Do not assume every bank CSV contains all these fields.



Preserve the original imported row and its source batch for auditability.

### Matching logic

Use a layered matching strategy:



**Strong match:**

- Exact normalized UTR/RRN match.
- Correct credit transaction.
- Correct amount.
- Correct merchant beneficiary/account.

**Possible match:**

- Exact amount.
- Compatible transaction date/time window.
- Booking reference found in transaction remarks, if the bank includes it.
- Other available payer or transaction details.

**Ambiguous match:**

- Multiple bookings with the same amount.
- Missing transaction reference.
- Missing booking reference in remarks.
- Insufficient transaction metadata.

Never automatically approve an ambiguous match.



Amount-only matching must never automatically confirm a payment.



The system should show a match confidence/reason explanation to finance staff, not make an unreviewable decision.

### CSV import safety

Implement:

- Import batch history.
- Row-level validation errors.
- Duplicate row detection.
- Duplicate transaction detection across multiple imports.
- Idempotent repeated imports.
- Transaction reference normalization.
- Invalid row handling.
- Preview before import.
- Import summary.
- Unmatched transaction queue.
- Reprocessing of eligible rows.
- Audit trail.
- Controlled batch rollback or correction where safe.

Never delete previously approved financial records through a CSV re-import.



Never auto-approve payments merely because a CSV row matches.

### Finance reconciliation actions

Finance users must be able to:

- View a bank transaction.
- View associated payment attempts.
- View candidate bookings.
- Compare expected and received amounts.
- Review transaction references.
- Inspect available transaction metadata.
- Manually associate an unmatched transaction with a booking.
- Approve the payment.
- Reject the payment.
- Record a reason.
- Add internal notes.
- Mark a transaction as unrelated or duplicate where authorized.

Every manual match and approval must be audited.

## 12.6 Payment verification rules

- Verify the actual merchant credit.
- Verify the exact received amount.
- Verify the beneficiary.
- Verify transaction date.
- Verify UTR/RRN where available.
- Prevent duplicate UTR usage.
- Prevent one merchant transaction from being approved for multiple bookings.
- Normalize references before duplicate checks.
- Prevent double approval.
- Make approval idempotent.
- Require rejection reasons.
- Allow controlled resubmission where appropriate.
- Record the reviewer and timestamp.
- Maintain an immutable audit history.
- Restrict transaction data to authorized finance users.
- Never automatically approve through OCR or screenshot analysis.
- Never trust frontend payment status.

## 12.7 Payment and booking data model

Keep payment status and booking status separate.



Suggested payment entities:

- `payment_attempts`
- `payment_callback_events`
- `merchant_transactions`
- `bank_import_batches`
- `bank_import_rows`
- `payment_reconciliation_records`
- `payment_verifications`
- `merchant_configurations`

Suggested responsibilities:



**`payment_attempts`**

- Booking association.
- Attempt identifier.
- Expected amount.
- Merchant configuration snapshot.
- UPI intent initiation details.
- Callback availability.
- Returned transaction reference, if available.
- Attempt status and timestamps.

**`payment_callback_events`**

- Payment attempt association.
- Callback payload.
- Received fields.
- Callback source, if known.
- Processing status.
- Idempotency information.
- Received timestamp.

**`merchant_transactions`**

- Normalized bank transaction.
- Original transaction details.
- Amount.
- Credit/debit direction.
- Transaction reference.
- Beneficiary information, if available.
- Source import batch.
- Reconciliation status.

**`bank_import_batches`**

- Uploaded file metadata.
- Importing finance user.
- Import timestamp.
- Row counts.
- Import status.
- Validation summary.

**`bank_import_rows`**

- Original row information.
- Normalized values.
- Validation result.
- Duplicate indicator.
- Linked merchant transaction where applicable.

**`payment_reconciliation_records`**

- Payment attempt.
- Candidate merchant transaction.
- Matching reasons.
- Match confidence.
- Reviewer decision.
- Resolution status.

**`payment_verifications`**

- Booking.
- Payment attempt.
- Merchant transaction.
- Approved/rejected decision.
- Reviewer.
- Decision timestamp.
- Rejection reason.
- Internal notes.

Use unique constraints and transaction boundaries to prevent a merchant transaction from being approved more than once.

## 12.8 Payment lifecycle

Suggested payment statuses:
```
INITIATED
  → AWAITING_UPI_RESPONSE
  → AWAITING_RECONCILIATION
  → MATCH_SUGGESTED
  → UNDER_REVIEW
  → APPROVED
```

Additional states:
```
FAILED
CANCELLED
REJECTED
RESUBMISSION_REQUIRED
EXPIRED
UNMATCHED
REFUND_PENDING
REFUNDED
```

Do not force every payment through every status. Handle missing callbacks and unmatched bank transactions properly.



Booking lifecycle must remain separate:
```
PENDING_PAYMENT
  → PENDING_VERIFICATION
  → CONFIRMED
```

Additional booking states:
```
EXPIRED
CANCELLED
REJECTED
REFUND_PENDING
REFUNDED
```

Only a confirmed booking can receive an active ticket.

## 12.9 Future payment gateway support

Implement a provider abstraction so a future payment gateway can be integrated without rewriting booking and ticketing modules.



The initial implementation must remain centralized merchant UPI + bank CSV reconciliation.



Do not integrate a gateway in the initial version unless explicitly approved later.

---

## 13. Booking reservation and expiration

Implement configurable reservation windows.



Initial development defaults:

- Initial unpaid reservation: 15 minutes.
- Payment submitted or awaiting reconciliation: inventory remains reserved.
- Finance verification target: 24 hours.

These values must be configurable.



Do not silently release inventory while a submitted payment is awaiting verification.



Escalate overdue requests to finance administrators.



If a student pays after a booking expires:

- Identify the late transaction.
- Do not automatically confirm the expired booking.
- Allow finance to review the payment.
- If inventory is available, provide a controlled resolution.
- If inventory is unavailable, flag for manual refund or resolution.
- Never oversell inventory.

Implement background jobs to:

- Expire unpaid reservations.
- Release eligible inventory.
- Identify overdue verifications.
- Notify users.
- Identify unmatched and late payments.

Use database transactions to prevent races between expiration, callback processing, reconciliation and approval.

---

## 14. Free event registration

Free events must bypass the payment workflow.

1. Student selects a free ticket.
2. Student completes registration questions.
3. Backend validates eligibility.
4. Backend checks inventory.
5. Backend creates and confirms the booking atomically.
6. Ticket is generated immediately.
7. Student receives confirmation.

Prevent duplicate registrations according to event-level rules.



Support cancellation and waitlist policies.

---

## 15. Digital ticket generation

Generate tickets only for confirmed bookings.



Each ticket must contain:

- Unique ticket identifier.
- Human-readable ticket reference.
- Booking reference.
- Attendee name.
- Event name.
- Event poster.
- Organizer.
- Ticket category.
- Date and time.
- Venue.
- Ticket status.
- Secure QR code.
- Terms and instructions.

Support:

- In-app digital ticket.
- Downloadable PDF.
- Multiple tickets per booking.
- Individual attendee assignment.
- Team tickets.
- Festival passes.
- Multi-event access entitlements.

Generate a cryptographically secure opaque QR token.



Do not encode personal information, payment information or predictable database IDs in QR codes.



Store token hashes securely where appropriate.



Ticket generation must be idempotent. Repeated approval requests must never generate duplicate tickets.

---

## 16. QR scanning and event check-in

Provide an authorized scanner interface inside the React Native application.



Allow volunteers to select assigned events and checkpoints.



QR validation must verify:

- Ticket authenticity.
- Ticket status.
- Booking confirmation.
- Event or festival entitlement.
- Correct checkpoint.
- Valid date and access window.
- Previous check-in history.
- Cancellation or revocation status.

Scanner responses:

- Valid ticket — check-in successful.
- Already checked in.
- Invalid ticket.
- Wrong event.
- Wrong checkpoint.
- Cancelled ticket.
- Revoked ticket.
- Expired ticket.
- Unauthorized scanner.

Use atomic database operations and uniqueness constraints to prevent simultaneous duplicate check-ins.



Support manual ticket-reference lookup for damaged or unreadable QR codes.



Provide:

- Live attendee count.
- Total confirmed tickets.
- Checked-in attendees.
- Remaining attendees.
- Check-in history.
- Volunteer activity logs.

Prioritize online validation in the initial release. Design for controlled offline scanning in a future version.

---

## 17. Instincts and festival management

Build a generic festival module rather than hardcoding Instincts.



Instincts must be configurable as a festival containing multiple events.



Features:

- Dedicated landing page.
- Festival branding and banner.
- Festival description.
- Multi-day schedule.
- Associated events.
- Participating clubs.
- Performances.
- Workshops.
- Competitions.
- Pro shows.
- Festival announcements.
- Festival passes.
- Individual event tickets.
- Combo passes.
- Venue-specific access.

Hierarchy:
```
Festival
  ├── Festival Days
  ├── Events
  ├── Venues
  ├── Ticket Categories
  ├── Festival Passes
  ├── Access Entitlements
  └── Check-in Checkpoints
```

Example passes:

- Instincts Day 1 Pass.
- Instincts Day 2 Pass.
- Full Festival Pass.
- Pro Show Pass.
- Competition Pass.
- Workshop Pass.
- VIP Pass.
- Festival Combo Pass.

Implement entitlement-based access control.



A full festival pass grants access only to explicitly configured events and checkpoints.



Support configurable re-entry policies and multiple valid checkpoint check-ins without permitting unauthorized duplicate entry.



Prevent duplicate event purchases where a festival pass already includes that event, according to administrator-defined rules.



Support future festival editions without code changes.

---

## 18. Team registrations and custom forms

Support:

- Team name.
- Team leader.
- Minimum and maximum team size.
- Team member details.
- Member invitations or controlled assignment.
- Duplicate member prevention.
- Team eligibility validation.
- Per-team or per-member pricing.
- Team booking reference.
- Individual or team-level passes.

Allow organizers to create registration forms with:

- Short text.
- Long text.
- Number.
- Dropdown.
- Multiple choice.
- Checkbox.
- Date.
- Email.
- Phone number.

Support required fields and validation rules.



Store the form version associated with each registration. Preserve historical responses when forms change.

---

## 19. Finance dashboard

Create a dedicated finance dashboard optimized for payment reconciliation and verification.

### Summary metrics

- Total payment attempts.
- Pending verification.
- Approved payments.
- Rejected payments.
- Overdue verification requests.
- Gross confirmed collections.
- Refunds.
- Net confirmed collections.
- Imported bank transactions.
- Unmatched merchant transactions.
- Duplicate transaction warnings.
- CSV import batches.

### Payment verification queue

Display:

- Booking reference.
- Student name.
- Event.
- Club.
- Festival.
- Expected amount.
- Callback-reported amount, if available.
- UTR/RRN, if available.
- Payment attempt status.
- Candidate bank transaction.
- Submission timestamp.
- Current verification status.

### Bank statement management

Provide:

- CSV upload.
- File preview.
- Column mapping.
- Validation errors.
- Import confirmation.
- Batch history.
- Duplicate detection.
- Reconciliation suggestions.
- Unmatched transactions.
- Ambiguous matches.
- Manual matching.
- Reprocessing.
- Audit history.

### Finance actions

- Review payment attempt.
- Review callback details.
- Review merchant transaction.
- Compare expected and received amounts.
- Approve payment.
- Reject payment.
- Request additional information where necessary.
- Add internal notes.
- Resolve unmatched transactions.
- View audit history.

Require explicit confirmation before approval.



Use a concurrency-safe review lock so multiple finance users cannot process the same payment simultaneously.



A CSV match is a suggestion, not approval.

### Financial reports

Generate reports for individual clubs, events and festivals.



All money is collected centrally. Club-level reports represent accounting attribution only.



Do not implement automatic fund distribution in the initial release.

---

## 20. Cancellation and refunds

Implement:

- User cancellation requests.
- Organizer cancellation.
- Event cancellation.
- Refund eligibility validation.
- Refund requests.
- Finance approval.
- Manual refund processing.
- Refund transaction reference.
- Refund completion confirmation.
- Partial refunds where authorized.
- Ticket revocation.
- Inventory release according to policy.

Since payments are collected manually through UPI, refunds must also be manually processed by authorized finance personnel.



Do not mark a refund complete without authorized confirmation.



Maintain full financial and operational audit history.

---

## 21. Notifications

Implement in-app, email and optional push notifications.



Triggers:

- Registration successful.
- Payment initiated.
- UPI response received.
- Awaiting reconciliation.
- Payment submitted for review.
- Payment approved.
- Payment rejected.
- Additional information requested.
- Ticket generated.
- Booking expired.
- Event reminder.
- Event rescheduled.
- Venue changed.
- Event cancelled.
- Refund approved.
- Refund completed.
- Festival announcements.

Use background workers, retries and deduplication.



Use a transactional outbox or equivalent for critical booking and payment notifications.



Notification failures must not invalidate confirmed bookings.

---

## 22. Administration and analytics

Build role-specific dashboards.

### Super administrator

- Total users.
- Active clubs.
- Published events.
- Upcoming events.
- Total registrations.
- Confirmed bookings.
- Tickets issued.
- Pending payment verifications.
- Confirmed revenue.
- Refunds.
- Check-in statistics.
- Recent activity.

### Club dashboard

- Club events.
- Event registrations.
- Ticket sales.
- Capacity utilization.
- Confirmed revenue attribution.
- Attendance.
- Registration trends.

### Festival dashboard

- Festival registrations.
- Passes sold.
- Event-wise registrations.
- Day-wise attendance.
- Venue-wise attendance.
- Revenue attribution.
- Checkpoint activity.
- Ticket category performance.

### Reports

Support CSV exports for:

- Attendees.
- Bookings.
- Payment attempts.
- Merchant transactions, with restricted permissions.
- Reconciliation results.
- Refunds.
- Check-ins.
- Event performance.
- Festival performance.
- Club-wise financial summaries.

Enforce authorization on all exports.



Use real database-backed analytics. Never display hardcoded metrics.

---

## 23. PostgreSQL database design

Design a normalized relational database with foreign keys, indexes, constraints and appropriate transaction boundaries.

### Identity and access

- `users`
- `user_profiles`
- `roles`
- `permissions`
- `role_permissions`
- `user_role_assignments`
- `refresh_tokens`
- `email_verification_codes`

### Organizations

- `organizations`
- `organization_members`
- `organization_settings`

### Festivals and events

- `festivals`
- `festival_days`
- `events`
- `event_categories`
- `event_media`
- `event_coordinators`
- `event_approval_history`
- `venues`
- `event_faqs`
- `event_registration_forms`
- `registration_form_fields`

### Ticketing and bookings

- `ticket_types`
- `ticket_inventory`
- `bookings`
- `booking_items`
- `booking_attendees`
- `tickets`
- `ticket_access_entitlements`
- `ticket_check_ins`
- `waitlist_entries`

### Payments and reconciliation

- `merchant_configurations`
- `payment_attempts`
- `payment_callback_events`
- `merchant_transactions`
- `bank_import_batches`
- `bank_import_rows`
- `payment_reconciliation_records`
- `payment_verifications`
- `refunds`

### Operations

- `notifications`
- `notification_deliveries`
- `audit_logs`
- `file_uploads`
- `background_job_records`

Review whether additional tables are needed for team registration, custom forms, festival access and accounting attribution.



Use database-level uniqueness constraints for:

- Normalized merchant transaction references where available.
- Ticket tokens.
- Ticket references.
- Booking references.
- Check-in uniqueness according to access rules.
- Idempotency keys.

Do not rely only on application-level duplicate checks.



Document relationships and important transaction boundaries.

---

## 24. API architecture

Build modular REST APIs using FastAPI.



Organize routes by domain:

- Authentication.
- Users.
- Organizations.
- Clubs.
- Events.
- Festivals.
- Ticket categories.
- Inventory.
- Bookings.
- Payment attempts.
- Payment callbacks.
- Merchant configuration.
- Bank CSV imports.
- Reconciliation.
- Payment verification.
- Tickets.
- QR validation.
- Check-ins.
- Refunds.
- Notifications.
- Reports.
- Administration.

Requirements:

- Pydantic request and response schemas.
- Centralized error handling.
- Pagination and filtering.
- Authorization dependencies.
- Rate limiting where appropriate.
- Idempotency for critical operations.
- Structured logs.
- OpenAPI documentation.
- Consistent API response conventions.

Never expose internal database objects directly.

---

## 25. Security requirements

Implement:

- Secure password hashing.
- JWT access and refresh token rotation.
- RBAC enforced on the backend.
- Organization and event-level access isolation.
- Input validation.
- SQL injection prevention.
- XSS protection.
- CSRF protection where applicable.
- CORS configuration.
- Rate limiting.
- Secure file upload validation.
- MIME type and file size checks.
- Secure secret management.
- Audit logging.
- Sensitive data access restrictions.
- Database backup and restoration.
- Secure QR token generation.
- Idempotent payment approval.
- Secure CSV import handling.

Never commit:

- Real merchant credentials.
- Production API keys.
- Passwords.
- Database credentials.
- Private user data.

Payment screenshots, if exceptionally requested by finance, must be private and accessible only to authorized personnel.

---

## 26. Testing requirements

Implement automated tests for backend, web and mobile functionality.

### Authentication tests

- Registration.
- Login.
- Invalid credentials.
- OTP verification.
- Token refresh.
- Logout.
- Permission enforcement.

### Event tests

- Event creation.
- Approval.
- Rejection.
- Publication.
- Search and filtering.
- Organization isolation.

### Booking tests

- Free booking.
- Paid booking initiation.
- Inventory reservation.
- Expiry.
- Concurrent booking attempts.
- Overselling prevention.
- Cancellation.

### Payment tests

Test all of the following:

1. UPI intent creation with correct merchant and amount.
2. Callback with a transaction reference.
3. Callback with limited status fields.
4. Callback without UTR/RRN.
5. UPI cancellation.
6. UPI failure.
7. Duplicate callback.
8. Invalid callback payload.
9. Delayed callback.
10. Callback after booking expiry.
11. Bank CSV upload.
12. Invalid CSV format.
13. Missing CSV columns.
14. Duplicate CSV upload.
15. Duplicate bank transaction.
16. Exact UTR/RRN match.
17. Amount mismatch.
18. Ambiguous same-amount transactions.
19. Missing transaction reference.
20. Unmatched merchant transaction.
21. Manual finance matching.
22. Finance rejection.
23. Finance approval.
24. Duplicate approval attempts.
25. Attempt to approve one merchant transaction for two bookings.
26. Late payment after inventory expiry.
27. Refund workflow.

Verify that no callback, client response, screenshot or CSV match alone can confirm a paid booking.

### Ticket tests

- Ticket generation after approval.
- No ticket before approval.
- Idempotent ticket generation.
- QR validation.
- Invalid QR.
- Duplicate check-in.
- Concurrent check-in.
- Festival entitlement validation.

### Frontend tests

- Student web responsiveness.
- Mobile application navigation.
- Event discovery.
- Checkout.
- Payment pending states.
- My Tickets.
- Finance CSV upload and review.
- Admin permissions.
- Loading, empty and error states.

Do not claim tests passed unless they were actually run.

---

## 27. Performance and reliability

Implement:

- Database indexes for common search and reconciliation queries.
- Pagination for large datasets.
- Efficient event discovery.
- Background jobs for email and notifications.
- Caching where appropriate.
- Connection pooling.
- Structured logs.
- Error monitoring hooks.
- Health checks.
- Database backups.
- Reliable transaction boundaries.

Do not optimize prematurely. Prioritize correctness of payment, booking and ticketing flows.

---

## 28. Development environment and deployment

Provide a Docker Compose development environment containing:

- PostgreSQL.
- Redis.
- FastAPI backend.
- Background worker.
- MinIO.
- Student web application.
- Administration web portal.
- Local email testing service where appropriate.

The mobile application must connect to the backend through a configurable API URL.



Provide:

- `.env.example`.
- Database migration commands.
- Development seed commands.
- Local setup instructions.
- Student web setup.
- Admin web setup.
- Mobile emulator instructions.
- Physical device testing instructions.
- Production build instructions.
- Deployment instructions.
- Backup and restore commands.
- CI/CD workflows.

Use separate environments:

- Development.
- Testing.
- Staging.
- Production.

Use clearly marked demonstration merchant configuration in development.



Production payment functionality must remain disabled until an authorized administrator configures and verifies the real merchant account.

---

## 29. Implementation phases

Implement the application in the following order.

### Phase 1 — Foundation

- Inspect repository.
- Set up monorepo.
- Architecture documentation.
- Database schema.
- Docker environment.
- FastAPI foundation.
- Student web foundation.
- Admin web foundation.
- Mobile application foundation.
- Authentication.
- RBAC.
- Shared design system.

### Phase 2 — Event ecosystem

- Organization management.
- Club profiles.
- Event creation.
- Event approval.
- Event discovery.
- Event details.
- Search and filters.
- Ticket categories.

### Phase 3 — Free ticketing

- Booking engine.
- Inventory management.
- Free registrations.
- Digital tickets.
- My Tickets.
- Booking history.

### Phase 4 — Centralized UPI payment and reconciliation

- Central merchant configuration.
- Payment attempt creation.
- UPI intent/deep-link integration.
- Callback handling.
- Callback limitations and fallback states.
- Payment and booking status management.
- Bank CSV upload.
- CSV validation and column mapping.
- Merchant transaction storage.
- Reconciliation engine.
- Match suggestions.
- Unmatched transaction queue.
- Finance verification dashboard.
- Manual finance approval and rejection.
- Ticket issuance after approval.
- Audit trail.
- Refund workflows.

### Phase 5 — Event operations

- QR scanning.
- Check-in validation.
- Volunteer permissions.
- Attendance tracking.
- Attendee exports.

### Phase 6 — Instincts and festival management

- Festival landing pages.
- Multi-day schedules.
- Festival passes.
- Combo passes.
- Access entitlements.
- Team registrations.
- Multiple checkpoints.
- Festival analytics.

### Phase 7 — Production readiness

- Notifications.
- Analytics.
- Security hardening.
- Automated testing.
- Load testing.
- Accessibility review.
- Mobile UI refinement.
- CI/CD.
- Deployment documentation.

Complete and test each phase before declaring it finished.



Do not skip payment reconciliation testing.

---

## 30. Final acceptance criteria

The application is complete only when:

### Student experience

- Students can register and log in.
- Students can use the platform on mobile and laptop browsers.
- Students can use the mobile application.
- Students can discover and search published events.
- Students can register for free events.
- Students can book paid tickets through the centralized merchant UPI account.
- Students do not need to manually enter UTR in the normal workflow.
- Students do not need to upload payment screenshots in the normal workflow.
- Students can see accurate payment verification statuses.
- Students can access and download confirmed tickets.

### Payment and finance

- UPI intent uses the official centralized merchant account.
- Callback details are captured when actually provided.
- Missing callback transaction references are handled safely.
- Callback responses never automatically confirm payments.
- Finance can upload actual merchant bank statement CSV files.
- CSV rows are validated and normalized.
- Duplicate transactions and repeated imports are handled safely.
- Candidate matches are displayed for finance review.
- Ambiguous matches require manual resolution.
- A CSV match alone cannot approve payment.
- Finance explicitly approves or rejects transactions.
- One merchant transaction cannot confirm multiple bookings.
- Duplicate approvals are prevented.
- All financial decisions are audited.
- Paid tickets are generated only after finance approval.

### Ticketing and operations

- Free registrations confirm immediately.
- Inventory cannot be oversold.
- Expired reservations are handled correctly.
- Digital QR tickets are generated.
- QR tickets can be securely validated.
- Duplicate check-ins are prevented.
- Festival passes support configured access entitlements.
- Instincts works as a configurable multi-event festival.

### Administration

- Clubs can manage their own events.
- Authorized administrators can approve events.
- Finance can reconcile centralized collections.
- Clubs can access their own event reports.
- Administrators can manage platform operations.
- Backend authorization tests pass.

### Production readiness

- Automated tests pass.
- Database migrations work.
- Docker development environment works.
- Setup instructions are complete.
- Deployment instructions are complete.
- No critical production flow depends on fake data or placeholder logic.
- Known limitations are documented.

---

## 31. Final deliverables

Deliver:

1. React Native mobile application.
2. Responsive student web application.
3. Responsive web administration portal.
4. FastAPI backend.
5. PostgreSQL schema and migrations.
6. Secure authentication and authorization.
7. Organization and club management.
8. Event discovery and management.
9. Free and paid booking system.
10. Centralized merchant UPI payment integration.
11. UPI callback/deep-link handling.
12. Bank statement CSV import and reconciliation.
13. Finance approval and rejection dashboard.
14. Digital QR ticketing system.
15. Check-in and attendance management.
16. Instincts and generic festival management.
17. Team registration and custom forms.
18. Finance and administrative dashboards.
19. Refund management.
20. Automated test suite.
21. Docker development environment.
22. CI/CD configuration.
23. API documentation.
24. Architecture and database documentation.
25. Deployment and operations documentation.
26. Final implementation walkthrough with screenshots and actual test results.

---

## 32. Final instruction to Antigravity

Start by inspecting the existing workspace and identifying the current implementation state.



Then:

1. Create the architecture and implementation plan.
2. Identify dependencies and risks.
3. Design the database schema.
4. Set up the monorepo and development environment.
5. Implement Phase 1.
6. Test Phase 1.
7. Continue sequentially through the remaining phases.

Maintain `PROGRESS.md` throughout development.



For each phase, report:

- What was implemented.
- Files and modules created or modified.
- Database changes.
- APIs added.
- Tests executed.
- Test results.
- Known limitations.
- Remaining tasks.

Do not skip phases or silently replace requested functionality with placeholders.



Do not claim UPI callback functionality is universal. Test the actual supported UPI applications and clearly document which transaction fields are returned.



Do not claim a payment is confirmed until the finance approval process has completed.



Build this as a real consumer-facing product for SSN Lakshya, not as a college mini-project.