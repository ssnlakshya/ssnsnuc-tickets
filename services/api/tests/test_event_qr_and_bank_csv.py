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
async def test_event_specific_qr_and_admin_bank_csv_auto_reconciliation(client: AsyncClient, db_session):
    users = list((await db_session.execute(select(User))).scalars().all())
    await seed_dev_ecosystem(db_session, {u.email: u for u in users})
    await db_session.commit()

    acm_admin_token = await _login(client, "clubadmin@ssn.edu.in", "ClubAdmin@2026!")
    snuc_admin_token = await _login(client, "snucclub@snuchennai.edu.in", "ClubAdmin@2026!")
    student1_token = await _login(client, "student@ssn.edu.in", "Student@2026!")
    student2_token = await _login(client, "snucstudent@snuchennai.edu.in", "Student@2026!")
    member_token = await _login(client, "multimember@ssn.edu.in", "Member@2026!")

    orgs = (await client.get("/api/v1/organizations")).json()
    ssn_acm = next(o for o in orgs if o["slug"] == "ssn-acm")

    # 1. Club Admin creates paid event with Event-Specific Payment QR, UPI ID, and Instructions
    now = datetime.now(timezone.utc)
    create_res = await client.post(
        "/api/v1/events",
        headers={"Authorization": f"Bearer {acm_admin_token}"},
        json={
            "organization_id": ssn_acm["id"],
            "title": "ACM AI Summit Paid Pass",
            "payment_qr_url": "http://localhost:8000/static/uploads/event-qr/acm-summit-qr.png",
            "payment_upi_id": "acmsummit@okicici",
            "payment_instructions": "Pay via UPI and submit 12-digit UTR before 6 PM.",
            "start_at": (now + timedelta(days=2)).isoformat(),
            "end_at": (now + timedelta(days=2, hours=5)).isoformat(),
            "ticket_types": [{"name": "Delegate Pass", "price_paise": 29900, "total_capacity": 50}],
        },
    )
    assert create_res.status_code == 201
    ev = create_res.json()
    ev_id = ev["id"]
    assert ev["payment_qr_url"] == "http://localhost:8000/static/uploads/event-qr/acm-summit-qr.png"
    assert ev["payment_upi_id"] == "acmsummit@okicici"
    assert ev["status"] == "PUBLISHED"

    # Cross-club admin cannot edit or upload bank statement for ACM's event
    assert (
        await client.patch(
            f"/api/v1/events/{ev_id}",
            headers={"Authorization": f"Bearer {snuc_admin_token}"},
            json={"payment_upi_id": "attacker@upi"},
        )
    ).status_code == 403

    # Reload full detail with ticket_types (already directly published by Club Admin)
    detail = (await client.get(f"/api/v1/events/{ev_id}")).json()
    tier_id = detail["ticket_types"][0]["id"]

    # 2. Student 1 & Student 2 book paid tickets -> verify Student sees Event Payment QR & instructions
    b1 = (
        await client.post(
            "/api/v1/payments/bookings/paid",
            headers={"Authorization": f"Bearer {student1_token}"},
            json={"event_id": ev_id, "items": [{"ticket_type_id": tier_id, "quantity": 1}]},
        )
    ).json()
    st1 = (
        await client.get(
            f"/api/v1/bookings/{b1['id']}/payments/status",
            headers={"Authorization": f"Bearer {student1_token}"},
        )
    ).json()
    assert st1["expected_amount_paise"] == 29900
    assert st1["active_attempt"]["merchant_qr_url"] == "http://localhost:8000/static/uploads/event-qr/acm-summit-qr.png"
    assert st1["active_attempt"]["merchant_upi_id"] == "acmsummit@okicici"
    assert st1["active_attempt"]["payment_instructions"] == "Pay via UPI and submit 12-digit UTR before 6 PM."

    b2 = (
        await client.post(
            "/api/v1/payments/bookings/paid",
            headers={"Authorization": f"Bearer {student2_token}"},
            json={"event_id": ev_id, "items": [{"ticket_type_id": tier_id, "quantity": 1}]},
        )
    ).json()
    b3 = (
        await client.post(
            "/api/v1/payments/bookings/paid",
            headers={"Authorization": f"Bearer {member_token}"},
            json={"event_id": ev_id, "items": [{"ticket_type_id": tier_id, "quantity": 1}]},
        )
    ).json()

    # Submit UTRs -> bookings stay PENDING_VERIFICATION and NO QR ticket exists yet
    sub1 = await client.post(
        f"/api/v1/bookings/{b1['id']}/payments/submit-utr",
        headers={"Authorization": f"Bearer {student1_token}"},
        json={"utr": "UTRUNIQUE9001", "acknowledged": True},
    )
    assert sub1.status_code == 200
    assert sub1.json()["booking_status"] == "PENDING_VERIFICATION"

    sub2 = await client.post(
        f"/api/v1/bookings/{b2['id']}/payments/submit-utr",
        headers={"Authorization": f"Bearer {student2_token}"},
        json={"utr": "UTRWRONGAMT02", "acknowledged": True},
    )
    assert sub2.status_code == 200

    sub3 = await client.post(
        f"/api/v1/bookings/{b3['id']}/payments/submit-utr",
        headers={"Authorization": f"Bearer {member_token}"},
        json={"utr": "UTRDUPBATCH03", "acknowledged": True},
    )
    assert sub3.status_code == 200

    # Student 1 has zero active tickets for this event before bank CSV upload
    passes_before = (
        await client.get("/api/v1/passes/my", headers={"Authorization": f"Bearer {student1_token}"})
    ).json()
    assert not any(p["event_id"] == ev_id for p in passes_before)

    # 3. Cross-club Admin & Student blocked from uploading bank statement for ACM's event
    today_str = now.date().isoformat()
    csv_bytes = (
        "date,direction,amount,utr,remarks\n"
        f"{today_str},CREDIT,299.00,UTRUNIQUE9001,ACM Delegate Pass\n"
        f"{today_str},CREDIT,199.00,UTRWRONGAMT02,Short amount credit\n"
        f"{today_str},CREDIT,299.00,UTRDUPBATCH03,First dup row\n"
        f"{today_str},CREDIT,299.00,UTRDUPBATCH03,Duplicate UTR row\n"
        f"{today_str},CREDIT,299.00,UTRUNKNOWN999,Unmatched credit\n"
    ).encode("utf-8")

    assert (
        await client.post(
            f"/api/v1/events/{ev_id}/bank-statement",
            headers={"Authorization": f"Bearer {snuc_admin_token}"},
            files={"file": ("acm-bank.csv", csv_bytes, "text/csv")},
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/events/{ev_id}/bank-statement",
            headers={"Authorization": f"Bearer {student1_token}"},
            files={"file": ("acm-bank.csv", csv_bytes, "text/csv")},
        )
    ).status_code == 403

    # 4. Owning Club Admin uploads Bank Statement CSV -> auto-confirms ONLY UTRUNIQUE9001!
    reconcile_res = await client.post(
        f"/api/v1/events/{ev_id}/bank-statement",
        headers={"Authorization": f"Bearer {acm_admin_token}"},
        files={"file": ("acm-bank.csv", csv_bytes, "text/csv")},
    )
    assert reconcile_res.status_code == 200
    body = reconcile_res.json()
    assert body["auto_confirmed_count"] == 1
    assert body["auto_confirmed"][0]["booking_reference"] == b1["booking_reference"]
    assert body["auto_confirmed"][0]["utr"] == "UTRUNIQUE9001"
    assert body["auto_confirmed"][0]["amount_paise"] == 29900
    assert body["auto_confirmed"][0]["tickets_issued"] == 1

    # Mismatched amount & duplicate CSV UTR remain pending manual review; unknown credit tracked
    assert body["pending_manual_review_count"] == 2
    assert any("AMOUNT_MISMATCH" in item["reason"] for item in body["pending_manual_review"])
    assert any("DUPLICATE_UTR_IN_CSV" in item["reason"] for item in body["pending_manual_review"])
    assert body["unmatched_credits_count"] == 1

    # Verify Student 1 is now CONFIRMED and holds active gate-entry QR pass
    st1_after = (
        await client.get(
            f"/api/v1/bookings/{b1['id']}/payments/status",
            headers={"Authorization": f"Bearer {student1_token}"},
        )
    ).json()
    assert st1_after["booking_status"] == "CONFIRMED"
    assert st1_after["tickets_available"] is True

    # Inventory decreases by 1 ONLY after Student 1 is confirmed (remaining: 49, pending unconfirmed bookings stayed 0 deducted)
    ev_after = (await client.get(f"/api/v1/events/{ev_id}")).json()
    assert ev_after["ticket_types"][0]["available_count"] == 49

    passes_after = (
        await client.get("/api/v1/passes/my", headers={"Authorization": f"Bearer {student1_token}"})
    ).json()
    assert any(p["event_id"] == ev_id and p["qr_token"] for p in passes_after)

    # Verify Student 2 (wrong amount) & Student 3 (duplicate UTR) stayed PENDING_VERIFICATION
    for tok, bk in ((student2_token, b2), (member_token, b3)):
        st = (
            await client.get(
                f"/api/v1/bookings/{bk['id']}/payments/status",
                headers={"Authorization": f"Bearer {tok}"},
            )
        ).json()
        assert st["booking_status"] == "PENDING_VERIFICATION"

    # Re-uploading exact same CSV is rejected idempotently (409 DUPLICATE_CSV_FILE)
    dup_csv_res = await client.post(
        f"/api/v1/events/{ev_id}/bank-statement",
        headers={"Authorization": f"Bearer {acm_admin_token}"},
        files={"file": ("acm-bank.csv", csv_bytes, "text/csv")},
    )
    assert dup_csv_res.status_code == 409

    # 5. Indian bank statement format (Deposits (Cr), Withdrawals (Dr), Txn Date, Description with embedded UPI/<UTR>/<Name>)
    indian_ev_res = await client.post(
        "/api/v1/events",
        headers={"Authorization": f"Bearer {acm_admin_token}"},
        json={
            "organization_id": ssn_acm["id"],
            "title": "Code With Comali INR 1 Pass",
            "payment_qr_url": "http://localhost:8000/static/uploads/event-qr/comali-qr.png",
            "start_at": (now + timedelta(days=3)).isoformat(),
            "end_at": (now + timedelta(days=3, hours=3)).isoformat(),
            "ticket_types": [{"name": "General Entry", "price_paise": 100, "total_capacity": 10}],
        },
    )
    assert indian_ev_res.status_code == 201
    iev = indian_ev_res.json()
    iev_id = iev["id"]
    idetail = (await client.get(f"/api/v1/events/{iev_id}")).json()
    itier_id = idetail["ticket_types"][0]["id"]

    # Two students pay Rs 1 and submit UTRs present inside bank Description lines
    ib1 = (
        await client.post(
            "/api/v1/payments/bookings/paid",
            headers={"Authorization": f"Bearer {student1_token}"},
            json={"event_id": iev_id, "items": [{"ticket_type_id": itier_id, "quantity": 1}]},
        )
    ).json()
    await client.post(
        f"/api/v1/bookings/{ib1['id']}/payments/submit-utr",
        headers={"Authorization": f"Bearer {student1_token}"},
        json={"utr": "671113075124", "acknowledged": True},
    )

    indian_csv = (
        "S.No,Txn Date,Value Date,Description,Cheque No,Withdrawals (Dr),Deposits (Cr),Balance (INR)\n"
        "1,11/12/2026 17:00:04,11/12/2026,UPI/671113075124/Mr Sathiya Priyan R,,,1.0,2789.11\n"
        "2,05/12/2026 19:29:42,05/12/2026,UPI/633914481550/Mr GOKUL RAM SB,,,500.0,2788.11\n"
        "3,04/12/2026 10:00:00,04/12/2026,UPI/998877665544/Later Student,,,1.0,2789.11\n"
    ).encode()

    irec = await client.post(
        f"/api/v1/events/{iev_id}/bank-statement",
        headers={"Authorization": f"Bearer {acm_admin_token}"},
        files={"file": ("account_statement_transactions.csv", indian_csv, "text/csv")},
    )
    assert irec.status_code == 200
    irec_body = irec.json()
    assert irec_body["auto_confirmed_count"] == 1
    assert irec_body["auto_confirmed"][0]["utr"] == "671113075124"
    assert len(irec_body["auto_confirmed"][0]["ticket_references"]) == 1

    # Row 3 (UTR 998877665544, Rs 1.0) arrived in CSV before Student 2 submitted UTR; once submitted, Re-Match confirms it!
    ib2 = (
        await client.post(
            "/api/v1/payments/bookings/paid",
            headers={"Authorization": f"Bearer {student2_token}"},
            json={"event_id": iev_id, "items": [{"ticket_type_id": itier_id, "quantity": 1}]},
        )
    ).json()
    await client.post(
        f"/api/v1/bookings/{ib2['id']}/payments/submit-utr",
        headers={"Authorization": f"Bearer {student2_token}"},
        json={"utr": "998877665544", "acknowledged": True},
    )

    rematch_res = await client.post(
        f"/api/v1/events/{iev_id}/reconcile-existing",
        headers={"Authorization": f"Bearer {acm_admin_token}"},
    )
    assert rematch_res.status_code == 200
    assert rematch_res.json()["auto_confirmed_count"] == 1
    assert rematch_res.json()["auto_confirmed"][0]["utr"] == "998877665544"

    # Both bookings confirmed & 2 seats deducted (10 -> 8)
    iev_after = (await client.get(f"/api/v1/events/{iev_id}")).json()
    assert iev_after["ticket_types"][0]["available_count"] == 8
