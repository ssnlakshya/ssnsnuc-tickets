# MASTER DEVELOPMENT PROMPT — SSNSNUC TICKETS

## 1. Role and objective

Act as a senior software architect, full-stack developer, mobile application engineer, UI/UX designer, database architect, security engineer and QA engineer.

Your objective is to architect, design, develop, test and document a complete production-ready college event discovery and ticketing platform named **ssnsnuc-tickets**, managed by SSN Lakshya for SSN College of Engineering and Shiv Nadar University Chennai.

The application should essentially be a college-specific version of District.in, enabling students to discover events, register for free events, purchase tickets for paid events, receive digital passes and participate in events organized by various college clubs, departments, committees and festival teams.

Do not build a simple CRUD application or a static UI prototype. Build a functional, scalable, modular and secure product that can be deployed and used by actual students and organizers.

---

## 2. Antigravity execution instructions

Operate as an autonomous engineering agent throughout the development lifecycle.

Before implementing:

1. Inspect the entire existing workspace and repository.
2. Identify existing code, configurations and reusable components.
3. Do not overwrite functional existing code unnecessarily.
4. Create a comprehensive implementation plan.
5. Design the database schema and system architecture.
6. Identify security risks, concurrency issues and business logic requirements.
7. Divide implementation into independently testable phases.
8. Create and maintain a task checklist.
9. Use browser-based testing for the web application and appropriate emulator/device testing for the mobile application.
10. Generate implementation walkthroughs and testing artifacts after each major phase.

Maintain the following documentation:

- `README.md`
- `ARCHITECTURE.md`
- `IMPLEMENTATION_PLAN.md`
- `DATABASE_SCHEMA.md`
- `API_DOCUMENTATION.md`
- `SECURITY.md`
- `PAYMENT_WORKFLOW.md`
- `DEPLOYMENT.md`
- `TESTING.md`
- `PROGRESS.md`
- `AGENTS.md`

Do not stop after generating the architecture or implementation plan. Continue implementing the application phase by phase.

Do not claim that a feature is complete unless its actual functionality has been implemented and tested.

Never use mock APIs, hardcoded analytics, fake payment approvals or placeholder functionality in production flows.

Use seed data only in development and demonstration environments.

Ask for human approval before destructive database operations, live payment configuration, production deployments or irreversible changes.

---

## 3. Technology stack

### Mobile application

- React Native
- Expo
- TypeScript with strict mode
- Expo Router
- TanStack Query
- Zustand for lightweight client-side state
- React Hook Form
- Zod
- Expo Camera for QR scanning
- Expo SecureStore for secure token storage
- Expo Notifications
- React Native Reanimated
- A reusable design system and component library

Support Android and iOS using a shared codebase.

### Web administration portal

- Next.js using App Router
- TypeScript
- Tailwind CSS
- shadcn/ui
- TanStack Query
- TanStack Table
- React Hook Form
- Zod
- Recharts for analytics

The web portal must be responsive and support desktops, tablets and mobile browsers.

### Backend

- Python
- FastAPI
- SQLAlchemy 2.0
- Pydantic v2
- Alembic for database migrations
- PostgreSQL
- Redis for caching, rate limiting and background job coordination where required
- Celery or an appropriate background job framework
- JWT-based authentication
- Argon2id password hashing
- OpenAPI documentation
- Pytest

### Storage

Use S3-compatible object storage for:

- Event posters
- Club logos
- Event banners
- Payment screenshots
- Supporting documents
- Generated ticket PDFs

Support MinIO for local development and AWS S3 or Cloudflare R2 for production.

### Infrastructure

- Docker
- Docker Compose
- GitHub Actions
- Environment-based configuration
- Structured logging
- Health-check endpoints
- Automated database migrations
- Automated testing
- Database backup and restoration strategy

Prefer free and open-source technologies wherever practical.

Use compatible stable dependency versions. Avoid release candidates and unnecessary dependencies.

---

## 4. Repository structure

Use a modular monorepo architecture.

