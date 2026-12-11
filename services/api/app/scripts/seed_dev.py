import asyncio
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import qrcode
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session_factory
from app.core.rbac_constants import (
    OFFICIAL_ROLES,
    ROLE_ADMIN,
    ROLE_CLUB_MEMBER,
    ROLE_PERMISSIONS_MAP,
    ROLE_STUDENT,
    ROLE_SUPER_ADMIN,
)
from app.core.security import hash_password
from app.models.event import (
    Event,
    EventCategory,
    EventCheckpoint,
    EventFaq,
    EventRegistrationForm,
    RegistrationFormField,
    TicketEntitlement,
    TicketInventory,
    TicketType,
    Venue,
)
from app.models.festival import Festival, FestivalDay
from app.models.identity import (
    InstitutionalEmailDomain,
    Permission,
    Role,
    RolePermission,
    User,
    UserProfile,
)
from app.models.operations import FeatureFlag, SystemPolicy
from app.models.organization import EventStaffAssignment, Organization, OrganizationMember, OrganizationSetting
from app.services.rbac_service import assign_role_to_user


def _ensure_event_qr_image(slug: str, upi_id: str, payee_name: str) -> str:
    rel_key = f"ssnsnuc-public/event-qr/{slug}.png"
    target = Path("uploads_local") / rel_key
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        uri = f"upi://pay?pa={upi_id}&pn={payee_name}&cu=INR"
        img = qrcode.make(uri)
        img.save(target)
    return f"/static/uploads/{rel_key}"


async def seed_rbac_and_policies(db: AsyncSession) -> None:
    all_perm_codes = sorted({code for codes in ROLE_PERMISSIONS_MAP.values() for code in codes})
    perm_by_code: dict[str, Permission] = {}
    for code in all_perm_codes:
        existing = (await db.execute(select(Permission).where(Permission.code == code))).scalar_one_or_none()
        if not existing:
            existing = Permission(code=code, description=f"Permission: {code}")
            db.add(existing)
            await db.flush()
        perm_by_code[code] = existing

    for role_name, desc in OFFICIAL_ROLES.items():
        role = (await db.execute(select(Role).where(Role.name == role_name))).scalar_one_or_none()
        if not role:
            role = Role(name=role_name, description=desc, is_system=True)
            db.add(role)
            await db.flush()

        for code in ROLE_PERMISSIONS_MAP[role_name]:
            perm = perm_by_code[code]
            rp = (
                await db.execute(
                    select(RolePermission).where(
                        RolePermission.role_id == role.id,
                        RolePermission.permission_id == perm.id,
                    )
                )
            ).scalar_one_or_none()
            if not rp:
                db.add(RolePermission(role_id=role.id, permission_id=perm.id))

    for domain, inst in [("ssn.edu.in", "SSN"), ("snuchennai.edu.in", "SNUC")]:
        existing_dom = (
            await db.execute(select(InstitutionalEmailDomain).where(InstitutionalEmailDomain.domain == domain))
        ).scalar_one_or_none()
        if not existing_dom:
            db.add(InstitutionalEmailDomain(domain=domain, institution=inst, is_active=True))

    default_policies = {
        "unpaid_reservation_minutes": ({"minutes": 15}, "Minutes to hold unpaid paid-ticket inventory"),
        "verification_overdue_hours": ({"hours": 24}, "Hours before pending finance verification is flagged overdue"),
    }
    for key, (val, desc) in default_policies.items():
        if not (await db.execute(select(SystemPolicy).where(SystemPolicy.key == key))).scalar_one_or_none():
            db.add(SystemPolicy(key=key, value_json=val, description=desc))

    default_flags = {
        "external_attendees_enabled": (True, "Allow events configured for external participants"),
        "waitlist_enabled": (True, "Enable event waitlists when tickets sell out"),
    }
    for key, (enabled, desc) in default_flags.items():
        if not (await db.execute(select(FeatureFlag).where(FeatureFlag.key == key))).scalar_one_or_none():
            db.add(FeatureFlag(key=key, is_enabled=enabled, description=desc))

    await db.flush()


