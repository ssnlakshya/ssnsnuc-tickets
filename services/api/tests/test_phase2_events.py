from datetime import datetime, timedelta, timezone
import pytest
from httpx import AsyncClient

from app.scripts.seed_dev import seed_dev_ecosystem


async def _login(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


@pytest.mark.asyncio
async def test_explore_search_and_event_lifecycle_org_isolation(client: AsyncClient, db_session):
    # Seed ecosystem data explicitly for this test
    from sqlalchemy import select
    from app.models.identity import User

    users = list((await db_session.execute(select(User))).scalars().all())
    await seed_dev_ecosystem(db_session, {u.email: u for u in users})
    await db_session.commit()

    # 1. Public explore returns seeded sections
    explore = await client.get("/api/v1/events/explore")
    assert explore.status_code == 200
    data = explore.json()
    assert len(data["featured"]) >= 1
    assert len(data["clubs"]) >= 4
    assert len(data["festivals"]) >= 1

    # 2. Search & filters
    free_res = await client.get("/api/v1/events?is_free=true")
    assert free_res.status_code == 200
    assert all(e["is_free"] is True for e in free_res.json()["items"])

    paid_res = await client.get("/api/v1/events?is_free=false")
    assert paid_res.status_code == 200
    assert all(e["is_free"] is False for e in paid_res.json()["items"])

    # 3. Organization isolation: clubadmin@ssn.edu.in owns ssn-acm, NOT snuc-coding
    orgs = (await client.get("/api/v1/organizations")).json()
    ssn_acm = next(o for o in orgs if o["slug"] == "ssn-acm")
    snuc_coding = next(o for o in orgs if o["slug"] == "snuc-coding")

    club_token = await _login(client, "clubadmin@ssn.edu.in", "ClubAdmin@2026!")
    now = datetime.now(timezone.utc)

    # Club admin CANNOT create event for snuc-coding
    forbidden_create = await client.post(
        "/api/v1/events",
        headers={"Authorization": f"Bearer {club_token}"},
        json={
            "organization_id": snuc_coding["id"],
            "title": "Unauthorized Cross-Club Event",
            "start_at": (now + timedelta(days=3)).isoformat(),
            "end_at": (now + timedelta(days=3, hours=2)).isoformat(),
        },
    )
    assert forbidden_create.status_code == 403

    # Club admin CAN create draft event for ssn-acm
    created = await client.post(
        "/api/v1/events",
        headers={"Authorization": f"Bearer {club_token}"},
        json={
            "organization_id": ssn_acm["id"],
            "title": "ACM Rust Systems Night",
            "short_description": "Systems programming meetup",
            "start_at": (now + timedelta(days=4)).isoformat(),
            "end_at": (now + timedelta(days=4, hours=2)).isoformat(),
            "ticket_types": [{"name": "Free Pass", "price_paise": 0, "total_capacity": 50}],
        },
    )
    assert created.status_code == 201
    event_id = created.json()["id"]
    slug = created.json()["slug"]
    assert created.json()["status"] == "DRAFT"

    # Draft event is NOT publicly visible
    hidden = await client.get(f"/api/v1/events/{slug}")
    assert hidden.status_code == 404

    # Club admin submits for approval -> PENDING_APPROVAL (still not public, club admin cannot self-approve)
    submitted = await client.post(
        f"/api/v1/events/{event_id}/submit",
        headers={"Authorization": f"Bearer {club_token}"},
    )
    assert submitted.status_code == 200
    assert submitted.json()["status"] == "PENDING_APPROVAL"

    self_approve = await client.post(
        f"/api/v1/events/{event_id}/approval",
        headers={"Authorization": f"Bearer {club_token}"},
        json={"decision": "APPROVE"},
    )
    assert self_approve.status_code == 403

    # Super Admin approves -> PUBLISHED and publicly visible!
    sa_token = await _login(client, "superadmin@ssn.edu.in", "LakshyaAdmin@2026!")
    approved = await client.post(
        f"/api/v1/events/{event_id}/approval",
        headers={"Authorization": f"Bearer {sa_token}"},
        json={"decision": "APPROVE", "comment": "Approved by SSN Lakshya"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "PUBLISHED"

    public_detail = await client.get(f"/api/v1/events/{slug}")
    assert public_detail.status_code == 200
    assert public_detail.json()["title"] == "ACM Rust Systems Night"