```text
ssnsnuc-tickets/
├── apps/
│   ├── mobile/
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

Maintain a single source of truth for API contracts. Generate TypeScript API types from FastAPI's OpenAPI specification wherever practical.

---

## 5. Product branding and UI/UX

Application identifier: `ssnsnuc-tickets`

Display name: SSN SNUC Tickets

Managed by: SSN Lakshya

Use District.in as the primary design and user experience reference.

Inspect publicly accessible District pages to understand:

- Event discovery experience
- Visual hierarchy
- Event cards
- Poster presentation
- Search and filtering
- Event details
- Ticket selection
- Checkout experience
- Digital tickets
- Navigation patterns
- Featured collections

Do not copy District's proprietary assets, branding, source code or exact layouts. Create an original visual identity inspired by its usability and design principles.

### Design requirements

- Premium consumer-facing mobile experience
- Modern typography
- Large, immersive event posters
- Rounded event cards
- Clean spacing and visual hierarchy
- Smooth animations
- Skeleton loading states
- Bottom-sheet interactions
- Clear primary call-to-action buttons
- Light and dark mode
- Accessible color contrast
- Responsive layouts
- Proper empty, loading, success and error states
- Consistent design tokens
- Minimal checkout friction

Use a provisional configurable brand palette until official SSN Lakshya branding assets are provided.

Avoid making the student-facing application resemble an ERP, institutional dashboard or generic administrative template.

---

## 6. User roles and permissions

Implement granular role-based access control with organization-level and event-level permission scopes.

A user may hold multiple roles.

### 6.1 Student / Attendee

- Discover published events
- Search and filter events
- View event details
- Register for free events
- Book paid event tickets
- Submit UTR or transaction reference
- Upload payment proof
- Track payment verification status
- Access confirmed digital tickets
- View QR passes
- Download tickets
- View booking history
- Save favorite events
- Receive notifications
- Manage profile

### 6.2 Club Administrator

- Manage assigned club profile
- Create events
- Upload event posters
- Configure ticket categories
- Set ticket prices and capacities
- Submit events for publication approval
- Manage assigned event coordinators
- View event registrations
- View event-specific financial summaries
- Export attendee lists
- View event analytics

Club administrators must not be able to modify merchant payment details or approve payments by default.

### 6.3 Event Coordinator

- Manage assigned events
- Update permitted event information
- View registrations
- Manage attendees
- Configure permitted event settings
- View check-in statistics
- Assign authorized check-in volunteers where permitted

### 6.4 Check-in Volunteer

- Access assigned events only
- Scan attendee QR tickets
- Validate tickets
- Perform check-in
- View limited attendee information
- Identify invalid, cancelled and already-used tickets

Volunteers must not access payment screenshots, finance information or unrelated events.

### 6.5 Finance Team

- View payment verification queue
- Inspect payment proofs
- Verify UTR against actual merchant bank or UPI transaction records
- Approve or reject payment submissions
- Request corrected payment information
- Detect duplicate transaction references
- Manage reconciliation
- Record refunds
- Export financial reports
- View transaction audit history

### 6.6 Lakshya Tech Team

- Manage system configurations
- Manage users and permissions
- Monitor application health
- Manage operational issues
- Access payment verification only when explicitly granted the relevant permission
- Review audit logs
- Manage application-level settings

### 6.7 Festival Administrator

- Manage festivals such as Instincts
- Create and manage festival-specific events
- Assign festival coordinators
- Manage festival passes
- Configure festival access rules
- View festival-wide analytics
- Manage festival registrations and check-ins

### 6.8 Super Administrator

- Manage all organizations
- Manage all users and roles
- Approve clubs and events
- Suspend users and organizations
- Manage centralized merchant configuration
- Manage system-wide policies
- Access system-wide analytics
- Manage feature flags
- Review audit logs
- Oversee platform operations

Enforce all permissions on the backend. Frontend route protection alone is insufficient.

---

## 7. Authentication and onboarding

Implement secure authentication and onboarding.

Support:

- Email-based registration
- Email verification using OTP
- Secure password-based login
- Password reset
- Access and refresh tokens
- Refresh token rotation
- Session revocation
- Logout from all devices
- Account suspension
- Optional future institutional SSO integration

Student profile fields:

- Full name
- Email address
- Phone number
- Institution: SSN or SNUC
- Department
- Year of study
- Registration or roll number
- Profile picture

Allow administrators to configure accepted institutional email domains.

Do not hardcode institutional domains without confirmation.

Support external attendees through an event-level eligibility policy for events such as Instincts, if organizers enable it.

Never allow public users to self-assign privileged roles.

---

## 8. Student application

### Bottom navigation

Implement five primary navigation tabs:

1. Explore
2. Search
3. My Tickets
4. Saved
5. Profile

### Explore page

Include:

- SSN Lakshya branding
- Search bar
- Featured event carousel
- Upcoming events
- Trending events based on actual platform data
- Happening today
- This weekend
- Free events
- Technical events
- Cultural events
- Workshops
- Competitions
- Sports events
- Club collections
- Festival collections
- Instincts special section
- Recently announced events

All sections must be driven by backend data.

### Event discovery

Support filtering by:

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

### Event details page

Display:

- Event title
- High-quality poster
- Organizer and club details
- Date and time
- Venue
- Event description
- Event highlights
- Rules and regulations
- Eligibility criteria
- Registration deadline
- Available ticket categories
- Pricing
- Remaining availability where enabled
- Contact information
- Refund and cancellation policy
- FAQs
- Related events
- Share event option
- Save event option

Provide a sticky bottom CTA:

- Register for Free
- Book Tickets
- Sold Out
- Registration Closed
- Coming Soon
- Join Waitlist, when enabled

---

## 9. Club and organization management

Support organizations of different types:

- Student clubs
- Technical clubs
- Cultural clubs
- Departments
- College committees
- Festival organizing teams
- Institutional organizations

Each organization should have:

- Name
- Slug
- Description
- Logo
- Cover image
- Contact information
- Social links
- Assigned administrators
- Assigned coordinators
- Verification status
- Active or inactive status
- Public organization page
- Upcoming and past events

Allow organizations to manage their own resources without accessing other organizations' private data.

Implement tenant-like organization isolation at the service and authorization layers.

---

## 10. Event creation and management

Allow authorized organizers to create:

- Free events
- Paid events
- Hybrid events with free and paid ticket categories
- Individual events
- Team events
- Multi-day events
- Festival events
- Invite-only events
- Workshops
- Competitions
- General admission events

Event creation fields:

- Event name
- Slug
- Short description
- Detailed description
- Category
- Organization
- Festival association, if applicable
- Poster
- Gallery images
- Venue
- Start date and time
- End date and time
- Registration opening date
- Registration closing date
- Eligibility
- Rules
- FAQs
- Contact details
- Maximum capacity
- Ticket categories
- Custom registration questions
- Refund policy
- Visibility
- Publication status

Event lifecycle:

```text
DRAFT
  → PENDING_APPROVAL
  → PUBLISHED
  → REGISTRATION_CLOSED
  → COMPLETED
  → ARCHIVED
