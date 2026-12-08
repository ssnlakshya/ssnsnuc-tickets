import re
import pytest
from httpx import AsyncClient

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
async def test_student_registration_otp_login_refresh_and_logout(client: AsyncClient):
    # 1. Domain mismatch for SSN
    bad_domain = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "outsider@gmail.com",
            "password": "Password@123",
            "full_name": "Outsider User",
            "institution": "SSN",
        },
    )
    assert bad_domain.status_code == 400
    assert bad_domain.json()["error"]["code"] == "INSTITUTIONAL_DOMAIN_MISMATCH"

    # 2. Valid SSN student registration
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "newstudent@ssn.edu.in",
            "password": "Password@123",
            "full_name": "Kavya Ramesh",
            "institution": "SSN",
            "department": "IT",
            "year_of_study": "2",
        },
    )
    assert reg.status_code == 201

    # 3. Cannot login before verifying email
    pre_verify_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "newstudent@ssn.edu.in", "password": "Password@123"},
    )
    assert pre_verify_login.status_code == 403
    assert pre_verify_login.json()["error"]["code"] == "EMAIL_NOT_VERIFIED"

    # 4. Verify with OTP
    otp = _extract_latest_otp("newstudent@ssn.edu.in")
    verify = await client.post(
        "/api/v1/auth/verify-email",
        json={"email": "newstudent@ssn.edu.in", "otp": otp},
    )
    assert verify.status_code == 200
    assert verify.json()["is_email_verified"] is True
    assert [r["role_name"] for r in verify.json()["roles"]] == ["STUDENT"]

    # 5. Login succeeds and returns token pair
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "newstudent@ssn.edu.in", "password": "Password@123"},
    )
    assert login.status_code == 200
    tokens = login.json()
    access1 = tokens["access_token"]
    refresh1 = tokens["refresh_token"]

    # 6. Access /me
    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access1}"})
    assert me.status_code == 200
    assert me.json()["email"] == "newstudent@ssn.edu.in"

    # 7. Refresh rotation works
    refreshed = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
    assert refreshed.status_code == 200
    refresh2 = refreshed.json()["refresh_token"]
    assert refresh2 != refresh1

    # 8. Reusing rotated refresh1 triggers family revocation (401 TOKEN_REUSE_DETECTED)
    reuse = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1})
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "TOKEN_REUSE_DETECTED"

    # 9. refresh2 in same family is now also revoked!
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
