# Phase-by-Phase Documentation Index — SSN SNUC Tickets

Each development phase has its own dedicated README file inside `readme/` documenting implemented modules, database changes, APIs, tests executed, and exact Git commands to commit and push that phase.

| Phase | Document | Status |
| --- | --- | --- |
| **Phase 0 — Architecture & Planning** | [phase-0-architecture-and-planning.md](phase-0-architecture-and-planning.md) | Completed |
| **Phase 1 — Foundation** | [phase-1-foundation.md](phase-1-foundation.md) | Completed |
| **Phase 2 — Event Ecosystem** | [phase-2-event-ecosystem.md](phase-2-event-ecosystem.md) | Completed |
| **Phase 3 — Free Ticketing** | [phase-3-free-ticketing.md](phase-3-free-ticketing.md) | Completed |
| **Phase 4 — Centralized UPI & CSV Reconciliation** | [phase-4-upi-and-csv-reconciliation.md](phase-4-upi-and-csv-reconciliation.md) | Completed |
| **Phase 5 — Event Operations & QR Check-in** | `phase-5-event-operations.md` | Pending |
| **Phase 6 — Instincts & Festival Management** | `phase-6-instincts-and-festivals.md` | Pending |
| **Phase 7 — Production Readiness & Verification** | `phase-7-production-readiness.md` | Pending |

---

## Standard Git Commit & Push Workflow (Applicable Per Phase)

Run from the repository root (`D:\ssnsnuctickets`) after verifying tests for a phase:

```powershell
git status
git add -A
git commit -m "feat(phase-<N>): <phase summary>"
git push origin dev-sathiya
```