```

Support rejection, requested changes and cancellation as appropriate.

Events must not become publicly visible until approved when approval is required.

Allow administrators to configure whether verified clubs require publication approval.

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

Each ticket category must support:

- Name
- Description
- Price in INR
- Total capacity
- Sales opening and closing dates
- Maximum quantity per user
- Minimum quantity where applicable
- Eligibility restrictions
- Visibility
- Active status
- Per-ticket or per-team pricing
- Associated access entitlements

Store monetary amounts as integer paise or an appropriate exact numeric representation. Never use floating-point arithmetic for money.

Prevent overselling using PostgreSQL transactions, row-level locking and database constraints.

Maintain separate inventory states for:

- Available
- Temporarily reserved
- Pending payment verification
- Confirmed
- Cancelled
- Released

Do not rely on frontend availability checks.

---

## 12. Centralized merchant payment system

IMPORTANT: The initial version must not integrate an automated payment gateway.

All paid events across all clubs and festivals must use a single centralized merchant UPI account managed by authorized SSN Lakshya administrators.

Clubs must not configure their own payment QR codes, UPI IDs or merchant accounts.

### Central merchant configuration

Store:

- Merchant display name
- Merchant UPI ID
- Official merchant QR image
- Payment instructions
- Configuration version
- Active status
- Last updated by
- Last updated timestamp

Restrict modification to explicitly authorized administrators.

Require re-authentication for sensitive merchant configuration changes and maintain complete audit history.

Existing bookings must retain a snapshot of the merchant configuration shown during checkout.

### Payment workflow

When a user books a paid event:

1. User selects the ticket category and quantity.
2. Backend validates eligibility and availability.
3. Backend calculates the exact payable amount.
4. Backend creates a unique booking reference.
5. Backend reserves the requested inventory.
6. Application displays the official centralized merchant QR.
7. Application displays the merchant name, UPI ID, payable amount and booking reference.
8. User completes payment using an external UPI application.
9. User returns to the ticketing application.
10. User enters the UTR or transaction reference.
11. User uploads a payment screenshot.
12. User submits the payment for manual verification.
13. Booking status changes to pending verification.
14. Finance or an explicitly authorized tech team member verifies the transaction against actual merchant records.
15. Authorized verifier approves or rejects the payment.
16. Upon approval, the booking is confirmed.
17. Digital tickets are generated automatically.
18. User receives an in-app notification and email confirmation.

Display the same official merchant QR for every paid event.

Optionally support a UPI payment intent for same-device payments, but it must always use the centralized merchant account.

Never treat a UPI application callback, screenshot, UTR submission or client-side success message as proof of payment.

Only authorized manual approval after reconciliation with merchant records can confirm a paid booking.

### Payment submission fields

- Booking ID
- Booking reference
- User ID
- Expected amount
- User-reported paid amount
- UTR or transaction reference
- Payment screenshot
- Payment date and time, if provided
- Submission timestamp
- Verification status
- Verified by
- Verified timestamp
- Rejection reason
- Internal finance notes
- Merchant configuration snapshot

### Payment lifecycle

```text
AWAITING_PAYMENT
  → SUBMITTED
  → UNDER_REVIEW
  → APPROVED
