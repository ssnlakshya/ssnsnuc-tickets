# API Documentation — SSN SNUC Tickets

**Base URL:** `/api/v1`  
**Interactive OpenAPI Docs:** `/docs` (Swagger UI), `/redoc` (ReDoc), `/openapi.json`  
**Auth Scheme:** `Authorization: Bearer <access_token>` (JWT)  
**Money Unit:** Integer paise (`*_paise`) across all request and response payloads.

---

## 1. Domain Route Groups

| Prefix | Domain | Key Capabilities |
| --- | --- | --- |
| `/health` | Operations | `/health/live`, `/health/ready` (checks PostgreSQL, Redis, MinIO) |
| `/api/v1/auth` | Identity & Auth | Register, verify OTP, resend OTP, login, refresh rotation, logout, logout-all, forgot/reset password, `/me` |
| `/api/v1/users` | Profiles & Admin Users | Profile update, saved events, admin user listing, suspension, role assignment |
| `/api/v1/organizations` | Clubs & Orgs | Public club pages, club admin/coordinator management, org verification |
| `/api/v1/events` | Events & Discovery | Explore sections, paginated search/filters, event details, CRUD, approval workflow, media/FAQs/forms |
| `/api/v1/festivals` | Festivals & Instincts | Festival landing, days, passes, combo entitlements, checkpoints, analytics |
| `/api/v1/tickets` | Ticket Categories & Inventory | Category CRUD, live inventory breakdown |
| `/api/v1/bookings` | Booking Engine | Free booking, paid booking initiation, waitlist, booking history, cancellation, team details |
| `/api/v1/payments` | Centralized UPI | Merchant config (public summary + re-auth admin update), attempt initiation, callback capture, retry |
| `/api/v1/finance` | Finance & CSV Reconciliation | CSV preview/confirm, batch history, merchant transactions, candidate matches, review lock, approve/reject, refunds, reports |
| `/api/v1/passes` | Digital Tickets | My tickets, ticket detail, PDF download, QR payload |
| `/api/v1/checkin` | Event Operations | Assigned events/checkpoints, QR validate & check-in, manual ref lookup, live attendance stats |
| `/api/v1/notifications` | Notifications | In-app notification inbox, mark read |
| `/api/v1/analytics` | Analytics & Exports | Super Admin, Club, Festival dashboards; authorized CSV exports |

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

## 3. Idempotency & Concurrency Headers
- `Idempotency-Key`: Supported on booking creation (`POST /api/v1/bookings/free`, `POST /api/v1/bookings/paid`) and payment approvals.
- `X-Reauth-Password`: Required when modifying centralized `merchant_configurations`.
