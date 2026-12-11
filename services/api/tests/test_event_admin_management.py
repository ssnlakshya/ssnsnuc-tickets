from datetime import datetime, timedelta, timezone
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.models.identity import User
from app.scripts.seed_dev import seed_dev_ecosystem


async def _login(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"identifier": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_admin_event_manage_detail_registrations_and_csv_verification(client: AsyncClient, db_session):
    users = list((await db_session.execute(select(User))).scalars().all())
    await seed_dev_ecosystem(db_session, {u.email: u for u in users})
    await db_session.commit()

    club_acm_token = await _login(client, "clubadmin@ssn.edu.in", "ClubAdmin@2026!")
    snuc_club_token = await _login(client, "snucclub@snuchennai.edu.in", "ClubAdmin@2026!")
    student_token = await _login(client, "student@ssn.edu.in", "Student@2026!")
    member_token = await _login(client, "multimember@ssn.edu.in", "Member@2026!")

    orgs = (await client.get("/api/v1/organizations")).json()
    ssn_acm = next(o for o in orgs if o["slug"] == "ssn-acm")

    # 1. Create DRAFT event -> Club Admin can view manage-detail, other club & student blocked
    now = datetime.now(timezone.utc)
    create_res = await client.post(
        "/api/v1/events",
        headers={"Authorization": f"Bearer {club_acm_token}"},
        json={
            "organization_id": ssn_acm["id"],
            "title": "Draft ACM Robotics Workshop",
            "publish_immediately": False,
            "start_at": (now + timedelta(days=3)).isoformat(),
            "end_at": (now + timedelta(days=3, hours=3)).isoformat(),
            "ticket_types": [{"name": "Free Pass", "price_paise": 0, "total_capacity": 40}],
        },
    )
    assert create_res.status_code == 201
    draft_id = create_res.json()["id"]

    # Public detail still blocks DRAFT
    assert (await client.get(f"/api/v1/events/{draft_id}")).status_code == 404
    # Manager detail works for owning Club Admin
    assert (
        await client.get(
            f"/api/v1/events/{draft_id}/manage-detail",
            headers={"Authorization": f"Bearer {club_acm_token}"},
        )
    ).status_code == 200
    # Cross-club admin & student blocked
    assert (
        await client.get(
            f"/api/v1/events/{draft_id}/manage-detail",
            headers={"Authorization": f"Bearer {snuc_club_token}"},
        )
    ).status_code == 403
    assert (
        await client.get(
            f"/api/v1/events/{draft_id}/manage-detail",
            headers={"Authorization": f"Bearer {student_token}"},
        )
    ).status_code == 403

    # 2. Published ACM event with confirmed free booking -> registrations & CSV verification
    ev_res = await client.get("/api/v1/events/build-with-fastapi-ai-agents")
    assert ev_res.status_code == 200
    ev = ev_res.json()

    book_res = await client.post(
        "/api/v1/bookings/free",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"event_id": ev["id"], "items": [{"ticket_type_id": ev["ticket_types"][0]["id"], "quantity": 1}]},
    )
    assert book_res.status_code == 201
    booking = book_res.json()
    tkt_ref = booking["tickets"][0]["ticket_reference"]

    # Owning Club Admin can view registrations
    reg_res = await client.get(
        f"/api/v1/events/{ev['id']}/registrations",
        headers={"Authorization": f"Bearer {club_acm_token}"},
    )
    assert reg_res.status_code == 200
    reg_data = reg_res.json()
    assert reg_data["summary"]["confirmed"] >= 1
    assert any(item["booking_reference"] == booking["booking_reference"] for item in reg_data["items"])

    # Other club, student, and club_member cannot view event registrations or verify CSV
    for tok in (snuc_club_token, student_token, member_token):
        assert (
            await client.get(
                f"/api/v1/events/{ev['id']}/registrations",
                headers={"Authorization": f"Bearer {tok}"},
            )
        ).status_code == 403

    # Read-only CSV cross-check by owning Club Admin
    csv_payload = (
        f"ticket_reference,email,name\n"
        f"{tkt_ref},student@ssn.edu.in,Aarav Krishnan\n"
        f"TKT-INVALID99,nobody@ssn.edu.in,Unknown Person\n"
    ).encode("utf-8")
    csv_res = await client.post(
        f"/api/v1/events/{ev['id']}/registrations/verify-csv",
        headers={"Authorization": f"Bearer {club_acm_token}"},
        files={"file": ("attendees.csv", csv_payload, "text/csv")},
    )
    assert csv_res.status_code == 200
    csv_body = csv_res.json()
    assert csv_body["summary"]["matched_confirmed"] == 1
    assert csv_body["summary"]["unmatched"] == 1
    assert csv_body["rows"][0]["verification_status"] == "CONFIRMED"
    assert csv_body["rows"][1]["verification_status"] == "UNMATCHED"