```

Additional states:

- REJECTED
- RESUBMISSION_REQUIRED
- EXPIRED
- REFUND_PENDING
- REFUNDED

Payment status and booking status must be maintained separately.

### Payment verification rules

- Detect duplicate UTR submissions across the entire platform.
- Normalize transaction references before duplicate checks.
- Prevent one merchant transaction from being approved for multiple bookings.
- Support appropriate transaction-reference formats without assuming every payment provider uses the same format.
- Verify the actual received amount.
- Verify the actual beneficiary.
- Verify the transaction date.
- Record the bank or merchant transaction reference used for reconciliation.
- Require a reason for rejection.
- Allow controlled resubmission.
- Prevent double approval.
- Ensure approval is idempotent.
- Record all verification actions in an immutable audit trail.
- Restrict payment proof access to authorized personnel.
- Never expose payment screenshots publicly.
- Never automatically approve based on OCR or screenshot analysis.

Implement a provider abstraction so that a payment gateway can be integrated in the future without rewriting the booking and ticketing modules.

---

## 13. Booking reservation and expiration

Implement configurable reservation windows.

Example development defaults:

- Initial payment window: 15 minutes
- Submitted payments: inventory remains reserved while awaiting verification
- Verification target: 24 hours

These values must be configurable by authorized administrators.

Once a payment has been submitted, do not silently release the inventory merely because the verification target has elapsed.

Escalate overdue verification requests to finance administrators.

If a user has paid after a booking expired, provide a controlled reconciliation workflow.

If inventory is no longer available, flag the payment for manual resolution or refund instead of overselling.

Implement background jobs to:

- Expire unpaid reservations
- Release eligible inventory
- Identify overdue verification requests
- Notify users
- Identify unmatched or late payment submissions

Use database transactions to prevent race conditions between reservation expiration, payment submission and approval.

---

## 14. Free event registration

Free events must not require payment submission.

Workflow:

1. User selects the free ticket category.
2. User completes registration questions.
3. Backend validates eligibility.
4. Backend checks inventory.
5. Backend creates and confirms the booking atomically.
6. Ticket is generated immediately.
7. User receives a confirmation notification.

Prevent duplicate registrations according to event-level rules.

Support configurable cancellation and waitlist policies.

---

## 15. Digital ticket generation

Generate tickets only for confirmed bookings.

Each ticket must contain:

- Unique ticket identifier
- Human-readable ticket reference
- Booking reference
- Attendee name
- Event name
- Event poster
- Organizer name
- Ticket category
- Date
- Time
- Venue
- Ticket status
- Secure QR code
- Terms and instructions

Support:

- In-app digital ticket
- Downloadable PDF ticket
- Multiple tickets within one booking
- Individual attendee assignment
- Team tickets
- Festival passes
- Multi-event access entitlements

Generate a cryptographically secure opaque QR token.

Do not encode personal information, payment information or predictable database identifiers directly into the QR code.

Store token hashes securely where applicable.

Ticket generation must be idempotent.

A repeated payment approval request must never generate duplicate tickets.

---

## 16. QR scanning and event check-in

Provide an authorized scanner interface inside the React Native application.

Allow check-in volunteers to select their assigned event or checkpoint.

QR validation must verify:

- Ticket authenticity
- Ticket status
- Booking confirmation
- Event or festival entitlement
- Correct checkpoint
- Valid date and access window
- Previous check-in history
- Cancellation or revocation status

Scanner responses:

- Valid ticket — check-in successful
- Already checked in
- Invalid ticket
- Wrong event
- Wrong access checkpoint
- Cancelled ticket
- Revoked ticket
- Expired ticket
- Unauthorized scanner

Use atomic database operations and uniqueness constraints to prevent simultaneous duplicate check-ins.

Support manual ticket-reference lookup for damaged or unreadable QR codes.

Provide:

- Live attendee count
- Total confirmed tickets
- Checked-in attendees
- Remaining attendees
- Check-in history
- Volunteer activity logs

Prioritize online validation for the initial release.

Do not implement insecure offline validation that could allow the same ticket to be accepted multiple times.

Design the architecture to support controlled offline scanning and synchronization in a future release.

---

## 17. Instincts and festival management

Build a dedicated festival module rather than hardcoding Instincts as a special event.

Instincts should be configurable as a festival entity containing multiple events.

Festival features:

- Dedicated landing page
- Festival branding
- Festival banner
- Festival description
- Multi-day schedule
- Associated events
- Participating clubs
- Performances
- Workshops
- Competitions
- Pro shows
- Festival-wide announcements
- Festival passes
- Individual event tickets
- Combo passes
- Venue-specific access

Support the hierarchy:

```text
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

