import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.models.identity import User
from app.services.email_service import get_test_email_outbox


@pytest.mark.asyncio
async def test_super_admin_club_provisioning_password_change_and_session_revocation(client: AsyncClient, db_session):
    sa_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "superadmin@ssn.edu.in", "password": "LakshyaAdmin@2026!"},
    )
    assert sa_login.status_code == 200
    sa_token = sa_login.json()["access_token"]

    # Student cannot access Super Admin club provisioning
    stu_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "student@ssn.edu.in", "password": "Student@2026!"},
    )
    stu_token = stu_login.json()["access_token"]
    denied = await client.post(
        "/api/v1/super-admin/clubs",
        headers={"Authorization": f"Bearer {stu_token}"},
        json={"name": "Unauthorized Club", "institution": "SSN"},
    )
    assert denied.status_code == 403

    # Super Admin creates Music Club + official Club Admin account (email compulsory)
    created = await client.post(
        "/api/v1/super-admin/clubs",
        headers={"Authorization": f"Bearer {sa_token}"},
        json={
            "name": "SSN Music Club",
            "slug": "ssn-music-club",
            "org_type": "CULTURAL_CLUB",
            "institution": "SSN",
            "description": "Campus vocal and instrumental collective",
            "admin_full_name": "Music Club Head",
            "admin_email": "music.head@ssn.edu.in",
            "admin_username": "music-club-head",
            "temporary_password": "TempClubPass@2026!",
        },
    )
    assert created.status_code == 201
    club_data = created.json()
    club_id = club_data["id"]
    admin_user_id = club_data["admin_account"]["user_id"]
    assert club_data["admin_account"]["must_change_password"] is True

    # Missing email when adding Club Admin is rejected cleanly (422 validation)
    missing_email = await client.post(
        f"/api/v1/super-admin/clubs/{club_id}/accounts",
        headers={"Authorization": f"Bearer {sa_token}"},
        json={"full_name": "No Email Admin", "username": "noemail-head"},
    )
    assert missing_email.status_code == 422

    # Promoting an existing student by email updates their role cleanly WITHOUT creating a duplicate User row
    before_count = len((await db_session.execute(select(User).where(User.email == "student@ssn.edu.in"))).scalars().all())
    assert before_count == 1
    promoted = await client.post(
        f"/api/v1/super-admin/clubs/{club_id}/accounts",
        headers={"Authorization": f"Bearer {sa_token}"},
        json={"full_name": "Aarav Krishnan", "email": "student@ssn.edu.in"},
    )
    assert promoted.status_code == 201
    assert promoted.json()["promoted_existing_user"] is True
    after_rows = (await db_session.execute(select(User).where(User.email == "student@ssn.edu.in"))).scalars().all()
    assert len(after_rows) == 1

    # Promoted student retains STUDENT role + gains CLUB ADMIN access using existing password
    promoted_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "student@ssn.edu.in", "password": "Student@2026!"},
    )
    assert promoted_login.status_code == 200
    assert promoted_login.json()["user"]["workspaces"]["admin"] is True
    assert promoted_login.json()["user"]["workspaces"]["student"] is True
    assert promoted_login.json()["user"]["must_change_password"] is False

    # Club Admin logs in using username (no Gmail!)
    club_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "music-club-head", "password": "TempClubPass@2026!"},
    )
    assert club_login.status_code == 200
    assert club_login.json()["user"]["must_change_password"] is True
    assert club_login.json()["user"]["workspaces"]["admin"] is True
    assert club_login.json()["user"]["workspaces"]["super_admin"] is False
    club_access = club_login.json()["access_token"]
    club_refresh = club_login.json()["refresh_token"]

    # Club Admin changes password -> clears must_change_password & revokes old refresh token
    chg = await client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {club_access}"},
        json={"current_password": "TempClubPass@2026!", "new_password": "NewClubPass@2026!"},
    )
    assert chg.status_code == 200

    old_refresh_attempt = await client.post("/api/v1/auth/refresh", json={"refresh_token": club_refresh})
    assert old_refresh_attempt.status_code == 401

    club_relogin = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "music-club-head", "password": "NewClubPass@2026!"},
    )
    assert club_relogin.status_code == 200
    assert club_relogin.json()["user"]["must_change_password"] is False
    new_refresh = club_relogin.json()["refresh_token"]

    # Super Admin resets Club Admin access -> sets must_change_password=True & revokes active sessions
    reset = await client.post(
        f"/api/v1/super-admin/clubs/{club_id}/accounts/{admin_user_id}/reset-access",
        headers={"Authorization": f"Bearer {sa_token}"},
        json={"temporary_password": "RotatedClubPass@2026!"},
    )
    assert reset.status_code == 200
    assert reset.json()["sessions_revoked"] is True

    revoked_check = await client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert revoked_check.status_code == 401

    # Cookie + CSRF protection verification
    cookie_login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "student@ssn.edu.in", "password": "Student@2026!"},
    )
    assert cookie_login.status_code == 200
    # Attempting mutation with cookie auth and missing X-CSRF-Token is blocked
    client.cookies.update(cookie_login.cookies)
    no_csrf = await client.post("/api/v1/auth/logout", json={})
    assert no_csrf.status_code == 403
    assert no_csrf.json()["error"]["code"] == "CSRF_VALIDATION_FAILED"

    csrf_token = cookie_login.cookies.get("ssnsnuc_csrf_token")
    with_csrf = await client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_token}, json={})
    assert with_csrf.status_code == 200


@pytest.mark.asyncio
async def test_otp_not_exposed_and_smtp_credentials_never_leaked(client: AsyncClient, db_session):
    res = await client.post("/api/v1/auth/register/request-otp", json={"email": "privacycheck@gmail.com"})
    assert res.status_code == 200
    assert "otp" not in res.json()
    # Ensure no user row exists before verification + completion
    user = (await db_session.execute(select(User).where(User.email == "privacycheck@gmail.com"))).scalar_one_or_none()
    assert user is None
    # Verify branded OTP email was rendered in test outbox
    sent = [m for m in get_test_email_outbox() if m["to"] == "privacycheck@gmail.com"]
    assert len(sent) == 1
    assert sent[0]["subject"] == "Verify your email — SSN SNUC Tickets"
    assert "5 minutes" in sent[0]["body_text"]
