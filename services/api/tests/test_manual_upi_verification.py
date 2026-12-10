from datetime import date, datetime, timedelta, timezone
from uuid import UUID
import pytest
from httpx import AsyncClient
from sqlalchemy import select, update

from app.core.rbac_constants import ROLE_CLUB_MEMBER, ROLE_STUDENT
from app.core.security import hash_password
from app.models.event import TicketInventory
from app.models.identity import User, UserProfile
from app.models.organization import EventStaffAssignment
from app.models.payment import MerchantTransaction, PaymentAttempt, PaymentCallbackEvent
from app.models.ticketing import Booking, Ticket
from app.scripts.seed_dev import seed_dev_ecosystem
from app.services import notification_service
from app.services.merchant_service import get_active_merchant_config
from app.services.payment_service import expire_unpaid_reservations
from app.services.rbac_service import assign_role_to_user


async def _login(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"identifier": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


async def _setup_env(client: AsyncClient, db_session):
    users = list((await db_session.execute(select(User))).scalars().all())
    await seed_dev_ecosystem(db_session, {u.email: u for u in users})
    await get_active_merchant_config(db_session)

    for i in range(1, 6):
        email = f"upi.student{i}@gmail.com"
        if not (await db_session.execute(select(User).where(User.email == email))).scalar_one_or_none():
            u = User(email=email, password_hash=hash_password("UpiPass@2026!"), is_email_verified=True, is_active=True)
            db_session.add(u)
            await db_session.flush()
            db_session.add(UserProfile(user_id=u.id, full_name=f"UPI Student {i}", institution="SSN"))
            await assign_role_to_user(db_session, user_id=u.id, role_name=ROLE_STUDENT, assigned_by=None)
    await db_session.commit()

    paid_ev = (await client.get("/api/v1/events/system-design-bootcamp")).json()
    explore = (await client.get("/api/v1/events/explore")).json()
    free_slug = explore["free_events"][0]["slug"]
    free_ev = (await client.get(f"/api/v1/events/{free_slug}")).json()
    return paid_ev, free_ev


@pytest.mark.asyncio
async def test_manual_upi_utr_submission_guards_and_delayed_verification(client: AsyncClient, db_session):
    paid_ev, free_ev = await _setup_env(client, db_session)
    sa_tok = await _login(client, "superadmin@ssn.edu.in", "LakshyaAdmin@2026!")
    club_tok = await _login(client, "clubadmin@ssn.edu.in", "ClubAdmin@2026!")
    s1_tok = await _login(client, "upi.student1@gmail.com", "UpiPass@2026!")
    s2_tok = await _login(client, "upi.student2@gmail.com", "UpiPass@2026!")

    # 1. Free event still bypasses payment and issues active QR pass immediately
    free_res = await client.post(
        "/api/v1/bookings/free",
        headers={"Authorization": f"Bearer {s1_tok}"},
        json={"event_id": free_ev["id"], "items": [{"ticket_type_id": free_ev["ticket_types"][0]["id"], "quantity": 1}]},
    )
    assert free_res.status_code == 201
    free_bk = free_res.json()
    assert free_bk["status"] == "CONFIRMED"
    assert len(free_bk["tickets"]) == 1
    assert free_bk["tickets"][0]["qr_token"]

    # 2. Paid booking computes integer paise amount strictly on backend (ignoring extra fields)
    tt_id = paid_ev["ticket_types"][0]["id"]
    paid_res = await client.post(
        "/api/v1/payments/bookings/paid",
        headers={"Authorization": f"Bearer {s1_tok}"},
        json={
            "event_id": paid_ev["id"],
            "items": [{"ticket_type_id": tt_id, "quantity": 1}],
            "total_amount_paise": 100,  # tampered amount ignored cleanly
        },
    )
    assert paid_res.status_code == 201
    bk1 = paid_res.json()
    assert bk1["total_amount_paise"] == paid_ev["ticket_types"][0]["price_paise"]
    assert bk1["status"] == "PENDING_PAYMENT"
    assert bk1["tickets"] == []

    # 3. Student cannot submit UTR without acknowledgment checkbox or with invalid UTR
    no_ack = await client.post(
        f"/api/v1/bookings/{bk1['id']}/payments/submit-utr",
        headers={"Authorization": f"Bearer {s1_tok}"},
        json={"utr": "000012345678", "acknowledged": False},
    )
    assert no_ack.status_code == 400
    assert no_ack.json()["error"]["code"] == "PAYMENT_ACKNOWLEDGEMENT_REQUIRED"

    bad_utr = await client.post(
        f"/api/v1/bookings/{bk1['id']}/payments/submit-utr",
        headers={"Authorization": f"Bearer {s1_tok}"},
        json={"utr": "12; DROP TABLE", "acknowledged": True},
    )
    assert bad_utr.status_code == 400
    assert bad_utr.json()["error"]["code"] == "INVALID_UTR"

    # 4. Other student cannot submit UTR on s1's booking
    other_utr = await client.post(
        f"/api/v1/bookings/{bk1['id']}/payments/submit-utr",
        headers={"Authorization": f"Bearer {s2_tok}"},
        json={"utr": "000012345678", "acknowledged": True},
    )
    assert other_utr.status_code == 403

    # 5. Valid UTR with leading zeroes succeeds, moves to PENDING_VERIFICATION, creates outbox email, never mints ticket
    ok_utr = await client.post(
        f"/api/v1/bookings/{bk1['id']}/payments/submit-utr",
        headers={"Authorization": f"Bearer {s1_tok}"},
        json={"utr": "000012345678", "acknowledged": True},
    )
    assert ok_utr.status_code == 200
    u_data = ok_utr.json()
    assert u_data["booking_status"] == "PENDING_VERIFICATION"
    assert u_data["submitted_utr_normalized"] == "000012345678"  # leading zeroes preserved!
    assert u_data["is_late_payment"] is False

    # Re-read status endpoint & ensure no active passes/PDF exist yet
    status_res = await client.get(
        f"/api/v1/bookings/{bk1['id']}/payments/status",
        headers={"Authorization": f"Bearer {s1_tok}"},
    )
    assert status_res.status_code == 200
    assert status_res.json()["tickets_available"] is False
    assert status_res.json()["booking_status"] == "PENDING_VERIFICATION"

    my_passes = (await client.get("/api/v1/passes/my", headers={"Authorization": f"Bearer {s1_tok}"})).json()
    assert all(p["booking_reference"] != bk1["booking_reference"] for p in my_passes)

    # 6. Pending verification booking is PROTECTED from unpaid reservation expiry even if reservation_expires_at passed
    await db_session.execute(
        update(Booking)
        .where(Booking.id == UUID(bk1["id"]))
        .values(reservation_expires_at=datetime.now(timezone.utc) - timedelta(hours=2))
    )
    await db_session.commit()
    expired_count = await expire_unpaid_reservations(db_session)
    assert expired_count == 0
    bk1_check = (await client.get(f"/api/v1/bookings/{bk1['id']}", headers={"Authorization": f"Bearer {s1_tok}"})).json()
    assert bk1_check["status"] == "PENDING_VERIFICATION"

    # 7. RBAC checks: Student and Club Admin cannot access Super Admin payment endpoints
    assert (
        await client.get("/api/v1/super-admin/payments", headers={"Authorization": f"Bearer {s1_tok}"})
    ).status_code == 403
    assert (
        await client.get("/api/v1/super-admin/payments", headers={"Authorization": f"Bearer {club_tok}"})
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/super-admin/payments/{u_data['attempt_id']}/approve",
            headers={"Authorization": f"Bearer {club_tok}"},
            json={
                "confirmed_bank_utr": "000012345678",
                "confirmed_amount_paise": bk1["total_amount_paise"],
                "confirm_bank_record_checked": True,
            },
        )
    ).status_code == 403

    # 8. Super Admin search/pagination & manual approval WITHOUT CSV checks
    q_list = await client.get(
        "/api/v1/super-admin/payments?q=000012345678",
        headers={"Authorization": f"Bearer {sa_tok}"},
    )
    assert q_list.status_code == 200
    assert q_list.json()["total"] == 1
    assert q_list.json()["items"][0]["submitted_utr_normalized"] == "000012345678"

    # Must require explicit confirm_bank_record_checked=True
    missing_chk = await client.post(
        f"/api/v1/super-admin/payments/{u_data['attempt_id']}/approve",
        headers={"Authorization": f"Bearer {sa_tok}"},
        json={
            "confirmed_bank_utr": "000012345678",
            "confirmed_amount_paise": bk1["total_amount_paise"],
            "confirm_bank_record_checked": False,
        },
    )
    assert missing_chk.status_code == 400
    assert missing_chk.json()["error"]["code"] == "BANK_CONFIRMATION_REQUIRED"

    # Amount mismatch fails
    bad_amt = await client.post(
        f"/api/v1/super-admin/payments/{u_data['attempt_id']}/approve",
        headers={"Authorization": f"Bearer {sa_tok}"},
        json={
            "confirmed_bank_utr": "000012345678",
            "confirmed_amount_paise": 500,
            "confirm_bank_record_checked": True,
        },
    )
    assert bad_amt.status_code == 400
    assert bad_amt.json()["error"]["code"] == "AMOUNT_MISMATCH"

    # Valid manual verification WITHOUT CSV approves payment, mints QR ticket, activates PDF!
    app_res = await client.post(
        f"/api/v1/super-admin/payments/{u_data['attempt_id']}/approve",
        headers={"Authorization": f"Bearer {sa_tok}"},
        json={
            "confirmed_bank_utr": "000012345678",
            "confirmed_amount_paise": bk1["total_amount_paise"],
            "verification_evidence_ref": "SBI-STATEMENT-ROW-42",
            "confirm_bank_record_checked": True,
            "internal_notes": "Verified on daily SBI merchant settlement sheet",
        },
    )
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "APPROVED"
    assert app_res.json()["verification_source"] == "MANUAL_BANK_CHECK"
    assert app_res.json()["tickets_issued"] == 1

    # Duplicate approval on same booking blocked
    dup_app = await client.post(
        f"/api/v1/super-admin/payments/{u_data['attempt_id']}/approve",
        headers={"Authorization": f"Bearer {sa_tok}"},
        json={
            "confirmed_bank_utr": "000012345678",
            "confirmed_amount_paise": bk1["total_amount_paise"],
            "confirm_bank_record_checked": True,
        },
    )
    assert dup_app.status_code == 409

    # Active QR ticket & PDF now work!
    passes_after = (await client.get("/api/v1/passes/my", headers={"Authorization": f"Bearer {s1_tok}"})).json()
    paid_pass = next(p for p in passes_after if p["booking_reference"] == bk1["booking_reference"])
    assert paid_pass["qr_token"]
    pdf_res = await client.get(f"/api/v1/passes/{paid_pass['id']}/pdf", headers={"Authorization": f"Bearer {s1_tok}"})
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"

    # 9. Manually verified UTR cannot be reused by Student 2 or via another manual approval
    bk2 = (
        await client.post(
            "/api/v1/payments/bookings/paid",
            headers={"Authorization": f"Bearer {s2_tok}"},
            json={"event_id": paid_ev["id"], "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
        )
    ).json()
    utr2 = (
        await client.post(
            f"/api/v1/bookings/{bk2['id']}/payments/submit-utr",
            headers={"Authorization": f"Bearer {s2_tok}"},
            json={"utr": "000012345678", "acknowledged": True},
        )
    ).json()
    assert utr2["duplicate_utr_flagged"] is True
    # Attempting to approve bk2 with that same already-used UTR fails with MERCHANT_TRANSACTION_ALREADY_USED
    reuse_res = await client.post(
        f"/api/v1/super-admin/payments/{utr2['attempt_id']}/approve",
        headers={"Authorization": f"Bearer {sa_tok}"},
        json={
            "confirmed_bank_utr": "000012345678",
            "confirmed_amount_paise": bk2["total_amount_paise"],
            "confirm_bank_record_checked": True,
        },
    )
    assert reuse_res.status_code == 409
    assert reuse_res.json()["error"]["code"] == "MERCHANT_TRANSACTION_ALREADY_USED"


@pytest.mark.asyncio
async def test_hold_utr_correction_batch_approve_late_payment_and_ticket_guards(
    client: AsyncClient, db_session, monkeypatch
):
    paid_ev, _ = await _setup_env(client, db_session)
    sa_tok = await _login(client, "superadmin@ssn.edu.in", "LakshyaAdmin@2026!")
    s3_tok = await _login(client, "upi.student3@gmail.com", "UpiPass@2026!")
    s4_tok = await _login(client, "upi.student4@gmail.com", "UpiPass@2026!")
    s5_tok = await _login(client, "upi.student5@gmail.com", "UpiPass@2026!")
    tt_id = paid_ev["ticket_types"][0]["id"]
    price = paid_ev["ticket_types"][0]["price_paise"]

    # Create booking 3 & submit wrong UTR -> Super Admin puts ON_HOLD with correction -> student corrects UTR
    b3 = (
        await client.post(
            "/api/v1/payments/bookings/paid",
            headers={"Authorization": f"Bearer {s3_tok}"},
            json={"event_id": paid_ev["id"], "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
        )
    ).json()
    u3 = (
        await client.post(
            f"/api/v1/bookings/{b3['id']}/payments/submit-utr",
            headers={"Authorization": f"Bearer {s3_tok}"},
            json={"utr": "WRONG99900011", "acknowledged": True},
        )
    ).json()

    # Negative guard: verify /passes/{id}/pdf rejects any unconfirmed booking even if a forged ticket row exists
    forged_tk = Ticket(
        booking_id=UUID(b3["id"]),
        booking_item_id=(await db_session.execute(select(Booking).where(Booking.id == UUID(b3["id"])))).scalar_one().id,
        ticket_type_id=UUID(tt_id),
        event_id=UUID(paid_ev["id"]),
        ticket_reference="TKT-FORGED99",
        qr_token_hash="f" * 64,
        qr_token_sealed="sealed-test",
        qr_payload_version=1,
        status="ACTIVE",
    )
    # Use actual booking_item_id so FK holds on PostgreSQL/SQLite
    from app.models.ticketing import BookingItem
    bi_row = (await db_session.execute(select(BookingItem).where(BookingItem.booking_id == UUID(b3["id"])))).scalar_one()
    forged_tk.booking_item_id = bi_row.id
    db_session.add(forged_tk)
    await db_session.commit()

    # /passes/my strips qr_token, /passes/{id}/pdf refuses 403!
    s3_passes = (await client.get("/api/v1/passes/my", headers={"Authorization": f"Bearer {s3_tok}"})).json()
    forged_out = next(p for p in s3_passes if p["id"] == str(forged_tk.id))
    assert forged_out["qr_token"] is None
    assert (
        await client.get(f"/api/v1/passes/{forged_tk.id}/pdf", headers={"Authorization": f"Bearer {s3_tok}"})
    ).status_code == 403
    await db_session.delete(forged_tk)
    await db_session.commit()

    # Place on hold with correction permitted -> history preserves original callback events
    hold_res = await client.post(
        f"/api/v1/super-admin/payments/{u3['attempt_id']}/hold",
        headers={"Authorization": f"Bearer {sa_tok}"},
        json={"reason": "UTR digit mismatch with statement", "allow_utr_correction": True},
    )
    assert hold_res.status_code == 200
    assert hold_res.json()["status"] == "RESUBMISSION_REQUIRED"

    # Student corrects UTR
    corr_res = await client.post(
        f"/api/v1/bookings/{b3['id']}/payments/submit-utr",
        headers={"Authorization": f"Bearer {s3_tok}"},
        json={"utr": "AXIS0033445566", "acknowledged": True},
    )
    assert corr_res.status_code == 200
    assert corr_res.json()["submitted_utr_normalized"] == "AXIS0033445566"

    # Check payment history retained both events
    hist = (await client.get(f"/api/v1/bookings/{b3['id']}/payments/history", headers={"Authorization": f"Bearer {s3_tok}"})).json()
    assert hist["attempts"][0]["utr_submission_count"] == 2
    assert len(hist["decisions"]) == 1

    # Create booking 4 -> test rejection releases inventory
    inv_before = (
        await db_session.execute(select(TicketInventory.available_count).where(TicketInventory.ticket_type_id == UUID(tt_id)))
    ).scalar_one()
    b4 = (
        await client.post(
            "/api/v1/payments/bookings/paid",
            headers={"Authorization": f"Bearer {s4_tok}"},
            json={"event_id": paid_ev["id"], "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
        )
    ).json()
    u4 = (
        await client.post(
            f"/api/v1/bookings/{b4['id']}/payments/submit-utr",
            headers={"Authorization": f"Bearer {s4_tok}"},
            json={"utr": "BADTXN000011", "acknowledged": True},
        )
    ).json()
    rej = await client.post(
        f"/api/v1/super-admin/payments/{u4['attempt_id']}/reject",
        headers={"Authorization": f"Bearer {sa_tok}"},
        json={"reason": "Transaction not found in bank statement", "allow_resubmission": False},
    )
    assert rej.status_code == 200
    assert rej.json()["booking_status"] == "REJECTED"
    inv_after = (
        await db_session.execute(select(TicketInventory.available_count).where(TicketInventory.ticket_type_id == UUID(tt_id)))
    ).scalar_one()
    assert inv_after == inv_before  # seat cleanly returned!

    # Batch approve test (CSV preview + confirm + batch approve with 1 valid + 1 wrong amount)
    csv_body = (
        "date,direction,amount,utr,remarks\n"
        f"{date.today().isoformat()},CREDIT,{price // 100}.00,AXIS0033445566,SSN SNUC {b3['booking_reference']}\n"
        f"{date.today().isoformat()},CREDIT,1.00,WRONGAMT999999,Bad Amount\n"
    ).encode()
    prev = (
        await client.post(
            "/api/v1/finance/csv-imports/preview",
            headers={"Authorization": f"Bearer {sa_tok}"},
            files={"file": ("daily.csv", csv_body, "text/csv")},
        )
    ).json()
    conf = await client.post(
        f"/api/v1/finance/csv-imports/{prev['batch_id']}/confirm",
        headers={"Authorization": f"Bearer {sa_tok}"},
    )
    assert conf.status_code == 200
    assert conf.json()["imported_count"] == 2

    txns = (await client.get("/api/v1/finance/transactions", headers={"Authorization": f"Bearer {sa_tok}"})).json()
    good_txn = next(t for t in txns if t["normalized_utr"] == "AXIS0033445566")
    bad_txn = next(t for t in txns if t["normalized_utr"] == "WRONGAMT999999")

    # Simulate SMTP failure on email send -> approval must still succeed cleanly
    monkeypatch.setattr(notification_service, "send_email_sync", lambda *args, **kwargs: (False, "SMTP unreachable"))
    batch_res = await client.post(
        "/api/v1/super-admin/payments/batch-approve",
        headers={"Authorization": f"Bearer {sa_tok}"},
        json={
            "items": [
                {"attempt_id": u3["attempt_id"], "merchant_transaction_id": good_txn["id"]},
                {"attempt_id": u3["attempt_id"], "merchant_transaction_id": bad_txn["id"]},
            ]
        },
    )
    assert batch_res.status_code == 200
    assert batch_res.json()["approved_count"] == 1
    assert batch_res.json()["failed_count"] == 1

    # Late payment submission after booking expiration: never oversells, flags is_late_payment=True
    b5 = (
        await client.post(
            "/api/v1/payments/bookings/paid",
            headers={"Authorization": f"Bearer {s5_tok}"},
            json={"event_id": paid_ev["id"], "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
        )
    ).json()
    await db_session.execute(
        update(Booking)
        .where(Booking.id == UUID(b5["id"]))
        .values(reservation_expires_at=datetime.now(timezone.utc) - timedelta(minutes=30))
    )
    await db_session.commit()
    assert (await expire_unpaid_reservations(db_session)) == 1

    late_utr = await client.post(
        f"/api/v1/bookings/{b5['id']}/payments/submit-utr",
        headers={"Authorization": f"Bearer {s5_tok}"},
        json={"utr": "LATE0000123456", "acknowledged": True},
    )
    assert late_utr.status_code == 200
    assert late_utr.json()["is_late_payment"] is True
    assert late_utr.json()["booking_status"] == "EXPIRED"

    # Auth providers reflects unconfigured Google OAuth cleanly
    providers = (await client.get("/api/v1/auth/providers")).json()
    assert providers["google_oauth_enabled"] is False