- Instincts Day 1 Pass
- Instincts Day 2 Pass
- Full Festival Pass
- Pro Show Pass
- Competition Pass
- Workshop Pass
- VIP Pass
- Festival Combo Pass

Implement entitlement-based access control.

A full festival pass should grant access only to events and checkpoints explicitly included in its entitlement configuration.

A festival pass must support multiple valid check-ins at different checkpoints without permitting unauthorized duplicate entry.

Support configurable re-entry policies.

Prevent duplicate purchases or registrations where a festival pass already includes the relevant event, according to administrator-defined rules.

Provide festival-wide and event-specific analytics.

The festival architecture must support future editions of Instincts and other college festivals without code changes.

---

## 18. Team registrations and custom forms

Support events that require team participation.

Features:

- Team name
- Team leader
- Configurable minimum and maximum team size
- Team member details
- Member invitations or controlled member assignment
- Duplicate member prevention
- Team eligibility validation
- Per-team or per-member pricing
- Team booking reference
- Individual or team-level passes

Allow organizers to create custom registration forms.

Supported field types:

- Short text
- Long text
- Number
- Dropdown
- Multiple choice
- Checkbox
- Date
- Email
- Phone number

Support required fields and validation rules.

Store the form version associated with each registration.

Do not lose historical responses when organizers update a registration form.

---

## 19. Finance dashboard

Create a dedicated finance dashboard optimized for high-volume manual verification.

### Summary metrics

- Total submitted payments
- Pending verification
- Approved payments
- Rejected payments
- Overdue verification requests
- Gross confirmed collections
- Refunds
- Net confirmed collections
- Unmatched merchant transactions

### Verification queue

Display:

- Booking reference
- Student name
- Event
- Club
- Festival
- Expected amount
- Reported paid amount
- UTR
- Payment screenshot
- Submission timestamp
- Current status

Provide:

- Search by UTR
- Search by booking reference
- Event filters
- Club filters
- Festival filters
- Date filters
- Status filters
- Amount filters
- Duplicate transaction warnings
- Payment screenshot preview
- Approve payment
- Reject payment
- Request resubmission
- Internal notes

Require confirmation before approval.

Use a review-lock or concurrency-safe workflow to prevent multiple reviewers from processing the same submission simultaneously.

Support optional bank statement or merchant transaction CSV import for reconciliation.

CSV import must not automatically approve payments.

Provide a comparison between merchant transactions and submitted payments.

Generate financial reports for individual clubs, events and festivals.

