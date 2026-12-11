# AGENTS.md — Engineering Guidelines for SSN SNUC Tickets

1. **Repository Authority**: `services/api` (FastAPI) is the sole source of truth for pricing (integer paise), inventory locking, RBAC, payment lifecycle, CSV reconciliation, and QR verification. Never duplicate business logic in `apps/student-web`, `apps/admin-web`, or `apps/mobile`.
2. **Monetary Rule**: Always use integer paise (`*_paise`) in backend models, schemas, and API payloads. Format to INR (`₹`) only at UI display boundaries. Never use `float`.
3. **Payment Security Rule**: Never allow client UPI callbacks, status flags, student UTR submissions, or ambiguous/duplicate CSV matches to confirm a paid booking. A paid booking may only be marked `CONFIRMED` and mint QR tickets when backed by a unique `CREDIT` `merchant_transaction` verified either through explicit Super Admin Finance approval or automatic exact normalized-UTR + exact integer-paise amount matching during an authorized Admin's or Super Admin's bank statement CSV upload.
4. **Database Integrity**: Keep `ticket_inventory` transitions inside `SELECT ... FOR UPDATE` transactions. Preserve all partial unique indexes on `payment_verifications` and `merchant_transactions`.
5. **OpenAPI Sync**: After modifying FastAPI schemas or routes, regenerate TypeScript types in `packages/shared-types`.
6. **Testing & Honesty**: Never report a phase or test as passing unless actually executed and observed passing after the latest edit.
7. **Documentation**: Update `PROGRESS.md` at the completion of each phase with implemented modules, DB migrations, APIs, tests run, results, and known limitations.