async def seed_dev_users(db: AsyncSession) -> dict[str, User]:
    dev_accounts = [
        ("superadmin@ssn.edu.in", "LakshyaAdmin@2026!", "SSN Lakshya Super Admin", "SSN", [ROLE_SUPER_ADMIN, ROLE_STUDENT]),
        ("finance@ssn.edu.in", "FinanceTeam@2026!", "Lakshya Finance Lead (Super Admin)", "SSN", [ROLE_SUPER_ADMIN]),
        ("tech@ssn.edu.in", "LakshyaTech@2026!", "Lakshya Tech Lead (Super Admin)", "SSN", [ROLE_SUPER_ADMIN]),
        ("clubadmin@ssn.edu.in", "ClubAdmin@2026!", "ACM Club Head", "SSN", [ROLE_STUDENT]),
        ("snucclub@snuchennai.edu.in", "ClubAdmin@2026!", "SNUC Coding Club Head", "SNUC", [ROLE_STUDENT]),
        ("festival@ssn.edu.in", "FestivalAdmin@2026!", "Instincts Governance Lead", "SSN", [ROLE_SUPER_ADMIN, ROLE_STUDENT]),
        ("volunteer@snuchennai.edu.in", "Volunteer@2026!", "Rohan Check-in Member", "SNUC", [ROLE_STUDENT]),
        ("multimember@ssn.edu.in", "Member@2026!", "Ananya Multi-Club Member", "SSN", [ROLE_STUDENT]),
        ("student@ssn.edu.in", "Student@2026!", "Aarav Krishnan", "SSN", [ROLE_STUDENT]),
        ("snucstudent@snuchennai.edu.in", "Student@2026!", "Diya Menon", "SNUC", [ROLE_STUDENT]),
    ]
    users_by_email: dict[str, User] = {}
    for email, raw_pwd, full_name, inst, roles in dev_accounts:
        user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if not user:
            user = User(
                email=email,
                password_hash=hash_password(raw_pwd),
                is_email_verified=True,
                is_institutionally_verified=email.endswith(("@ssn.edu.in", "@snuchennai.edu.in")),
                is_active=True,
                is_suspended=False,
            )
            db.add(user)
            await db.flush()
            db.add(
                UserProfile(
                    user_id=user.id,
                    full_name=full_name,
                    institution=inst,
                    department="CSE",
                    year_of_study="3",
                )
            )
            await db.flush()
        for role_name in roles:
            await assign_role_to_user(db, user_id=user.id, role_name=role_name, assigned_by=None)
        users_by_email[email] = user
    return users_by_email


