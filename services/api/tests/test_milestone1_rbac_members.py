import re
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.models.identity import Role, User
from app.scripts.seed_dev import seed_dev_ecosystem
from app.services.email_service import get_test_email_outbox


async def _login(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


def _extract_latest_otp(email: str) -> str:
    for msg in reversed(get_test_email_outbox()):
        if msg["to"] == email:
            m = re.search(r"\b(\d{6})\b", msg["body_text"])
            if m:
                return m.group(1)
    raise AssertionError(f"No OTP for {email}")


@pytest.mark.asyncio
async def test_four_official_roles_multi_role_club_member_and_isolation(client: AsyncClient, db_session):
    users = list((await db_session.execute(select(User))).scalars().all())
    await seed_dev_ecosystem(db_session, {u.email: u for u in users})
    await db_session.commit()

    # 1. Exactly 4 business-facing roles exist
    roles = list((await db_session.execute(select(Role))).scalars().all())
    assert {r.name for r in roles} == {"SUPER_ADMIN", "ADMIN", "CLUB_MEMBER", "STUDENT"}

    orgs = (await client.get("/api/v1/organizations")).json()
    ssn_acm = next(o for o in orgs if o["slug"] == "ssn-acm")
    snuc_coding = next(o for o in orgs if o["slug"] == "snuc-coding")

    club_a_token = await _login(client, "clubadmin@ssn.edu.in", "ClubAdmin@2026!")
    student_token = await _login(client, "student@ssn.edu.in", "Student@2026!")
    multi_token = await _login(client, "multimember@ssn.edu.in", "Member@2026!")

    # 2. Student can book a free event AND hold CLUB_MEMBER simultaneously
    ev_detail = (await client.get("/api/v1/events/build-with-fastapi-ai-agents")).json()
    tt_id = ev_detail["ticket_types"][0]["id"]

    student_book = await client.post(
        "/api/v1/bookings/free",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"event_id": ev_detail["id"], "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
    )
    assert student_book.status_code == 201

    # Club Head A adds student@ssn.edu.in as Club Member -> preserves student role & booking!
    add_res = await client.post(
        f"/api/v1/organizations/{ssn_acm['id']}/members",
        headers={"Authorization": f"Bearer {club_a_token}"},
        json={"email": "student@ssn.edu.in", "role_title": "Registration Desk"},
    )
    assert add_res.status_code == 200
    assert add_res.json()["mode"] == "ADDED_DIRECTLY"
    member_id = add_res.json()["member_id"]

    me_after_add = (await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {student_token}"})).json()
    role_names = {r["role_name"] for r in me_after_add["roles"]}
    assert "STUDENT" in role_names
    assert "CLUB_MEMBER" in role_names

    # 3. Cross-club isolation: Club Head A cannot manage Club B's members or assign SUPER_ADMIN
    cross_club = await client.post(
        f"/api/v1/organizations/{snuc_coding['id']}/members",
        headers={"Authorization": f"Bearer {club_a_token}"},
        json={"email": "student@ssn.edu.in", "role_title": "Intruder"},
    )
    assert cross_club.status_code == 403

    escalate = await client.post(
        "/api/v1/admin/roles/assign",
        headers={"Authorization": f"Bearer {club_a_token}"},
        json={"user_id": me_after_add["id"], "role_name": "SUPER_ADMIN"},
    )
    assert escalate.status_code == 403

    # 4. Club Member cannot create events, verify payments, or add other members
    cm_create_ev = await client.post(
        "/api/v1/events",
        headers={"Authorization": f"Bearer {multi_token}"},
        json={
            "organization_id": ssn_acm["id"],
            "title": "Unauthorized CM Event",
            "start_at": "2026-12-20T10:00:00Z",
            "end_at": "2026-12-20T12:00:00Z",
        },
    )
    assert cm_create_ev.status_code == 403

    cm_finance = await client.get("/api/v1/finance/queue", headers={"Authorization": f"Bearer {multi_token}"})
    assert cm_finance.status_code == 403

    cm_add = await client.post(
        f"/api/v1/organizations/{ssn_acm['id']}/members",
        headers={"Authorization": f"Bearer {multi_token}"},
        json={"email": "snucstudent@snuchennai.edu.in"},
    )
    assert cm_add.status_code == 403

    # 5. Event staff assignment & revocation
    assign_staff = await client.post(
        f"/api/v1/events/{ev_detail['id']}/staff",
        headers={"Authorization": f"Bearer {club_a_token}"},
        json={"user_id": me_after_add["id"], "can_scan": True},
    )
    assert assign_staff.status_code == 200

    # Revoke Club Member -> removes role & staff assignment, keeps Student account & tickets intact!
    rev = await client.delete(
        f"/api/v1/organizations/{ssn_acm['id']}/members/{member_id}",
        headers={"Authorization": f"Bearer {club_a_token}"},
    )
    assert rev.status_code == 200

    me_after_rev = (await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {student_token}"})).json()
    assert {r["role_name"] for r in me_after_rev["roles"]} == {"STUDENT"}

    passes = (await client.get("/api/v1/passes/my", headers={"Authorization": f"Bearer {student_token}"})).json()
    assert len(passes) == 1

    # 6. Invite unregistered student -> register via Gmail OTP -> accept single-use invite
    inv_res = await client.post(
        f"/api/v1/organizations/{ssn_acm['id']}/members",
        headers={"Authorization": f"Bearer {club_a_token}"},
        json={"email": "invitee@gmail.com", "role_title": "Stage Member"},
    )
    assert inv_res.status_code == 200
    assert inv_res.json()["mode"] == "INVITED"
    invite_token = inv_res.json()["dev_invite_token"]

    await client.post("/api/v1/auth/register/request-otp", json={"email": "invitee@gmail.com"})
    otp = _extract_latest_otp("invitee@gmail.com")
    ver = await client.post("/api/v1/auth/register/verify-otp", json={"email": "invitee@gmail.com", "otp": otp})
    reg_token = ver.json()["registration_token"]
    comp = await client.post(
        "/api/v1/auth/register/complete",
        json={
            "registration_token": reg_token,
            "password": "InvitePass@2026!",
            "confirm_password": "InvitePass@2026!",
            "full_name": "Invitee One",
            "institution": "SSN",
        },
    )
    assert comp.status_code == 201
    inv_user_token = comp.json()["access_token"]

    acc = await client.post(
        "/api/v1/organizations/invitations/accept",
        headers={"Authorization": f"Bearer {inv_user_token}"},
        json={"token": invite_token},
    )
    assert acc.status_code == 200

    # Replay of same invite token rejected
    replay_acc = await client.post(
        "/api/v1/organizations/invitations/accept",
        headers={"Authorization": f"Bearer {inv_user_token}"},
        json={"token": invite_token},
    )
    assert replay_acc.status_code == 400
