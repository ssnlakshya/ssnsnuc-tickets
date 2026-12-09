import re
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError
from app.models.identity import User
from app.models.operations import NotificationDelivery
from app.scripts.seed_dev import seed_dev_ecosystem
from app.services import notification_service, oauth_service
from app.services.email_service import get_test_email_outbox
from app.services.email_templates import render_branded_email


@pytest.mark.asyncio
async def test_otp_cooldown_attempt_limit_replay_and_outbox_email(client: AsyncClient, db_session, monkeypatch):
    # Register user
    reg = await client.post(
        "/api/v1/auth/register",
        json={"email": "otpuser@ssn.edu.in", "password": "Password@123", "full_name": "OTP Tester", "institution": "SSN"},
    )
    assert reg.status_code == 201

    # Resend immediately -> 429 cooldown
    cool = await client.post(
        "/api/v1/auth/resend-otp",
        json={"email": "otpuser@ssn.edu.in", "purpose": "VERIFY_EMAIL"},
    )
    assert cool.status_code == 429
    assert cool.json()["error"]["code"] == "OTP_RESEND_COOLDOWN"

    # Extract OTP & test wrong attempts lockout after 5 attempts
    otp = None
    for msg in reversed(get_test_email_outbox()):
        if msg["to"] == "otpuser@ssn.edu.in":
            m = re.search(r"\b(\d{6})\b", msg["body_text"])
            if m:
                otp = m.group(1)
                break
    assert otp

    wrong = "000000" if otp != "000000" else "999999"
    for _ in range(5):
        r = await client.post("/api/v1/auth/verify-otp", json={"email": "otpuser@ssn.edu.in", "otp": wrong})
        assert r.status_code == 400
        assert r.json()["error"]["code"] == "OTP_INVALID"

    locked = await client.post("/api/v1/auth/verify-otp", json={"email": "otpuser@ssn.edu.in", "otp": otp})
    assert locked.status_code == 400
    assert locked.json()["error"]["code"] == "OTP_LOCKED"

    # HTML escaping check
    _, html_out = render_branded_email(
        subject="Test <script>alert(1)</script>",
        headline="Hello <img src=x onerror=alert(1)>",
        body_paragraphs=["Payload <script>bad()</script>"],
    )
    assert "<script>" not in html_out
    assert "&lt;script&gt;" in html_out

    # Outbox retry & booking safety when SMTP fails
    users = list((await db_session.execute(select(User))).scalars().all())
    await seed_dev_ecosystem(db_session, {u.email: u for u in users})
    await db_session.commit()

    await notification_service.enqueue_notification(
        db_session,
        user_id=users[0].id,
        recipient_email="student@ssn.edu.in",
        event_type="FREE_BOOKING_CONFIRMED",
        template_id="FREE_BOOKING_CONFIRMED",
        title="Booking Confirmed",
        subject="Ticket Ready",
        body_paragraphs=["Confirmed"],
        dedup_key="dedup-test-1",
    )
    # Duplicate dedup_key ignored
    await notification_service.enqueue_notification(
        db_session,
        user_id=users[0].id,
        recipient_email="student@ssn.edu.in",
        event_type="FREE_BOOKING_CONFIRMED",
        template_id="FREE_BOOKING_CONFIRMED",
        title="Booking Confirmed",
        subject="Ticket Ready",
        body_paragraphs=["Confirmed"],
        dedup_key="dedup-test-1",
    )
    await db_session.commit()

    deliveries = list((await db_session.execute(select(NotificationDelivery))).scalars().all())
    assert len(deliveries) == 1

    # Simulate SMTP failure -> RETRYING
    monkeypatch.setattr(notification_service, "send_email_sync", lambda *args, **kwargs: (False, "SMTP timeout"))
    res = await notification_service.process_email_outbox_batch(db_session)
    assert res["retrying"] == 1


@pytest.mark.asyncio
async def test_google_oauth_security_and_privileged_account_linking(client: AsyncClient, db_session, monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-google-client-id")
    get_settings.cache_clear()

    # 1. Invalid state rejected
    bad_cb = await client.get("/api/v1/auth/google/callback?code=abc&state=tampered")
    assert bad_cb.status_code == 401
    assert bad_cb.json()["error"]["code"] == "INVALID_OAUTH_STATE"

    # 2. Invalid claims rejected
    with pytest.raises(UnauthorizedError):
        oauth_service.validate_google_claims(
            {"aud": "wrong-aud", "iss": "https://accounts.google.com", "email_verified": True, "sub": "1", "email": "x@ssn.edu.in"}
        )
    with pytest.raises(UnauthorizedError):
        oauth_service.validate_google_claims(
            {"aud": "test-google-client-id", "iss": "https://accounts.google.com", "email_verified": False, "sub": "1", "email": "x@ssn.edu.in"}
        )

    # 3. Valid new Google user -> STUDENT role only + Welcome outbox
    auth_info = oauth_service.create_google_authorization_url()
    assert "accounts.google.com" in auth_info["authorization_url"]

    new_res = await oauth_service.authenticate_google_claims(
        db_session,
        {"sub": "google-sub-101", "email": "gstudent@ssn.edu.in", "name": "Google Student", "email_verified": True},
        device_info="test",
    )
    assert new_res["status"] == "LOGGED_IN"
    assert [r["role_name"] for r in new_res["tokens"]["user"]["roles"]] == ["STUDENT"]

    # 4. Existing privileged account (superadmin@ssn.edu.in holds SUPER_ADMIN) -> requires password re-auth before linking!
    priv_res = await oauth_service.authenticate_google_claims(
        db_session,
        {"sub": "google-sub-priv", "email": "superadmin@ssn.edu.in", "name": "Super Admin", "email_verified": True},
    )
    assert priv_res["status"] == "LINK_VERIFICATION_REQUIRED"

    bad_link = await client.post(
        "/api/v1/auth/google/link",
        json={"link_token": priv_res["link_token"], "password": "WrongPassword!"},
    )
    assert bad_link.status_code == 401

    good_link = await client.post(
        "/api/v1/auth/google/link",
        json={"link_token": priv_res["link_token"], "password": "LakshyaAdmin@2026!"},
    )
    assert good_link.status_code == 200
    assert good_link.json()["status"] == "LOGGED_IN"
    get_settings.cache_clear()
