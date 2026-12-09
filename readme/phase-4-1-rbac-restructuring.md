# Phase 4.1 — 4-Role RBAC Consolidation & Club Member Management

## Status: Verified

## Summary
Consolidated the platform RBAC model to the four official business-facing roles (`SUPER_ADMIN`, `ADMIN`, `CLUB_MEMBER`, `STUDENT`), added revocation metadata, and implemented scoped Club Member management, single-use expiring invitations, and event-level staff scanner assignments.

## Modules & Files Implemented/Modified
- **Models & Migration**:
  - `services/api/app/core/rbac_constants.py`: Enforced 4 official roles (`SUPER_ADMIN`, `ADMIN`, `CLUB_MEMBER`, `STUDENT`) and `LEGACY_ROLE_MAPPING`.
  - `services/api/app/models/identity.py`: Added `revoked_at`, `revoked_by` on `user_role_assignments`.
  - `services/api/app/models/organization.py`: Added `EventStaffAssignment`, `ClubMemberInvitation`, and revocation fields on `OrganizationMember`.
  - Alembic migration `services/api/alembic/versions/4cb35648e65b_milestone_1_4role_rbac_and_club_members.py` (non-destructively migrated legacy roles and preserved all users/scopes/bookings).
- **Services & APIs**:
  - `services/api/app/services/rbac_service.py`: Added `user_can_scan_event`, `revoke_role_assignment_record`, and canonical mapping.
  - `services/api/app/services/member_service.py`: Member listing, direct add, single-use invitation tokens, invitation acceptance, revocation (preserving `STUDENT` account), and event staff assignment.
  - `services/api/app/api/v1/organizations.py` & `events.py`: `/organizations/{org_id}/members`, `/organizations/invitations/accept`, `/events/{event_id}/staff`.
  - `services/api/app/scripts/seed_dev.py`: Multi-role Student+ClubMember and multi-club dev fixtures.

## Tests Executed
- `services/api/.venv/Scripts/pytest.exe -v`: **9 passed** (including `tests/test_milestone1_rbac_members.py` and full Phase 1–4 regression).