All money is collected centrally. Club-level reports represent accounting attribution, not separate merchant accounts or automatic payouts.

Do not implement automatic fund distribution in the initial release.

---

## 20. Cancellation and refunds

Implement controlled cancellation and refund management.

Support:

- User cancellation requests
- Organizer cancellation
- Event cancellation
- Refund eligibility validation
- Refund requests
- Finance approval
- Manual refund processing
- Refund transaction reference
- Refund completion confirmation
- Partial refunds where authorized
- Ticket revocation
- Inventory release according to policy

Since payments are collected manually through UPI, refunds must also be manually processed by authorized finance personnel.

Do not mark refunds as completed without an authorized confirmation.

Maintain full financial and operational audit history.

---

## 21. Notifications

Implement in-app notifications, email notifications and optional push notifications.

Notification triggers:

- Registration successful
- Payment submitted
- Payment under review
- Payment approved
- Payment rejected
- Resubmission requested
- Ticket generated
- Booking expired
- Event reminder
- Event rescheduled
- Venue changed
- Event cancelled
- Refund approved
- Refund completed
- Festival announcements

Use background workers for notification delivery.

Implement retries and deduplication.

Use a transactional outbox or equivalent reliable mechanism for critical booking and payment notifications.

Notification failures must not invalidate confirmed bookings.

---

## 22. Administration and analytics

Build separate role-specific dashboards.

### Super administrator dashboard

- Total users
- Active clubs
- Published events
- Upcoming events
- Total registrations
- Confirmed bookings
- Tickets issued
- Pending payment verifications
- Confirmed revenue
- Refunds
- Check-in statistics
- Recent system activity

### Club dashboard

- Club events
- Event registrations
- Ticket sales
- Capacity utilization
- Confirmed revenue attribution
- Attendance
- Registration trends

### Festival dashboard

- Festival-wide registrations
- Passes sold
- Event-wise registrations
- Day-wise attendance
- Venue-wise attendance
- Revenue attribution
- Checkpoint activity
- Ticket category performance

### Reports

Support CSV exports for:

- Attendees
- Bookings
- Payments
- Refunds
- Check-ins
- Event performance
- Festival performance
- Club-wise financial summaries

Enforce authorization on all report generation and export endpoints.

Use real database-backed analytics. Do not display hardcoded metrics.

---

## 23. PostgreSQL database design

Design a normalized relational database with appropriate foreign keys, indexes, constraints and transaction boundaries.

Core tables:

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
- `inventory_reservations`
- `registration_responses`
- `tickets`
- `ticket_entitlements`
- `teams`
- `team_members`
- `waitlist_entries`

### Payments

- `merchant_configurations`
- `payment_submissions`
- `payment_verifications`
- `merchant_transactions`
- `payment_reconciliation_records`
- `refunds`

### Check-in

- `checkpoints`
- `checkin_assignments`
- `checkins`
- `checkin_attempts`

### Platform

- `favorites`
- `notifications`
- `notification_preferences`
- `device_tokens`
- `outbox_events`
- `audit_logs`
- `system_settings`

Use UUIDs for public-facing identifiers.

Use UTC for database timestamps and display event times in Asia/Kolkata.

Add database-level constraints for:

- Unique ticket references
- Unique booking references
- Unique normalized approved transaction references
- Non-negative monetary amounts
- Valid inventory counts
- Valid event date ranges
- Duplicate check-in prevention
- Appropriate registration uniqueness

Use soft deletion only where appropriate.

Never hard-delete confirmed financial transactions or audit records through ordinary application workflows.

Create Alembic migrations and development seed scripts.

Generate an ER diagram and document the relationships.

---

## 24. API design

Use versioned REST APIs under `/api/v1`.

Implement endpoint groups for:

- `/auth`
- `/users`
- `/organizations`
- `/festivals`
- `/events`
- `/ticket-types`
- `/bookings`
- `/payments`
- `/tickets`
- `/checkins`
- `/refunds`
- `/notifications`
- `/favorites`
- `/analytics`
- `/admin`
- `/merchant`
- `/reports`

Representative endpoints:

