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

    # Club admin CAN create & publish an event directly for ssn-acm without Super Admin approval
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
    slug = created.json()["slug"]
    assert created.json()["status"] == "PUBLISHED"

    public_detail = await client.get(f"/api/v1/events/{slug}")
    assert public_detail.status_code == 200
    assert public_detail.json()["title"] == "ACM Rust Systems Night"

    # Optional explicit draft: Club admin can save as DRAFT and directly publish via /publish
    draft_created = await client.post(
        "/api/v1/events",
        headers={"Authorization": f"Bearer {club_token}"},
        json={
            "organization_id": ssn_acm["id"],
            "title": "ACM Systems Draft Night",
            "short_description": "Draft event published directly by admin",
            "publish_immediately": False,
            "start_at": (now + timedelta(days=5)).isoformat(),
            "end_at": (now + timedelta(days=5, hours=2)).isoformat(),
            "ticket_types": [{"name": "Free Pass", "price_paise": 0, "total_capacity": 40}],
        },
    )
    assert draft_created.status_code == 201
    draft_id = draft_created.json()["id"]
    draft_slug = draft_created.json()["slug"]
    assert draft_created.json()["status"] == "DRAFT"

    # Draft event is NOT publicly visible yet
    hidden = await client.get(f"/api/v1/events/{draft_slug}")
    assert hidden.status_code == 404

    # Cross-club admin cannot publish ssn-acm's draft event
    snuc_token = await _login(client, "snucclub@snuchennai.edu.in", "ClubAdmin@2026!")
    forbidden_pub = await client.post(
        f"/api/v1/events/{draft_id}/publish",
        headers={"Authorization": f"Bearer {snuc_token}"},
    )
    assert forbidden_pub.status_code == 403

    # Owning Club Admin publishes directly without Super Admin approval
    published = await client.post(
        f"/api/v1/events/{draft_id}/publish",
        headers={"Authorization": f"Bearer {club_token}"},
    )
    assert published.status_code == 200
    assert published.json()["status"] == "PUBLISHED"

    draft_public = await client.get(f"/api/v1/events/{draft_slug}")
    assert draft_public.status_code == 200
    assert draft_public.json()["title"] == "ACM Systems Draft Night"
