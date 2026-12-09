import asyncio
from datetime import datetime, timedelta, timezone
from uuid import UUID
import pytest
from httpx import AsyncClient
from sqlalchemy import select, update

from app.models.event import Event
from app.models.identity import User
from app.scripts.seed_dev import seed_dev_ecosystem


async def _login(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_qr_checkin_validation_concurrency_correction_and_authorization(client: AsyncClient, db_session):
    users = list((await db_session.execute(select(User))).scalars().all())
    await seed_dev_ecosystem(db_session, {u.email: u for u in users})
    await db_session.commit()

    student_token = await _login(client, "student@ssn.edu.in", "Student@2026!")
    snuc_token = await _login(client, "snucstudent@snuchennai.edu.in", "Student@2026!")
    club_a_token = await _login(client, "clubadmin@ssn.edu.in", "ClubAdmin@2026!")
    multi_token = await _login(client, "multimember@ssn.edu.in", "Member@2026!")
    vol_token = await _login(client, "volunteer@snuchennai.edu.in", "Volunteer@2026!")
    sa_token = await _login(client, "superadmin@ssn.edu.in", "LakshyaAdmin@2026!")

    # Event A: build-with-fastapi-ai-agents (starts in +3h -> within check-in window, multimember assigned)
    ev_a = (await client.get("/api/v1/events/build-with-fastapi-ai-agents")).json()
    ev_b = (await client.get("/api/v1/events/snuc-hacksprint-24h")).json()

    # Student & SNUC student register for Event A
    b1 = (
        await client.post(
            "/api/v1/bookings/free",
            headers={"Authorization": f"Bearer {student_token}"},
            json={"event_id": ev_a["id"], "items": [{"ticket_type_id": ev_a["ticket_types"][0]["id"], "quantity": 1}]},
        )
    ).json()
    t1 = b1["tickets"][0]

    b2 = (
        await client.post(
            "/api/v1/bookings/free",
            headers={"Authorization": f"Bearer {snuc_token}"},
            json={"event_id": ev_a["id"], "items": [{"ticket_type_id": ev_a["ticket_types"][0]["id"], "quantity": 1}]},
        )
    ).json()
    t2 = b2["tickets"][0]

    # 1. Unauthorized scanners rejected: Student & unassigned volunteer (vol_token is assigned to ev_b, NOT ev_a!)
    assert (
        await client.post(
            f"/api/v1/operations/events/{ev_a['id']}/check-in",
            headers={"Authorization": f"Bearer {student_token}"},
            json={"qr_token": t1["qr_token"]},
        )
    ).status_code == 403

    assert (
        await client.post(
            f"/api/v1/operations/events/{ev_a['id']}/check-in",
            headers={"Authorization": f"Bearer {vol_token}"},
            json={"qr_token": t1["qr_token"]},
        )
    ).status_code == 403

    # 2. Assigned Club Member checks in t1 via QR -> ADMITTED
    ok_scan = await client.post(
        f"/api/v1/operations/events/{ev_a['id']}/check-in",
        headers={"Authorization": f"Bearer {multi_token}"},
        json={"qr_token": t1["qr_token"]},
    )
    assert ok_scan.status_code == 200
    assert ok_scan.json()["outcome"] == "ADMITTED"
    assert ok_scan.json()["attendee_name"] == "Aarav Krishnan"
    checkin_id = ok_scan.json()["check_in_id"]

    # 3. Duplicate scan -> ALREADY_CHECKED_IN with original timestamp
    dup_scan = await client.post(
        f"/api/v1/operations/events/{ev_a['id']}/check-in",
        headers={"Authorization": f"Bearer {multi_token}"},
        json={"qr_token": t1["qr_token"]},
    )
    assert dup_scan.status_code == 200
    assert dup_scan.json()["outcome"] == "ALREADY_CHECKED_IN"
    assert "original_checked_in_at" in dup_scan.json()

    # 4. Concurrent scans of t2 -> exactly 1 ADMITTED, others ALREADY_CHECKED_IN
    async def race_scan():
        return await client.post(
            f"/api/v1/operations/events/{ev_a['id']}/check-in",
            headers={"Authorization": f"Bearer {multi_token}"},
            json={"qr_token": t2["qr_token"]},
        )

    race_res = await asyncio.gather(race_scan(), race_scan(), race_scan())
    outcomes = [r.json()["outcome"] for r in race_res]
    assert outcomes.count("ADMITTED") == 1
    assert outcomes.count("ALREADY_CHECKED_IN") == 2

    # 5. Invalid ticket
    inv_scan = await client.post(
        f"/api/v1/operations/events/{ev_a['id']}/check-in",
        headers={"Authorization": f"Bearer {multi_token}"},
        json={"qr_token": "tampered-invalid-token"},
    )
    assert inv_scan.json()["outcome"] == "INVALID_TICKET"

    # 6. Wrong-event ticket (t1 is for ev_a, scanned at ev_b by vol_token)
    wrong_ev = await client.post(
        f"/api/v1/operations/events/{ev_b['id']}/check-in",
        headers={"Authorization": f"Bearer {vol_token}"},
        json={"qr_token": t1["qr_token"], "bypass_window_check": True},
    )
    assert wrong_ev.json()["outcome"] == "WRONG_EVENT"

    # 7. Check-in correction: CLUB_MEMBER forbidden, ADMIN allowed!
    cm_rev = await client.post(
        f"/api/v1/operations/check-ins/{checkin_id}/reverse",
        headers={"Authorization": f"Bearer {multi_token}"},
        json={"reason": "Should be forbidden"},
    )
    assert cm_rev.status_code == 403

    admin_rev = await client.post(
        f"/api/v1/operations/check-ins/{checkin_id}/reverse",
        headers={"Authorization": f"Bearer {club_a_token}"},
        json={"reason": "Accidental test scan"},
    )
    assert admin_rev.status_code == 200
    assert admin_rev.json()["ticket_status"] == "ACTIVE"

    # Manual ticket reference fallback works after reversal
    manual_scan = await client.post(
        f"/api/v1/operations/events/{ev_a['id']}/check-in",
        headers={"Authorization": f"Bearer {multi_token}"},
        json={"ticket_reference": t1["ticket_reference"]},
    )
    assert manual_scan.json()["outcome"] == "ADMITTED"

    # 8. Cancelled ticket rejected
    await client.post(
        f"/api/v1/bookings/{b1['id']}/cancel",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"reason": "Can't attend"},
    )
    canc_scan = await client.post(
        f"/api/v1/operations/events/{ev_a['id']}/check-in",
        headers={"Authorization": f"Bearer {multi_token}"},
        json={"qr_token": t1["qr_token"]},
    )
    assert canc_scan.json()["outcome"] == "CANCELLED_TICKET"

    # 9. Closed check-in window rejected
    await db_session.execute(
        update(Event)
        .where(Event.id == UUID(ev_a["id"]))
        .values(
            start_at=datetime.now(timezone.utc) + timedelta(days=10),
            end_at=datetime.now(timezone.utc) + timedelta(days=10, hours=2),
        )
    )
    await db_session.commit()
    win_closed = await client.post(
        f"/api/v1/operations/events/{ev_a['id']}/check-in",
        headers={"Authorization": f"Bearer {multi_token}"},
        json={"ticket_reference": t2["ticket_reference"]},
    )
    assert win_closed.json()["outcome"] == "CHECKIN_WINDOW_CLOSED"

    # 10. Summary & CSV export & my-activity
    summary = await client.get(
        f"/api/v1/operations/events/{ev_a['id']}/summary",
        headers={"Authorization": f"Bearer {club_a_token}"},
    )
    assert summary.status_code == 200
    assert summary.json()["invalid_scan_attempts"] >= 2

    my_act = await client.get("/api/v1/operations/my-activity", headers={"Authorization": f"Bearer {multi_token}"})
    assert my_act.status_code == 200
    assert len(my_act.json()) >= 2

    csv_exp = await client.get(
        f"/api/v1/operations/events/{ev_a['id']}/export.csv",
        headers={"Authorization": f"Bearer {sa_token}"},
    )
    assert csv_exp.status_code == 200
    assert "Ticket Ref,Booking Ref" in csv_exp.text