```text
POST   /auth/register
POST   /auth/verify-email
POST   /auth/login
POST   /auth/refresh

GET    /events
GET    /events/{event_id}
POST   /events
PATCH  /events/{event_id}
POST   /events/{event_id}/submit
POST   /events/{event_id}/approve

GET    /festivals
GET    /festivals/{festival_id}
GET    /festivals/{festival_id}/events

POST   /bookings
GET    /bookings/me
GET    /bookings/{booking_id}
POST   /bookings/{booking_id}/cancel

GET    /bookings/{booking_id}/payment-instructions
POST   /bookings/{booking_id}/payment-submissions

GET    /payments/verification-queue
POST   /payments/{payment_id}/approve
POST   /payments/{payment_id}/reject
POST   /payments/{payment_id}/request-resubmission

GET    /tickets/me
GET    /tickets/{ticket_id}
GET    /tickets/{ticket_id}/pdf

POST   /checkins/validate
POST   /checkins/confirm

GET    /admin/analytics
GET    /reports/events/{event_id}
```

Implement:

- Consistent response structures
- Structured error responses
- Pagination
- Filtering
- Sorting
- Input validation
- Authorization dependencies
- Idempotency keys for critical operations
- Rate limiting
- OpenAPI documentation

Never trust client-supplied prices, permissions, booking ownership or inventory values.

---

## 25. Security requirements

Treat the application as a production system handling personal information and financial records.

Implement:

- Secure password hashing
- Short-lived access tokens
- Refresh token rotation
- Role-based and resource-level authorization
- Protection against IDOR
- SQL injection protection
- XSS protection
- CSRF protection where applicable
- Restricted CORS configuration
- Rate limiting
- OTP abuse prevention
- Login attempt throttling
- Secure file uploads
- File size and MIME-type validation
- Private payment-proof storage
- Short-lived signed URLs
- Secure secret management
- HTTPS in production
- Audit logging
- Sensitive data redaction in logs
- Database backups
- Recovery procedures

Never expose:

- Database credentials
- JWT signing secrets
- Storage credentials
- Private payment screenshots
- Full transaction references to unauthorized users
- Personal attendee data to unrelated clubs

Prevent:

- Ticket forgery
- Ticket replay
- Duplicate payment approvals
- UTR reuse
- Unauthorized merchant QR replacement
- Inventory overselling
- Privilege escalation
- Cross-organization data leakage
- Unauthorized event modification

Define configurable data retention policies for payment screenshots and personal information.

Follow applicable Indian data protection requirements and institutional privacy policies.

---

## 26. Performance and scalability

Design for ordinary club events and high-demand festival registrations.

Use the following provisional load-testing targets:

- 10,000 registered users
- 1,000 concurrent active users
- High-volume booking requests during festival launches
- Multiple simultaneous check-in checkpoints
- Thousands of ticket validations during festival operations

These are engineering targets, not claims about actual campus usage.

Implement:

- Efficient database indexes
- Connection pooling
- Server-side pagination
- Optimized queries
- Image compression
- Lazy loading
- Public event caching
- Background processing
- Efficient inventory transactions
- Appropriate cache invalidation
- Request timeouts
- Structured monitoring

PostgreSQL must remain the authoritative source of truth for bookings, inventory, payments and tickets.

Redis must not be the sole source of truth for financial or inventory records.

Load-test critical booking and check-in flows.

---

## 27. Testing requirements

Implement automated unit, integration and end-to-end tests.

Mandatory scenarios:

1. Student registration and email verification.
2. Unauthorized privileged role assignment.
3. Club event creation.
4. Event approval and publication.
5. Free event registration.
6. Paid event booking.
7. Merchant QR display.
8. Payment proof submission.
9. Payment approval.
10. Payment rejection and resubmission.
11. Duplicate UTR detection.
12. Simultaneous payment approval attempts.
13. Ticket generation after approval.
14. Prevention of tickets before approval.
15. Simultaneous booking requests for the last available ticket.
16. Booking expiration.
17. Payment submission during expiration.
18. Late payment reconciliation.
19. Valid QR check-in.
20. Duplicate QR check-in.
21. Wrong-event QR check-in.
22. Festival pass entitlement validation.
23. Team registration.
24. Event cancellation.
25. Refund processing.
26. Cross-organization access prevention.
27. Unauthorized payment proof access.
28. Merchant configuration modification restrictions.
29. Notification delivery retries.
30. Mobile and web responsive behavior.

Use Playwright for web end-to-end testing.

Use appropriate React Native testing tools and device or emulator testing for mobile flows.

