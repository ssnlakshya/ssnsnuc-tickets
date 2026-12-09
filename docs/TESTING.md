# Testing Strategy & Verification Matrix — SSN SNUC Tickets

## 1. Test Layers
1. **Backend Unit & Integration Tests (`services/api/tests/`)**: Pytest + `httpx.AsyncClient` against PostgreSQL (testing real row locks, `CHECK` constraints, partial unique indexes, and transactions).
2. **Payment & Reconciliation Adversarial Suite**: Explicitly covers all 27 required scenarios in Master Prompt Section 26.
3. **Web Frontend Checks**: TypeScript `tsc --noEmit`, ESLint, Next.js production build, and live browser E2E verification (Student Web responsive desktop/mobile + Admin/Finance Portal).
4. **Mobile App Checks**: TypeScript strict `tsc --noEmit`, Jest unit/navigation tests, and Expo bundle/emulator checks.

---

## 2. Running Tests

```bash
# Backend Pytest
cd services/api
pytest -v

# Typecheck & lint across JS/TS workspaces
npm run typecheck
npm run build:web
```

---

## 3. Acceptance Coverage Checklist (Section 26)
- [ ] Auth: Register, OTP verify, login, invalid credentials, token rotation & reuse revocation, logout, RBAC enforcement.
- [ ] Events: Create, submit approval, approve/reject, publish, search/filter, org isolation.
- [ ] Bookings: Free booking, paid reservation, 15m expiry, concurrent overselling prevention, cancellation.
- [ ] Payments (27 scenarios): UPI intent, callback with UTR, callback partial status, callback no UTR, cancel, failure, duplicate callback, malformed payload, delayed callback, late post-expiry callback, CSV upload, invalid CSV, missing columns, duplicate CSV, duplicate bank txn, exact UTR match, amount mismatch, ambiguous same-amount, missing txn ref, unmatched txn, manual match, rejection, approval, duplicate approval, single bank txn for two bookings prevention, late payment handling, refund workflow.
- [ ] Tickets & Check-in: Mint only after approval, idempotent minting, QR validation, invalid QR, duplicate check-in, concurrent check-in, festival entitlements.
- [ ] Frontends: Student web responsiveness, mobile nav, checkout, pending states, My Tickets, Finance CSV workbench, Admin permissions.
