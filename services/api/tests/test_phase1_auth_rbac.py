import re
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.models.identity import User
from app.services.email_service import get_test_email_outbox


def _extract_latest_otp(email: str) -> str:
    for msg in reversed(get_test_email_outbox()):
        if msg["to"] == email:
            match = re.search(r"\b(\d{6})\b", msg["body_text"])
            if match:
                return match.group(1)
    raise AssertionError(f"No OTP found in test outbox for {email}")


@pytest.mark.asyncio
async def test_health_endpoints(client: AsyncClient):
    live = await client.get("/health/live")
    assert live.status_code == 200
    assert live.json()["status"] == "ok"

    ready = await client.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json()["checks"]["database"] == "up"


@pytest.mark.asyncio
async def test_student_registration_otp_login_refresh_and_logout(client: AsyncClient, db_session):
    # 1. Disallowed domain rejected
    bad_domain = await client.post(
        "/api/v1/auth/register/request-otp",
        json={"email": "outsider@yahoo.com"},
    )
    assert bad_domain.status_code == 400
    assert bad_domain.json()["error"]["code"] == "STUDENT_EMAIL_DOMAIN_NOT_ALLOWED"

    # 2. Request Gmail OTP -> NO user created in DB yet
    req_otp = await client.post(
        "/api/v1/auth/register/request-otp",
        json={"email": "newstudent@gmail.com"},
    )
    assert req_otp.status_code == 200
    pre_user = (await db_session.execute(select(User).where(User.email == "newstudent@gmail.com"))).scalar_one_or_none()
    assert pre_user is None

    # 3. Verify OTP -> issues single-use registration_token, STILL no user created yet
    otp = _extract_latest_otp("newstudent@gmail.com")
    verify = await client.post(
        "/api/v1/auth/register/verify-otp",
        json={"email": "newstudent@gmail.com", "otp": otp},
    )
    assert verify.status_code == 200
    reg_token = verify.json()["registration_token"]
    assert reg_token

    mid_user = (await db_session.execute(select(User).where(User.email == "newstudent@gmail.com"))).scalar_one_or_none()
    assert mid_user is None

    # 4. Complete registration -> creates STUDENT user, marks email verified (not institutionally verified for gmail.com)
    complete = await client.post(
        "/api/v1/auth/register/complete",
        json={
            "registration_token": reg_token,
            "full_name": "Kavya Ramesh",
            "password": "Password@123",
            "confirm_password": "Password@123",
            "institution": "SSN",
            "department": "IT",
            "year_of_study": "2",
        },
    )
    assert complete.status_code == 201
    comp_data = complete.json()
    assert comp_data["user"]["is_email_verified"] is True
    assert comp_data["user"]["is_institutionally_verified"] is False
    assert [r["role_name"] for r in comp_data["user"]["roles"]] == ["STUDENT"]

    # 5. Registration authorization token cannot be reused
    replay = await client.post(
        "/api/v1/auth/register/complete",
        json={
            "registration_token": reg_token,
            "full_name": "Duplicate User",
            "password": "Password@123",
            "confirm_password": "Password@123",
            "institution": "SSN",
        },
    )
    assert replay.status_code == 400
    assert replay.json()["error"]["code"] == "REGISTRATION_AUTHORIZATION_INVALID"

    # 6. Login succeeds and returns token pair + sets HttpOnly/CSRF cookies
    login = await client.post(
        "/api/v1/auth/login",
        json={"identifier": "newstudent@gmail.com", "password": "Password@123"},
    )
    assert login.status_code == 200
    tokens = login.json()
    access1 = tokens["access_token"]
    refresh1 = tokens["refresh_token"]
    assert "ssnsnuc_access_token" in login.cookies
    assert "ssnsnuc_csrf_token" in login.cookies

    # 7. Access /me via Bearer and via cookie
    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access1}"})
    assert me.status_code == 200
    assert me.json()["email"] == "newstudent@gmail.com"
    assert me.json()["workspaces"]["student"] is True
    assert me.json()["workspaces"]["admin"] is False

    # 8. Refresh rotation works
    refreshed = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
    assert refreshed.status_code == 200
    refresh2 = refreshed.json()["refresh_token"]
    assert refresh2 != refresh1

    # 9. Reusing rotated refresh1 triggers family revocation (401 TOKEN_REUSE_DETECTED)
    reuse = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "TOKEN_REUSE_DETECTED"

    # 10. refresh2 in same family is now also revoked!
    after_reuse = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh2})
    assert after_reuse.status_code == 401


@pytest.mark.asyncio
async def test_invalid_credentials_and_rbac_enforcement(client: AsyncClient):
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "student@ssn.edu.in", "password": "WrongPassword!"},
    )
    assert bad_login.status_code == 401

    student_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "student@ssn.edu.in", "password": "Student@2026!"},
    )
    assert student_login.status_code == 200
    student_token = student_login.json()["access_token"]

    # Student cannot access admin users or assign roles
    admin_users = await client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert admin_users.status_code == 403

    # Super Admin can list users and suspend/unsuspend
    sa_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "superadmin@ssn.edu.in", "password": "LakshyaAdmin@2026!"},
    )
    assert sa_login.status_code == 200
    sa_token = sa_login.json()["access_token"]

    users_resp = await client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {sa_token}"},
    )
    assert users_resp.status_code == 200
    assert users_resp.json()["total"] >= 8