Do not substitute SQLite for PostgreSQL when testing transaction and concurrency behavior.

Document test results, failures and unresolved issues.

---

## 28. Deployment and development environment

Provide a working Docker Compose environment containing:

- FastAPI backend
- PostgreSQL
- Redis
- Background worker
- MinIO
- Web administration portal
- Local email testing service where appropriate

The mobile application must connect to the local backend through a configurable API URL.

Provide:

- `.env.example`
- Database migration commands
- Development seed commands
- Local setup instructions
- Mobile emulator instructions
- Physical device testing instructions
- Production build instructions
- Deployment instructions
- Backup and restore commands
- CI/CD workflows

Use environment separation:

- Development
- Testing
- Staging
- Production

Never commit actual credentials or real merchant payment information.

Use clearly marked demonstration merchant configuration in development.

Production payment functionality must remain disabled until an authorized administrator configures and verifies the real merchant account.

---

## 29. Implementation phases

### Phase 1 — Foundation

- Repository setup
- System architecture
- Database schema
- Docker environment
- FastAPI foundation
- Mobile application foundation
- Web portal foundation
- Authentication
- RBAC
- Shared design system

### Phase 2 — Event ecosystem

- Organization management
- Club profiles
- Event creation
- Event approval
- Event discovery
- Event details
- Search and filters
- Ticket categories

### Phase 3 — Free ticketing

- Booking engine
- Inventory management
- Free registrations
- Digital tickets
- My Tickets
- Booking history

### Phase 4 — Manual paid ticketing

- Central merchant configuration
- Payment checkout
- Inventory reservations
- UTR submission
- Screenshot upload
- Finance verification dashboard
- Payment approval and rejection
- Ticket issuance
- Reconciliation
- Refund workflows

### Phase 5 — Event operations

- QR scanning
- Check-in validation
- Volunteer permissions
- Attendance tracking
- Attendee exports

### Phase 6 — Instincts and festival management

- Festival landing pages
- Multi-day schedules
- Festival passes
- Combo passes
- Access entitlements
- Team registrations
- Multiple checkpoints
- Festival analytics

### Phase 7 — Production readiness

- Notifications
- Analytics
- Security hardening
- Automated testing
- Load testing
- Accessibility review
- Mobile UI refinement
- CI/CD
- Deployment documentation

Complete and test each phase before declaring it finished.

---

## 30. Final acceptance criteria

The application is considered complete only when:

- Students can register and log in.
- Clubs can create and manage events.
- Authorized administrators can approve events.
- Published events appear in the student application.
- Students can register for free events and receive tickets immediately.
- Students can book paid events using the centralized merchant QR.
- Students can submit UTR and payment screenshots.
- Authorized finance or tech personnel can verify actual merchant transactions.
- Paid tickets are issued only after successful manual approval.
- Duplicate payment approvals and duplicate UTR usage are prevented.
- Event inventory cannot be oversold.
- Students can access and download digital tickets.
- Volunteers can securely scan and validate tickets.
- Duplicate check-ins are prevented.
- Instincts can be managed as a multi-event festival.
- Festival passes support configurable access entitlements.
- Clubs can access their own event reports.
- Finance can reconcile centralized collections.
- Administrators can manage platform-wide operations.
- Security and authorization tests pass.
- The project runs locally using documented setup instructions.
- Deployment instructions are complete.
- No critical production flow depends on fake data or placeholder logic.

---

## 31. Final deliverables

Deliver:

1. Complete React Native mobile application.
2. Complete responsive web administration portal.
3. Production-oriented FastAPI backend.
4. PostgreSQL schema and migrations.
5. Secure authentication and authorization.
6. Organization and club management.
7. Event discovery and management.
8. Free and paid booking system.
9. Centralized manual payment verification system.
10. Digital QR ticketing system.
11. Check-in and attendance management.
12. Instincts and generic festival management.
13. Finance and administrative dashboards.
14. Automated test suite.
15. Docker development environment.
16. CI/CD configurations.
17. API documentation.
18. Architecture and database documentation.
19. Deployment and operations documentation.
20. Final implementation walkthrough with screenshots and actual test results.

Begin by inspecting the workspace, creating the architecture and implementation artifacts, and then proceed with Phase 1.

Build this as a real consumer-facing product for SSN Lakshya, not as a college mini-project.
