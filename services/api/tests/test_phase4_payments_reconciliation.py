from datetime import datetime, timedelta, timezone
from uuid import UUID
import pytest
from httpx import AsyncClient
from sqlalchemy import select, update

from app.core.rbac_constants import ROLE_STUDENT
from app.core.security import hash_password
from app.models.event import TicketInventory
from app.models.identity import User, UserProfile
from app.models.ticketing import Booking
from app.scripts.seed_dev import seed_dev_ecosystem
from app.services.merchant_service import get_active_merchant_config
from app.services.rbac_service import assign_role_to_user


async def _login(client: AsyncClient, email: str, password: str) -> str:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return res.json()["access_token"]


async def _setup_paid_event_and_students(client: AsyncClient, db_session):
    users = list((await db_session.execute(select(User))).scalars().all())
    await seed_dev_ecosystem(db_session, {u.email: u for u in users})
    await get_active_merchant_config(db_session)

    # Extra student accounts
    for i in range(1, 5):
        email = f"payer{i}@ssn.edu.in"
        if not (await db_session.execute(select(User).where(User.email == email))).scalar_one_or_none():
            u = User(email=email, password_hash=hash_password("PayPass@2026!"), is_email_verified=True, is_active=True)
            db_session.add(u)
            await db_session.flush()
            db_session.add(UserProfile(user_id=u.id, full_name=f"Payer {i}", institution="SSN"))
            await assign_role_to_user(db_session, user_id=u.id, role_name=ROLE_STUDENT, assigned_by=None)
    await db_session.commit()

    detail = (await client.get("/api/v1/events/system-design-bootcamp")).json()
    return detail


