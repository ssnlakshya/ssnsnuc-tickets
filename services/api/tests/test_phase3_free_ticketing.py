from uuid import UUID
import asyncio
from datetime import datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.security import hash_password
from app.core.rbac_constants import ROLE_STUDENT
from app.models.event import TicketInventory
from app.models.identity import User, UserProfile
from app.scripts.seed_dev import seed_dev_ecosystem
from app.services.rbac_service import assign_role_to_user
from app.services.ticket_service import mint_tickets_for_confirmed_booking
from app.models.ticketing import Booking


async def _login(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_free_booking_qr_pdf_idempotency_and_cancellation(client: AsyncClient, db_session):
    users = list((await db_session.execute(select(User))).scalars().all())
    await seed_dev_ecosystem(db_session, {u.email: u for u in users})
    await db_session.commit()

    student_token = await _login(client, "student@ssn.edu.in", "Student@2026!")
    snuc_token = await _login(client, "snucstudent@snuchennai.edu.in", "Student@2026!")

    # Get free event detail
    detail = (await client.get("/api/v1/events/build-with-fastapi-ai-agents")).json()
    event_id = detail["id"]
    free_tt = detail["ticket_types"][0]
    initial_avail = free_tt["available_count"]

    # 1. Free booking succeeds atomically with Idempotency-Key
    booking_resp = await client.post(
        "/api/v1/bookings/free",
        headers={"Authorization": f"Bearer {student_token}", "Idempotency-Key": "idem-free-001"},
        json={
            "event_id": event_id,
            "items": [{"ticket_type_id": free_tt["id"], "quantity": 1}],
            "form_responses": {"tshirt_size": "L"},
        },
    )
    assert booking_resp.status_code == 201
    booking = booking_resp.json()
    assert booking["status"] == "CONFIRMED"
    assert booking["total_amount_paise"] == 0
    assert len(booking["tickets"]) == 1

    ticket = booking["tickets"][0]
    assert ticket["status"] == "ACTIVE"
    assert ticket["qr_token"]
    # Opaque QR token must not leak email or booking ID
    assert "student@ssn.edu.in" not in ticket["qr_token"]
    assert booking["id"] not in ticket["qr_token"]

    # 2. Idempotency replay returns same booking without decrementing inventory again
    replay = await client.post(
        "/api/v1/bookings/free",
        headers={"Authorization": f"Bearer {student_token}", "Idempotency-Key": "idem-free-001"},
        json={
            "event_id": event_id,
            "items": [{"ticket_type_id": free_tt["id"], "quantity": 1}],
        },
    )
    assert replay.status_code == 201
    assert replay.json()["id"] == booking["id"]

    # 3. Duplicate registration on same event blocked
    dup = await client.post(
        "/api/v1/bookings/free",
        headers={"Authorization": f"Bearer {student_token}", "Idempotency-Key": "idem-free-002"},
        json={
            "event_id": event_id,
            "items": [{"ticket_type_id": free_tt["id"], "quantity": 1}],
        },
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "DUPLICATE_REGISTRATION"

    # 4. Idempotent ticket minting check at service layer
    b_obj = (await db_session.execute(select(Booking).where(Booking.id == UUID(booking["id"])))).scalar_one()
    await db_session.refresh(b_obj, ["items"])
    minted_again = await mint_tickets_for_confirmed_booking(db_session, b_obj)
    assert len(minted_again) == 1

    # 5. Owner can view My Passes and download PDF; another student cannot
    my_passes = await client.get("/api/v1/passes/my", headers={"Authorization": f"Bearer {student_token}"})
    assert my_passes.status_code == 200
    assert len(my_passes.json()) == 1

    pdf_resp = await client.get(
        f"/api/v1/passes/{ticket['id']}/pdf",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")

    other_access = await client.get(
        f"/api/v1/passes/{ticket['id']}",
        headers={"Authorization": f"Bearer {snuc_token}"},
    )
    assert other_access.status_code == 403

    # 6. Paid ticket rejected on /bookings/free
    paid_detail = (await client.get("/api/v1/events/system-design-bootcamp")).json()
    paid_tt = paid_detail["ticket_types"][0]
    paid_reject = await client.post(
        "/api/v1/bookings/free",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"event_id": paid_detail["id"], "items": [{"ticket_type_id": paid_tt["id"], "quantity": 1}]},
    )
    assert paid_reject.status_code == 400
    assert paid_reject.json()["error"]["code"] == "PAID_TICKET_REQUIRES_PAYMENT_FLOW"

    # 7. Cancel booking releases inventory and revokes ticket
    cancelled = await client.post(
        f"/api/v1/bookings/{booking['id']}/cancel",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"reason": "Schedule conflict"},
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"
    assert cancelled.json()["tickets"][0]["status"] == "CANCELLED"

    after_detail = (await client.get("/api/v1/events/build-with-fastapi-ai-agents")).json()
    assert after_detail["ticket_types"][0]["available_count"] == initial_avail


@pytest.mark.asyncio
async def test_concurrent_free_booking_overselling_prevention_and_waitlist(client: AsyncClient, db_session):
    users = list((await db_session.execute(select(User))).scalars().all())
    await seed_dev_ecosystem(db_session, {u.email: u for u in users})

    # Create 4 verified student accounts + an event with strictly 2 seats
    tokens = []
    for i in range(4):
        email = f"racer{i}@ssn.edu.in"
        u = User(email=email, password_hash=hash_password("RacePass@2026!"), is_email_verified=True, is_active=True)
        db_session.add(u)
        await db_session.flush()
        db_session.add(UserProfile(user_id=u.id, full_name=f"Racer {i}", institution="SSN"))
        await assign_role_to_user(db_session, user_id=u.id, role_name=ROLE_STUDENT, assigned_by=None)
    await db_session.commit()

    for i in range(4):
        tokens.append(await _login(client, f"racer{i}@ssn.edu.in", "RacePass@2026!"))

    club_token = await _login(client, "clubadmin@ssn.edu.in", "ClubAdmin@2026!")
    sa_token = await _login(client, "superadmin@ssn.edu.in", "LakshyaAdmin@2026!")
    orgs = (await client.get("/api/v1/organizations")).json()
    ssn_acm = next(o for o in orgs if o["slug"] == "ssn-acm")

    now = datetime.now(timezone.utc)
    ev_res = await client.post(
        "/api/v1/events",
        headers={"Authorization": f"Bearer {club_token}"},
        json={
            "organization_id": ssn_acm["id"],
            "title": "Ultra Limited Lab Seat",
            "start_at": (now + timedelta(days=2)).isoformat(),
            "end_at": (now + timedelta(days=2, hours=2)).isoformat(),
            "is_waitlist_enabled": True,
            "ticket_types": [{"name": "Free Seat", "price_paise": 0, "total_capacity": 2}],
        },
    )
    assert ev_res.status_code == 201
    ev_id = ev_res.json()["id"]
    ev_slug = ev_res.json()["slug"]
    await client.post(f"/api/v1/events/{ev_id}/submit", headers={"Authorization": f"Bearer {club_token}"})
    await client.post(
        f"/api/v1/events/{ev_id}/approval",
        headers={"Authorization": f"Bearer {sa_token}"},
        json={"decision": "APPROVE"},
    )
    detail = (await client.get(f"/api/v1/events/{ev_slug}")).json()
    tt_id = detail["ticket_types"][0]["id"]

    # Race 4 users concurrently for 2 seats
    async def attempt_book(tok: str):
        return await client.post(
            "/api/v1/bookings/free",
            headers={"Authorization": f"Bearer {tok}"},
            json={"event_id": ev_id, "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
        )

    responses = await asyncio.gather(*(attempt_book(t) for t in tokens))
    statuses = [r.status_code for r in responses]
    assert statuses.count(201) == 2
    assert statuses.count(409) == 2

    inv = (await db_session.execute(select(TicketInventory).where(TicketInventory.ticket_type_id == UUID(tt_id)))).scalar_one()
    await db_session.refresh(inv)
    assert inv.available_count == 0
    assert inv.confirmed_count == 2

    # Sold-out user can join waitlist
    loser_idx = statuses.index(409)
    wl = await client.post(
        "/api/v1/bookings/waitlist",
        headers={"Authorization": f"Bearer {tokens[loser_idx]}"},
        json={"event_id": ev_id, "ticket_type_id": tt_id},
    )
    assert wl.status_code == 200