async def seed_dev_ecosystem(db: AsyncSession, users_by_email: dict[str, User]) -> None:
    if (await db.execute(select(Organization).where(Organization.slug == "ssn-acm"))).scalar_one_or_none():
        # Ensure existing seeded paid events also have event-specific Payment QR codes
        for slug, upi_id, label in [
            ("instincts-pro-night-resonance", "ssnmusic.instincts@sbi", "SSN Music Club"),
            ("system-design-bootcamp", "ssnacm.workshops@sbi", "SSN ACM Chapter"),
        ]:
            existing_ev = (await db.execute(select(Event).where(Event.slug == slug))).scalar_one_or_none()
            if existing_ev and not existing_ev.payment_qr_url:
                existing_ev.payment_qr_url = _ensure_event_qr_image(slug, upi_id, label)
                existing_ev.payment_upi_id = existing_ev.payment_upi_id or upi_id
                existing_ev.payment_instructions = (
                    existing_ev.payment_instructions
                    or "Scan the event's UPI QR code using any UPI app, pay the exact amount, and submit your 12-digit UTR."
                )
        return

    categories_data = [
        ("Technical", "technical", "cpu", 1),
        ("Cultural", "cultural", "music", 2),
        ("Workshops", "workshops", "wrench", 3),
        ("Competitions", "competitions", "trophy", 4),
        ("Sports", "sports", "activity", 5),
        ("Pro Shows", "pro-shows", "sparkles", 6),
    ]
    cats: dict[str, EventCategory] = {}
    for name, slug, icon, order in categories_data:
        c = EventCategory(name=name, slug=slug, icon=icon, sort_order=order)
        db.add(c)
        await db.flush()
        cats[slug] = c

    venues_data = [
        ("SSN Main Auditorium", "SSN", "Main Block", 1200),
        ("SSN Seminar Hall A", "SSN", "CSE Department", 180),
        ("SNUC Central Auditorium", "SNUC", "Academic Block 1", 600),
        ("SSN Clock Tower Lawn", "SSN", "Central Campus", 2500),
    ]
    venues: dict[str, Venue] = {}
    for name, inst, bldg, cap in venues_data:
        v = Venue(name=name, institution=inst, building=bldg, capacity=cap)
        db.add(v)
        await db.flush()
        venues[name] = v

    orgs_data = [
        ("SSN Lakshya", "ssn-lakshya", "COMMITTEE", "BOTH", "Official campus entrepreneurship & student life body managing SSN SNUC Tickets."),
        ("SSN ACM Student Chapter", "ssn-acm", "TECHNICAL_CLUB", "SSN", "Computing, systems, AI, and competitive programming community at SSN."),
        ("SNUC Coding & AI Club", "snuc-coding", "TECHNICAL_CLUB", "SNUC", "Building open-source software, hackathons, and ML research at SNUC."),
        ("SSN Music & Cultural Collective", "ssn-music", "CULTURAL_CLUB", "SSN", "Bands, classical fusion, stage arts, and Instincts headline nights."),
    ]
    orgs: dict[str, Organization] = {}
    for name, slug, otype, inst, desc in orgs_data:
        o = Organization(
            name=name,
            slug=slug,
            org_type=otype,
            institution=inst,
            description=desc,
            contact_email=f"{slug}@ssn.edu.in",
            verification_status="VERIFIED",
            is_active=True,
        )
        db.add(o)
        await db.flush()
        db.add(OrganizationSetting(organization_id=o.id, default_contact_email=o.contact_email))
        orgs[slug] = o

    # Assign scoped ADMIN (Club Head) roles so organization isolation is enforced
    club_admin = users_by_email["clubadmin@ssn.edu.in"]
    snuc_admin = users_by_email["snucclub@snuchennai.edu.in"]
    await assign_role_to_user(db, user_id=club_admin.id, role_name=ROLE_ADMIN, assigned_by=None, organization_id=orgs["ssn-acm"].id)
    db.add(OrganizationMember(organization_id=orgs["ssn-acm"].id, user_id=club_admin.id, role_title="Club Head"))

    await assign_role_to_user(db, user_id=snuc_admin.id, role_name=ROLE_ADMIN, assigned_by=None, organization_id=orgs["snuc-coding"].id)
    db.add(OrganizationMember(organization_id=orgs["snuc-coding"].id, user_id=snuc_admin.id, role_title="Club Head"))

    # Assign scoped CLUB_MEMBER roles (multi-role Student + Club Member across clubs)
    vol = users_by_email["volunteer@snuchennai.edu.in"]
    multi = users_by_email["multimember@ssn.edu.in"]
    await assign_role_to_user(db, user_id=vol.id, role_name=ROLE_CLUB_MEMBER, assigned_by=None, organization_id=orgs["snuc-coding"].id)
    db.add(OrganizationMember(organization_id=orgs["snuc-coding"].id, user_id=vol.id, role_title="Club Member"))

    await assign_role_to_user(db, user_id=multi.id, role_name=ROLE_CLUB_MEMBER, assigned_by=None, organization_id=orgs["ssn-acm"].id)
    db.add(OrganizationMember(organization_id=orgs["ssn-acm"].id, user_id=multi.id, role_title="Club Member"))
    await assign_role_to_user(db, user_id=multi.id, role_name=ROLE_CLUB_MEMBER, assigned_by=None, organization_id=orgs["ssn-music"].id)
    db.add(OrganizationMember(organization_id=orgs["ssn-music"].id, user_id=multi.id, role_title="Club Member"))

    # Instincts Festival
    now = datetime.now(timezone.utc)
    instincts = Festival(
        name="Instincts 2026",
        slug="instincts-2026",
        edition="2026",
        tagline="South India's iconic annual techno-cultural extravaganza",
        description="Three days of pro shows, hackathons, battle of bands, workshops, and campus energy across SSN & SNUC.",
        banner_url="https://images.unsplash.com/photo-1492684223066-81342ee5ff30?auto=format&fit=crop&w=1400&q=80",
        start_date=(now + timedelta(days=14)).date(),
        end_date=(now + timedelta(days=16)).date(),
        status="PUBLISHED",
        is_featured=True,
        created_by=users_by_email["festival@ssn.edu.in"].id,
    )
    db.add(instincts)
    await db.flush()

    day1 = FestivalDay(festival_id=instincts.id, day_number=1, title="Day 1 — Spark & Code", date=(now + timedelta(days=14)).date())
    day2 = FestivalDay(festival_id=instincts.id, day_number=2, title="Day 2 — Stage & Rhythm", date=(now + timedelta(days=15)).date())
    db.add_all([day1, day2])
    await db.flush()

    # Sample Events
    days_to_sat = (5 - now.weekday()) % 7
    weekend_dt = (now + timedelta(days=days_to_sat)).replace(hour=10, minute=0, second=0, microsecond=0)

    sample_events = [
        {
            "org": orgs["ssn-acm"],
            "cat": cats["technical"],
            "venue": venues["SSN Seminar Hall A"],
            "title": "Build with FastAPI & AI Agents",
            "slug": "build-with-fastapi-ai-agents",
            "short": "Hands-on backend engineering workshop with live API deployment.",
            "poster": "https://images.unsplash.com/photo-1517245386807-bb43f82c33c4?auto=format&fit=crop&w=900&q=80",
            "start": now + timedelta(hours=3),
            "end": now + timedelta(hours=6),
            "featured": True,
            "team": False,
            "tickets": [("Free Student Seat", 0, 120)],
        },
        {
            "org": orgs["ssn-music"],
            "cat": cats["cultural"],
            "venue": venues["SSN Clock Tower Lawn"],
            "title": "Instincts Pro Night: Resonance Live",
            "slug": "instincts-pro-night-resonance",
            "short": "Headline concert night under the stars at SSN Clock Tower Lawn.",
            "poster": "https://images.unsplash.com/photo-1470229722913-7c0e2dbbafd3?auto=format&fit=crop&w=900&q=80",
            "start": now + timedelta(days=15, hours=18),
            "end": now + timedelta(days=15, hours=22),
            "featured": True,
            "festival": instincts,
            "day": day2,
            "team": False,
            "payment_upi_id": "ssnmusic.instincts@sbi",
            "payment_qr_url": _ensure_event_qr_image("instincts-pro-night-resonance", "ssnmusic.instincts@sbi", "SSN Music Club"),
            "payment_instructions": "Scan the SSN Music Club QR code via GPay, PhonePe, or Paytm and submit your 12-digit UTR.",
            "tickets": [("Early Bird Pass", 29900, 300), ("VIP Front Stage", 59900, 80)],
        },
        {
            "org": orgs["snuc-coding"],
            "cat": cats["competitions"],
            "venue": venues["SNUC Central Auditorium"],
            "title": "SNUC HackSprint 24H",
            "slug": "snuc-hacksprint-24h",
            "short": "Inter-college 24-hour product & AI hackathon at SNUC.",
            "poster": "https://images.unsplash.com/photo-1504384308090-c894fdcc538d?auto=format&fit=crop&w=900&q=80",
            "start": weekend_dt,
            "end": weekend_dt + timedelta(hours=24),
            "featured": True,
            "team": True,
            "min_team": 2,
            "max_team": 4,
            "tickets": [("Team Registration (Free)", 0, 60)],
        },
        {
            "org": orgs["ssn-acm"],
            "cat": cats["workshops"],
            "venue": venues["SSN Main Auditorium"],
            "title": "Zero-to-One System Design Bootcamp",
            "slug": "system-design-bootcamp",
            "short": "Learn distributed locking, Postgres scaling & payments architecture.",
            "poster": "https://images.unsplash.com/photo-1540575467063-178a50c2df87?auto=format&fit=crop&w=900&q=80",
            "start": now + timedelta(days=5, hours=14),
            "end": now + timedelta(days=5, hours=17),
            "featured": False,
            "team": False,
            "payment_upi_id": "ssnacm.workshops@sbi",
            "payment_qr_url": _ensure_event_qr_image("system-design-bootcamp", "ssnacm.workshops@sbi", "SSN ACM Chapter"),
            "payment_instructions": "Pay using the SSN ACM Chapter event QR and enter your 12-digit UTR for verification.",
            "tickets": [("Workshop Pass", 14900, 150)],
        },
    ]

    for item in sample_events:
        ev = Event(
            organization_id=item["org"].id,
            festival_id=item.get("festival").id if item.get("festival") else None,
            festival_day_id=item.get("day").id if item.get("day") else None,
            category_id=item["cat"].id,
            venue_id=item["venue"].id,
            title=item["title"],
            slug=item["slug"],
            short_description=item["short"],
            description=f"{item['short']} Organized by {item['org'].name}. Bring your college ID card along with your digital QR pass.",
            highlights=["Verified campus entry via QR", "Certificate of participation", "SSN & SNUC eligible"],
            rules="Carry your valid institutional ID card and digital QR pass. Gates open 30 minutes prior.",
            eligibility_policy="SSN_SNUC",
            refund_policy="Tickets cancelled 48 hours prior are eligible for manual Finance refund review.",
            contact_email=item["org"].contact_email,
            poster_url=item["poster"],
            banner_url=item["poster"],
            payment_qr_url=item.get("payment_qr_url"),
            payment_upi_id=item.get("payment_upi_id"),
            payment_instructions=item.get("payment_instructions"),
            start_at=item["start"],
            end_at=item["end"],
            reg_open_at=now - timedelta(days=2),
            reg_close_at=item["start"] + timedelta(hours=1),
            is_team_event=item["team"],
            min_team_size=item.get("min_team", 1),
            max_team_size=item.get("max_team", 1),
            is_featured=item["featured"],
            is_waitlist_enabled=True,
            visibility="PUBLIC",
            status="PUBLISHED",
            published_at=now,
            created_by=users_by_email["superadmin@ssn.edu.in"].id,
        )
        db.add(ev)
        await db.flush()
        cp = EventCheckpoint(event_id=ev.id, festival_id=ev.festival_id, name="Main Entry Gate")
        db.add(cp)
        await db.flush()
        if item["slug"] == "snuc-hacksprint-24h":
            db.add(
                EventStaffAssignment(
                    organization_id=ev.organization_id,
                    event_id=ev.id,
                    user_id=users_by_email["volunteer@snuchennai.edu.in"].id,
                    can_scan=True,
                    assigned_by=users_by_email["snucclub@snuchennai.edu.in"].id,
                )
            )
        if item["slug"] in {"build-with-fastapi-ai-agents", "instincts-pro-night-resonance"}:
            db.add(
                EventStaffAssignment(
                    organization_id=ev.organization_id,
                    event_id=ev.id,
                    user_id=users_by_email["multimember@ssn.edu.in"].id,
                    can_scan=True,
                    assigned_by=users_by_email["superadmin@ssn.edu.in"].id,
                )
            )
        db.add(EventFaq(event_id=ev.id, question="Do I need a printed ticket?", answer="No! Present your digital QR ticket on Student Web or Mobile app."))

        form = EventRegistrationForm(event_id=ev.id, version=1, is_active=True)
        db.add(form)
        await db.flush()
        db.add(RegistrationFormField(form_id=form.id, field_key="tshirt_size", label="T-Shirt Size (optional)", field_type="DROPDOWN", is_required=False, options_json=["S", "M", "L", "XL"]))

        for idx, (tname, price, cap) in enumerate(item["tickets"]):
            tt = TicketType(
                event_id=ev.id,
                name=tname,
                price_paise=price,
                total_capacity=cap,
                min_per_booking=1,
                max_per_booking=4,
                is_team_ticket=item["team"],
                pricing_mode="PER_TEAM" if item["team"] else "PER_TICKET",
                sort_order=idx,
            )
            db.add(tt)
            await db.flush()
            db.add(TicketInventory(ticket_type_id=tt.id, total_capacity=cap, available_count=cap))
            db.add(TicketEntitlement(ticket_type_id=tt.id, event_id=ev.id, checkpoint_id=cp.id, max_checkins=1))


async def run_seed() -> None:
    from app.core.config import get_settings
    if get_settings().ENVIRONMENT == "production":
        raise RuntimeError("seed_dev cannot be executed in production environment.")
    factory = get_session_factory()
    async with factory() as db:
        await seed_rbac_and_policies(db)
        users_by_email = await seed_dev_users(db)
        await seed_dev_ecosystem(db, users_by_email)
        await db.commit()
    print("Development seed completed successfully.")


if __name__ == "__main__":
    asyncio.run(run_seed())