@pytest.mark.asyncio
async def test_merchant_config_reauth_and_upi_callback_variants(client: AsyncClient, db_session):
    detail = await _setup_paid_event_and_students(client, db_session)
    sa_token = await _login(client, "superadmin@ssn.edu.in", "LakshyaAdmin@2026!")
    club_token = await _login(client, "clubadmin@ssn.edu.in", "ClubAdmin@2026!")
    s1 = await _login(client, "payer1@ssn.edu.in", "PayPass@2026!")
    s2 = await _login(client, "payer2@ssn.edu.in", "PayPass@2026!")
    s3 = await _login(client, "payer3@ssn.edu.in", "PayPass@2026!")

    # Club admin cannot update merchant config; Super Admin requires X-Reauth-Password
    assert (
        await client.put(
            "/api/v1/payments/merchant",
            headers={"Authorization": f"Bearer {club_token}"},
            json={"merchant_display_name": "Club UPI", "merchant_upi_id": "club@okicici"},
        )
    ).status_code == 403

    assert (
        await client.put(
            "/api/v1/payments/merchant",
            headers={"Authorization": f"Bearer {sa_token}"},
            json={"merchant_display_name": "SSN Lakshya Official", "merchant_upi_id": "lakshya.official@sbi"},
        )
    ).status_code == 403

    updated_m = await client.put(
        "/api/v1/payments/merchant",
        headers={"Authorization": f"Bearer {sa_token}", "X-Reauth-Password": "LakshyaAdmin@2026!"},
        json={
            "merchant_display_name": "SSN Lakshya Official",
            "merchant_upi_id": "lakshya.official@sbi",
            "environment": "DEVELOPMENT",
        },
    )
    assert updated_m.status_code == 200
    assert updated_m.json()["version"] == 2

    tt_id = detail["ticket_types"][0]["id"]  # price 14900 paise (Rs 149.00)
    event_id = detail["id"]

    # Club admin CAN create a paid event without uploading QR first, then add/edit the QR scan anytime;
    # student paid booking is blocked until the event's QR is uploaded (no central merchant fallback).
    orgs = (await client.get("/api/v1/organizations")).json()
    ssn_acm = next(o for o in orgs if o["slug"] == "ssn-acm")
    no_qr_paid = await client.post(
        "/api/v1/events",
        headers={"Authorization": f"Bearer {club_token}"},
        json={
            "organization_id": ssn_acm["id"],
            "title": "Paid Workshop Pending QR Upload",
            "start_at": (datetime.now(timezone.utc) + timedelta(days=6)).isoformat(),
            "end_at": (datetime.now(timezone.utc) + timedelta(days=6, hours=2)).isoformat(),
            "ticket_types": [{"name": "Standard", "price_paise": 19900, "total_capacity": 50}],
        },
    )
    assert no_qr_paid.status_code == 201
    no_qr_ev = (await client.get(f"/api/v1/events/{no_qr_paid.json()['id']}")).json()
    no_qr_book = await client.post(
        "/api/v1/payments/bookings/paid",
        headers={"Authorization": f"Bearer {s1}"},
        json={"event_id": no_qr_ev["id"], "items": [{"ticket_type_id": no_qr_ev["ticket_types"][0]["id"], "quantity": 1}]},
    )
    assert no_qr_book.status_code == 400
    assert no_qr_book.json()["error"]["code"] == "EVENT_PAYMENT_QR_MISSING"

    # Admin uses Edit event to upload/attach the Event Payment QR scan afterward
    patched_qr = await client.patch(
        f"/api/v1/events/{no_qr_ev['id']}",
        headers={"Authorization": f"Bearer {club_token}"},
        json={
            "payment_qr_url": "http://localhost:8000/static/uploads/event-qr/edited-qr.png",
            "payment_upi_id": "edited.club@okicici",
        },
    )
    assert patched_qr.status_code == 200
    assert patched_qr.json()["payment_qr_url"] == "http://localhost:8000/static/uploads/event-qr/edited-qr.png"

    # 1. Paid booking strictly uses Event-Specific Payment QR & UPI ID + exact integer amount
    initial_avail = (await client.get(f"/api/v1/events/{event_id}")).json()["ticket_types"][0]["available_count"]
    b1_res = await client.post(
        "/api/v1/payments/bookings/paid",
        headers={"Authorization": f"Bearer {s1}"},
        json={"event_id": event_id, "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
    )
    assert b1_res.status_code == 201
    b1 = b1_res.json()
    att1 = b1["payment_attempt"]
    assert att1["merchant_qr_url"] == detail["payment_qr_url"]
    assert "pa=ssnacm.workshops@sbi" in att1["upi_intent_uri"]
    assert "am=149.00" in att1["upi_intent_uri"]
    assert b1["status"] == "PENDING_PAYMENT"
    assert b1["tickets"] == []

    # Inventory count does NOT decrease before confirmed payment
    avail_after_init = (await client.get(f"/api/v1/events/{event_id}")).json()["ticket_types"][0]["available_count"]
    assert avail_after_init == initial_avail

    # One person CAN book multiple paid bookings one-by-one (even while earlier booking is unpaid/pending)
    b1_second = await client.post(
        "/api/v1/payments/bookings/paid",
        headers={"Authorization": f"Bearer {s1}"},
        json={"event_id": event_id, "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
    )
    assert b1_second.status_code == 201
    assert b1_second.json()["id"] != b1["id"]
    avail_after_second = (await client.get(f"/api/v1/events/{event_id}")).json()["ticket_types"][0]["available_count"]
    assert avail_after_second == initial_avail

    # Review booking status endpoint returns full event + buyer + ticket item summary for District review UI
    st1_res = await client.get(
        f"/api/v1/bookings/{b1['id']}/payments/status",
        headers={"Authorization": f"Bearer {s1}"},
    )
    assert st1_res.status_code == 200
    st1 = st1_res.json()
    assert st1["event_title"] == detail["title"]
    assert st1["buyer_email"] == "payer1@ssn.edu.in"
    assert len(st1["items"]) == 1
    assert st1["active_attempt"]["merchant_qr_url"] == detail["payment_qr_url"]

    # 2. Callback with transaction reference -> NEVER confirms booking!
    cb1 = await client.post(
        f"/api/v1/payments/attempts/{att1['id']}/callback",
        headers={"Authorization": f"Bearer {s1}"},
        json={"source_app": "GPay", "status": "SUCCESS", "txn_ref": "UTR 4123 9988 7766"},
    )
    assert cb1.status_code == 200
    assert cb1.json()["booking_status"] == "PENDING_VERIFICATION"
    assert cb1.json()["payment_status"] == "AWAITING_RECONCILIATION"

    # 7. Duplicate callback ignored idempotently
    cb1_dup = await client.post(
        f"/api/v1/payments/attempts/{att1['id']}/callback",
        headers={"Authorization": f"Bearer {s1}"},
        json={"source_app": "GPay", "status": "SUCCESS", "txn_ref": "UTR 4123 9988 7766"},
    )
    assert cb1_dup.status_code == 200
    assert cb1_dup.json()["processing_status"] == "IGNORED_DUPLICATE"

    # 3. Callback with limited status-only fields (no UTR)
    b2 = (
        await client.post(
            "/api/v1/payments/bookings/paid",
            headers={"Authorization": f"Bearer {s2}"},
            json={"event_id": event_id, "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
        )
    ).json()
    att2 = b2["payment_attempt"]
    cb2 = await client.post(
        f"/api/v1/payments/attempts/{att2['id']}/callback",
        headers={"Authorization": f"Bearer {s2}"},
        json={"source_app": "PhonePe", "status": "SUCCESS"},
    )
    assert cb2.status_code == 200
    assert cb2.json()["booking_status"] == "PENDING_VERIFICATION"

    # 4, 5, 6. Cancellation, Failure, Retry, and Submission without callback
    b3 = (
        await client.post(
            "/api/v1/payments/bookings/paid",
            headers={"Authorization": f"Bearer {s3}"},
            json={"event_id": event_id, "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
        )
    ).json()
    att3 = b3["payment_attempt"]

    cb_cancel = await client.post(
        f"/api/v1/payments/attempts/{att3['id']}/callback",
        headers={"Authorization": f"Bearer {s3}"},
        json={"status": "CANCELLED"},
    )
    assert cb_cancel.json()["payment_status"] == "CANCELLED"
    assert cb_cancel.json()["booking_status"] == "PENDING_PAYMENT"

    retry1 = await client.post(
        f"/api/v1/payments/bookings/{b3['id']}/retry",
        headers={"Authorization": f"Bearer {s3}"},
    )
    assert retry1.status_code == 200
    att3_retry = retry1.json()
    cb_fail = await client.post(
        f"/api/v1/payments/attempts/{att3_retry['id']}/callback",
        headers={"Authorization": f"Bearer {s3}"},
        json={"status": "FAILURE"},
    )
    assert cb_fail.json()["payment_status"] == "FAILED"

    retry2 = (
        await client.post(
            f"/api/v1/payments/bookings/{b3['id']}/retry",
            headers={"Authorization": f"Bearer {s3}"},
        )
    ).json()
    cb_no_utr = await client.post(
        f"/api/v1/payments/attempts/{retry2['id']}/callback",
        headers={"Authorization": f"Bearer {s3}"},
        json={"submitted_without_callback": True},
    )
    assert cb_no_utr.json()["payment_status"] == "AWAITING_RECONCILIATION"
    assert cb_no_utr.json()["booking_status"] == "PENDING_VERIFICATION"

    # 8. Unmatched / invalid attempt callback stored safely
    unmatched = await client.post(
        "/api/v1/payments/callbacks/unmatched",
        headers={"Authorization": f"Bearer {s1}"},
        json={"attempt_reference": "ATT-DOESNOTEXIST", "raw_query": "malformed%%%"},
    )
    assert unmatched.status_code == 200
    assert unmatched.json()["processing_status"] == "UNMATCHED_ATTEMPT"


@pytest.mark.asyncio
async def test_csv_reconciliation_approval_guards_late_payment_and_refunds(client: AsyncClient, db_session):
    detail = await _setup_paid_event_and_students(client, db_session)
    fin_token = await _login(client, "finance@ssn.edu.in", "FinanceTeam@2026!")
    s1 = await _login(client, "payer1@ssn.edu.in", "PayPass@2026!")
    s2 = await _login(client, "payer2@ssn.edu.in", "PayPass@2026!")
    s3 = await _login(client, "payer3@ssn.edu.in", "PayPass@2026!")
    s4 = await _login(client, "payer4@ssn.edu.in", "PayPass@2026!")

    tt_id = detail["ticket_types"][0]["id"]  # Rs 149.00 = 14900 paise
    event_id = detail["id"]

    # Create 3 paid bookings (b1 with UTR, b2 without UTR same amount -> ambiguous, b3 expired/late)
    b1 = (
        await client.post(
            "/api/v1/payments/bookings/paid",
            headers={"Authorization": f"Bearer {s1}"},
            json={"event_id": event_id, "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
        )
    ).json()
    att1 = b1["payment_attempt"]
    await client.post(
        f"/api/v1/payments/attempts/{att1['id']}/callback",
        headers={"Authorization": f"Bearer {s1}"},
        json={"source_app": "GPay", "status": "SUCCESS", "txn_ref": "429001122334"},
    )

    b2 = (
        await client.post(
            "/api/v1/payments/bookings/paid",
            headers={"Authorization": f"Bearer {s2}"},
            json={"event_id": event_id, "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
        )
    ).json()
    att2 = b2["payment_attempt"]
    await client.post(
        f"/api/v1/payments/attempts/{att2['id']}/callback",
        headers={"Authorization": f"Bearer {s2}"},
        json={"submitted_without_callback": True},
    )

    # b3 expires before callback -> late payment
    b3 = (
        await client.post(
            "/api/v1/payments/bookings/paid",
            headers={"Authorization": f"Bearer {s3}"},
            json={"event_id": event_id, "items": [{"ticket_type_id": tt_id, "quantity": 1}]},
        )
    ).json()
    att3 = b3["payment_attempt"]
    await db_session.execute(
        update(Booking)
        .where(Booking.id == UUID(b3["id"]))
        .values(reservation_expires_at=datetime.now(timezone.utc) - timedelta(minutes=5))
    )
    await db_session.commit()
    exp_res = await client.post(
        "/api/v1/finance/reservations/expire-overdue",
        headers={"Authorization": f"Bearer {fin_token}"},
    )
    assert exp_res.json()["expired_bookings"] == 1

    # 10. Callback after booking expiry -> LATE_AFTER_EXPIRY
    late_cb = await client.post(
        f"/api/v1/payments/attempts/{att3['id']}/callback",
        headers={"Authorization": f"Bearer {s3}"},
        json={"status": "SUCCESS", "txn_ref": "LATE99887766"},
    )
    assert late_cb.json()["processing_status"] == "LATE_AFTER_EXPIRY"

    # 12 & 13. Invalid CSV format & missing columns
    bad_ext = await client.post(
        "/api/v1/finance/csv-imports/preview",
        headers={"Authorization": f"Bearer {fin_token}"},
        files={"file": ("statement.txt", b"not csv", "text/plain")},
    )
    assert bad_ext.status_code == 400

    missing_cols = await client.post(
        "/api/v1/finance/csv-imports/preview",
        headers={"Authorization": f"Bearer {fin_token}"},
        files={"file": ("bad.csv", b"foo,bar\n1,2\n", "text/csv")},
    )
    assert missing_cols.status_code == 400
    assert missing_cols.json()["error"]["code"] == "MISSING_CSV_COLUMNS"

    # 11, 15, 16, 17, 18, 19, 20. Upload valid CSV covering:
    # - Exact UTR match (429001122334, Rs 149.00)
    # - Duplicate UTR row inside same CSV
    # - Amount mismatch row (Rs 100.00)
    # - Missing UTR row (Rs 149.00 -> ambiguous/no ref)
    # - Unmatched amount row (Rs 999.00)
    # - Late payment exact UTR row (LATE99887766, Rs 149.00)
    csv_body = (
        "date,direction,amount,utr,remarks,bank_txn_id\n"
        "2026-12-09,CREDIT,149.00,429001122334,UPI/GPay,BTXN1\n"
        "2026-12-09,CREDIT,149.00,429001122334,UPI/GPay Duplicate,BTXN1\n"
        "2026-12-09,CREDIT,100.00,MISMATCH111,Wrong amount,BTXN2\n"
        "2026-12-09,CREDIT,149.00,,No UTR same amount,BTXN3\n"
        "2026-12-09,CREDIT,999.00,UNMATCHED999,Random credit,BTXN4\n"
        "2026-12-09,CREDIT,149.00,LATE99887766,Late transfer,BTXN5\n"
    ).encode("utf-8")

    prev = await client.post(
        "/api/v1/finance/csv-imports/preview",
        headers={"Authorization": f"Bearer {fin_token}"},
        files={"file": ("bank_dec.csv", csv_body, "text/csv")},
    )
    assert prev.status_code == 200
    prev_data = prev.json()
    assert prev_data["valid_rows"] == 5
    assert prev_data["duplicate_rows"] == 1
    batch_id = prev_data["batch_id"]

    conf = await client.post(
        f"/api/v1/finance/csv-imports/{batch_id}/confirm",
        headers={"Authorization": f"Bearer {fin_token}"},
    )
    assert conf.status_code == 200
    assert conf.json()["imported_count"] == 5

    # 14. Duplicate CSV upload rejected
    dup_csv = await client.post(
        "/api/v1/finance/csv-imports/preview",
        headers={"Authorization": f"Bearer {fin_token}"},
        files={"file": ("bank_dec.csv", csv_body, "text/csv")},
    )
    assert dup_csv.status_code == 409
    assert dup_csv.json()["error"]["code"] == "DUPLICATE_CSV_FILE"

    # Verify b1 is STILL PENDING_VERIFICATION (CSV match NEVER auto-approves!)
    b1_after_csv = (await client.get(f"/api/v1/bookings/{b1['id']}", headers={"Authorization": f"Bearer {s1}"})).json()
    assert b1_after_csv["status"] == "PENDING_VERIFICATION"
    assert b1_after_csv["tickets"] == []

    # Check queue shows STRONG suggestion for att1 & AMBIGUOUS for att2
    queue = (await client.get("/api/v1/finance/queue", headers={"Authorization": f"Bearer {fin_token}"})).json()
    q1 = next(item for item in queue if item["attempt_id"] == att1["id"])
    assert any(c["match_tier"] == "STRONG" for c in q1["candidates"])
    strong_txn_id = next(c["merchant_transaction_id"] for c in q1["candidates"] if c["match_tier"] == "STRONG")

    q2 = next(item for item in queue if item["attempt_id"] == att2["id"])
    assert any(c["match_tier"] == "AMBIGUOUS" for c in q2["candidates"])

    # 17. Amount mismatch rejected during approval
    txns = (await client.get("/api/v1/finance/transactions", headers={"Authorization": f"Bearer {fin_token}"})).json()
    mismatch_txn = next(t for t in txns if t["amount_paise"] == 10000)
    bad_amt = await client.post(
        f"/api/v1/finance/verifications/{att1['id']}/approve",
        headers={"Authorization": f"Bearer {fin_token}"},
        json={"merchant_transaction_id": mismatch_txn["id"]},
    )
    assert bad_amt.status_code == 400
    assert bad_amt.json()["error"]["code"] == "AMOUNT_MISMATCH"

    # 23. Finance approves b1 -> CONFIRMED & mints QR ticket!
    appr1 = await client.post(
        f"/api/v1/finance/verifications/{att1['id']}/approve",
        headers={"Authorization": f"Bearer {fin_token}"},
        json={"merchant_transaction_id": strong_txn_id, "internal_notes": "Verified HDFC statement"},
    )
    assert appr1.status_code == 200
    assert appr1.json()["tickets_issued"] == 1

    b1_confirmed = (await client.get(f"/api/v1/bookings/{b1['id']}", headers={"Authorization": f"Bearer {s1}"})).json()
    assert b1_confirmed["status"] == "CONFIRMED"
    assert len(b1_confirmed["tickets"]) == 1

    # 24. Duplicate approval on same booking + same txn is idempotent; different txn returns 409
    appr1_dup = await client.post(
        f"/api/v1/finance/verifications/{att1['id']}/approve",
        headers={"Authorization": f"Bearer {fin_token}"},
        json={"merchant_transaction_id": strong_txn_id},
    )
    assert appr1_dup.status_code == 200
    assert appr1_dup.json()["idempotent"] is True

    # 25. Attempt to reuse same merchant transaction for b2 -> BLOCKED!
    reuse_txn = await client.post(
        f"/api/v1/finance/verifications/{att2['id']}/approve",
        headers={"Authorization": f"Bearer {fin_token}"},
        json={"merchant_transaction_id": strong_txn_id},
    )
    assert reuse_txn.status_code == 409
    assert reuse_txn.json()["error"]["code"] == "MERCHANT_TRANSACTION_ALREADY_USED"

    # 21 & 22. Manual match on att2 + Finance rejection releases inventory
    no_utr_txn = next(t for t in txns if t["bank_txn_id"] == "BTXN3")
    mm = await client.post(
        f"/api/v1/finance/verifications/{att2['id']}/manual-match",
        headers={"Authorization": f"Bearer {fin_token}"},
        json={"merchant_transaction_id": no_utr_txn["id"]},
    )
    assert mm.status_code == 200
    rej = await client.post(
        f"/api/v1/finance/verifications/{att2['id']}/reject",
        headers={"Authorization": f"Bearer {fin_token}"},
        json={"reason": "Unverified sender mismatch", "allow_resubmission": False},
    )
    assert rej.status_code == 200
    assert rej.json()["booking_status"] == "REJECTED"

    # 26. Late payment approval: succeeds when inventory available; fails with refund-required if 0 available
    late_txn = next(t for t in txns if t["normalized_utr"] == "LATE99887766")
    # Exhaust remaining inventory temporarily to test sold-out late payment guard
    await db_session.execute(
        update(TicketInventory).where(TicketInventory.ticket_type_id == UUID(tt_id)).values(available_count=0, confirmed_count=150)
    )
    await db_session.commit()
    late_no_inv = await client.post(
        f"/api/v1/finance/verifications/{att3['id']}/approve",
        headers={"Authorization": f"Bearer {fin_token}"},
        json={"merchant_transaction_id": late_txn["id"]},
    )
    assert late_no_inv.status_code == 409
    assert late_no_inv.json()["error"]["code"] == "LATE_PAYMENT_NO_INVENTORY_REFUND_REQUIRED"

    # 27. Refund workflow on confirmed b1 -> revokes ticket & completes with refund_utr
    ref_req = await client.post(
        "/api/v1/payments/refunds/request",
        headers={"Authorization": f"Bearer {s1}"},
        json={"booking_id": b1["id"], "refund_amount_paise": 14900, "reason": "Unable to attend"},
    )
    assert ref_req.status_code == 200
    refund_id = ref_req.json()["id"]

    # Completing refund without UTR fails
    no_utr_ref = await client.post(
        f"/api/v1/finance/refunds/{refund_id}/process",
        headers={"Authorization": f"Bearer {fin_token}"},
        json={"status": "COMPLETED"},
    )
    assert no_utr_ref.status_code == 400

    done_ref = await client.post(
        f"/api/v1/finance/refunds/{refund_id}/process",
        headers={"Authorization": f"Bearer {fin_token}"},
        json={"status": "COMPLETED", "refund_utr": "REFUND889900", "notes": "Sent via NEFT"},
    )
    assert done_ref.status_code == 200
    assert done_ref.json()["status"] == "COMPLETED"

    b1_refunded = (await client.get(f"/api/v1/bookings/{b1['id']}", headers={"Authorization": f"Bearer {s1}"})).json()
    assert b1_refunded["status"] == "REFUNDED"
    assert b1_refunded["tickets"][0]["status"] == "REVOKED"
