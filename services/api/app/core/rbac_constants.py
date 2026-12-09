ROLE_SUPER_ADMIN = "SUPER_ADMIN"
ROLE_ADMIN = "ADMIN"
ROLE_CLUB_MEMBER = "CLUB_MEMBER"
ROLE_STUDENT = "STUDENT"

OFFICIAL_ROLES = {
    ROLE_SUPER_ADMIN: "Platform governance, centralized UPI merchant config, bank CSV reconciliation, payment approvals, refunds, event approvals, and festivals",
    ROLE_ADMIN: "Organization-scoped Club Head managing club profile, events, ticket tiers, registrations, Club Members, and event operations",
    ROLE_CLUB_MEMBER: "Event-scoped operational member authorized for QR ticket scanning and limited attendance views",
    ROLE_STUDENT: "Default consumer attendee account for event discovery, bookings, digital passes, and profile management",
}

# Safe mapping from legacy 8-role names to the 4 official business-facing roles
LEGACY_ROLE_MAPPING = {
    "SUPER_ADMIN": ROLE_SUPER_ADMIN,
    "FINANCE_TEAM": ROLE_SUPER_ADMIN,
    "LAKSHYA_TECH": ROLE_SUPER_ADMIN,
    "FESTIVAL_ADMIN": ROLE_SUPER_ADMIN,
    "ADMIN": ROLE_ADMIN,
    "CLUB_ADMIN": ROLE_ADMIN,
    "EVENT_COORDINATOR": ROLE_ADMIN,
    "CLUB_MEMBER": ROLE_CLUB_MEMBER,
    "CHECKIN_VOLUNTEER": ROLE_CLUB_MEMBER,
    "STUDENT": ROLE_STUDENT,
}

# Backwards-compatible aliases if referenced by internal helpers
ALL_ROLES = OFFICIAL_ROLES

ROLE_PERMISSIONS_MAP = {
    ROLE_STUDENT: [
        "event:discover",
        "booking:create",
        "booking:view_own",
        "ticket:view_own",
    ],
    ROLE_CLUB_MEMBER: [
        "event:discover",
        "ticket:checkin",
        "checkin:stats",
    ],
    ROLE_ADMIN: [
        "org:manage",
        "member:manage",
        "event:create",
        "event:edit",
        "event:submit",
        "ticket:manage",
        "staff:assign",
        "attendee:view",
        "ticket:checkin",
        "checkin:stats",
        "checkin:correct",
        "analytics:view_org",
        "export:attendees",
        "finance:view_org_summary",
    ],
    ROLE_SUPER_ADMIN: [
        "org:manage",
        "org:approve",
        "member:manage",
        "event:create",
        "event:edit",
        "event:submit",
        "event:approve",
        "festival:manage",
        "ticket:manage",
        "staff:assign",
        "attendee:view",
        "ticket:checkin",
        "checkin:stats",
        "checkin:correct",
        "payment:view_queue",
        "payment:csv_import",
        "payment:reconcile",
        "payment:verify",
        "refund:process",
        "merchant:configure",
        "user:manage",
        "role:assign",
        "policy:manage",
        "feature_flag:manage",
        "system:health",
        "audit:view",
        "analytics:view_system",
        "analytics:view_org",
        "analytics:view_festival",
        "analytics:view_finance",
        "export:attendees",
        "export:finance",
    ],
}
