# API Documentation — SSN SNUC Tickets

**Base URL:** `/api/v1`  
**Interactive OpenAPI Docs:** `/docs` (Swagger UI), `/redoc` (ReDoc), `/openapi.json`  
**Auth Scheme:** Unified HttpOnly session cookies (`ssnsnuc_access_token`, `ssnsnuc_refresh_token` + `X-CSRF-Token` double-submit header on cookie-authenticated mutations) and `Authorization: Bearer <access_token>` (JWT).  
**Money Unit:** Integer paise (`*_paise`) across all request and response payloads.

---

## 1. Domain Route Groups

| Prefix | Domain | Key Capabilities |
| --- | --- | --- |
| `/health` | Operations | `/health/live`, `/health/ready` (checks PostgreSQL, Redis, MinIO) |
| `/api/v1/auth` | Identity & Auth | 3-step Gmail OTP registration (`/register/request-otp`, `/register/verify-otp`, `/register/complete`, `/register/resend-otp`), unified email/username `/login`, `/refresh`, `/logout`, `/logout-all`, `/forgot-password`, `/reset-password`, `/change-password`, `/google`, `/google/callback`, `/google/link`, enriched `/me` |
| `/api/v1/users` | Profiles & Saved | Profile view/update, saved events |
| `/api/v1/admin` | Platform Governance | User list, role assignment/revocation, user suspension, institutional email domains, audit logs, policies, feature flags |
| `/api/v1/super-admin` | Club Provisioning | Create clubs (`POST /super-admin/clubs`), list clubs + admin accounts (`GET /super-admin/clubs`), provision Club Admin accounts (`POST /super-admin/clubs/{id}/accounts`), update/deactivate (`PATCH`), reset access & revoke sessions (`POST .../reset-access`), revoke user sessions |
| `/api/v1/organizations` | Clubs & Members | Public club pages, organization-scoped member list/add/invite/revoke (`GET/POST/DELETE /organizations/{id}/members`), invitation acceptance |
| `/api/v1/events` | Events & Discovery | Explore sections, paginated search/filters, event details, CRUD, approval workflow, event staff assignment (`GET/POST/DELETE /events/{id}/staff`), save/unsave |
| `/api/v1/operations` | Club Operations & Check-In | Assigned events (`/operations/assigned-events`), live summary (`/operations/events/{id}/summary`), atomic QR & manual check-in (`/operations/events/{id}/check-in`), my scan activity, audited check-in reversal, CSV export |
| `/api/v1/bookings` | Booking Engine | Free booking, paid booking initiation, waitlist, booking history, cancellation, team details |
| `/api/v1/payments` | Centralized UPI | Merchant config (public summary + re-auth admin update), attempt initiation, defensive callback capture, retry |
| `/api/v1/finance` | Finance & CSV Reconciliation | CSV preview/confirm, merchant transactions, verification queue, explicit approve/reject, refunds, summary |
| `/api/v1/passes` | Digital Tickets | My tickets, ticket detail, PDF download |
| `/api/v1/notifications` | Notifications | In-app notification inbox, mark read |

---

## 2. Standard Response & Error Conventions

All error responses return a structured JSON envelope:
```json
{
  "error": {
    "code": "INVENTORY_EXHAUSTED",
    "message": "Selected ticket category does not have enough available seats.",
    "details": {}
  }
}
```
Paginated endpoints return:
```json
{
  "items": [],
  "total": 0,
  "page": 1,
  "page_size": 20,
  "total_pages": 0
}
```

---

## 3. Idempotency, CSRF & Concurrency Headers
- `X-CSRF-Token`: Required on state-changing requests (`POST`, `PUT`, `PATCH`, `DELETE`) when authenticated via HttpOnly cookies (must match the `ssnsnuc_csrf_token` cookie).
- `Idempotency-Key`: Supported on booking creation (`POST /api/v1/bookings/free`, `POST /api/v1/bookings/paid`) and check-in requests.
- `X-Reauth-Password`: Required when modifying centralized `merchant_configurations`.
