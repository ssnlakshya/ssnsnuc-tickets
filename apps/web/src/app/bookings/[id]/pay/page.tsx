"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, Clock, Copy, ExternalLink, RefreshCw, ShieldCheck } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { ApiClientError, formatPaiseToInr } from "@ssnsnuc/api-client";
import type { BookingSummary } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";

export default function PaidCheckoutPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const qc = useQueryClient();
  const [copied, setCopied] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const { data: booking, isLoading } = useQuery<BookingSummary>({
    queryKey: ["booking-pay", params.id],
    queryFn: () => api.get<BookingSummary>(`/api/v1/bookings/${params.id}`),
  });

  const submitWithoutCallback = useMutation({
    mutationFn: async () => {
      if (!booking?.payment_attempt?.id) throw new Error("No active payment attempt");
      return api.post<{ message: string; booking_status: string }>(
        `/api/v1/payments/attempts/${booking.payment_attempt.id}/callback`,
        { submitted_without_callback: true, source_app: "student-web" }
      );
    },
    onSuccess: (res) => {
      setFeedback(res.message);
      setError(null);
      qc.invalidateQueries({ queryKey: ["booking-pay", params.id] });
    },
    onError: (err) => {
      setError(err instanceof ApiClientError ? err.message : "Could not record submission.");
    },
  });

  const retryMutation = useMutation({
    mutationFn: () => api.post(`/api/v1/payments/bookings/${params.id}/retry`),
    onSuccess: () => {
      setError(null);
      qc.invalidateQueries({ queryKey: ["booking-pay", params.id] });
    },
    onError: (err) => {
      setError(err instanceof ApiClientError ? err.message : "Could not initiate retry.");
    },
  });

  if (isLoading || !booking) {
    return <div className="h-80 animate-pulse rounded-3xl bg-[var(--surface)]" />;
  }

  const attempt = booking.payment_attempt;

  const copyUpi = async () => {
    if (!attempt?.merchant_upi_id) return;
    await navigator.clipboard.writeText(attempt.merchant_upi_id);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <Link href="/tickets" className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-400">
        <ArrowLeft className="h-4 w-4" /> My Tickets &amp; Bookings
      </Link>

      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-xl sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="text-xs font-bold uppercase tracking-wider text-indigo-400">
              Centralized SSN Lakshya Merchant UPI
            </div>
            <h1 className="mt-1 text-2xl font-black tracking-tight">{booking.event_title || "Paid Booking"}</h1>
            <div className="mt-1 font-mono text-xs text-[var(--text-secondary)]">
              Booking Ref: {booking.booking_reference}
            </div>
          </div>
          <div className="text-right">
            <div className="text-xs text-[var(--text-secondary)]">Payable Amount</div>
            <div className="text-2xl font-black text-emerald-400">{formatPaiseToInr(booking.total_amount_paise)}</div>
          </div>
        </div>

        {/* Status Banner — Never shows "Payment successful" before Finance approval */}
        <div className="mt-5 rounded-2xl border border-indigo-500/30 bg-indigo-500/10 p-4 text-sm">
          <div className="flex items-center gap-2 font-bold text-indigo-300">
            <Clock className="h-4 w-4 shrink-0" />
            Status: {booking.status.replace(/_/g, " ")}
          </div>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            {booking.status === "CONFIRMED"
              ? "Verified by SSN Lakshya Finance. Your digital QR passes are ready in My Tickets."
              : booking.status === "PENDING_VERIFICATION"
              ? "Payment submitted — Awaiting bank CSV reconciliation and Finance verification. Your seats remain reserved."
              : "Complete your UPI transfer using the official merchant details below. No UTR entry or screenshot upload is required."}
          </p>
        </div>

        {feedback && (
          <div className="mt-4 rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-3.5 text-sm text-emerald-300">
            {feedback}
          </div>
        )}
        {error && (
          <div className="mt-4 rounded-2xl border border-red-500/30 bg-red-500/10 p-3.5 text-sm text-red-400">
            {error}
          </div>
        )}

        {attempt && booking.status === "PENDING_PAYMENT" && (
          <div className="mt-6 grid gap-6 sm:grid-cols-12">
            {/* Scan QR on desktop or open UPI app on mobile */}
            <div className="flex flex-col items-center justify-center rounded-2xl border border-[var(--border)] bg-white p-5 text-zinc-950 sm:col-span-5">
              {attempt.upi_intent_uri ? <QRCodeSVG value={attempt.upi_intent_uri} size={156} level="M" /> : null}
              <div className="mt-3 text-center text-[11px] font-bold text-zinc-600">
                Scan with GPay, PhonePe, Paytm or BHIM
              </div>
            </div>

            <div className="flex flex-col justify-between space-y-4 sm:col-span-7">
              <div className="space-y-2 rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-4 text-xs">
                <div>
                  <span className="text-[var(--text-secondary)]">Merchant Name:</span>{" "}
                  <strong className="text-[var(--text-primary)]">{attempt.merchant_display_name}</strong>
                </div>
                <div className="flex items-center justify-between gap-2">
                  <div className="truncate">
                    <span className="text-[var(--text-secondary)]">UPI ID:</span>{" "}
                    <strong className="font-mono text-[var(--text-primary)]">{attempt.merchant_upi_id}</strong>
                  </div>
                  <button
                    type="button"
                    onClick={() => void copyUpi()}
                    className="inline-flex shrink-0 items-center gap-1 rounded-full border border-[var(--border)] px-2.5 py-1 text-[11px] font-semibold"
                  >
                    <Copy className="h-3 w-3" /> {copied ? "Copied" : "Copy"}
                  </button>
                </div>
                <div>
                  <span className="text-[var(--text-secondary)]">Attempt Ref:</span>{" "}
                  <span className="font-mono">{attempt.attempt_reference}</span>
                </div>
              </div>

              <div className="space-y-2.5">
                {attempt.upi_intent_uri && (
                  <a
                    href={attempt.upi_intent_uri}
                    className="flex min-h-[44px] w-full items-center justify-center gap-2 rounded-full border border-indigo-500/40 bg-indigo-500/15 px-5 py-2.5 text-sm font-bold text-indigo-300 transition hover:bg-indigo-500/25"
                  >
                    <ExternalLink className="h-4 w-4" />
                    Open Installed UPI App
                  </a>
                )}

                <button
                  type="button"
                  disabled={submitWithoutCallback.isPending}
                  onClick={() => submitWithoutCallback.mutate()}
                  className="flex min-h-[48px] w-full items-center justify-center gap-2 rounded-full bg-indigo-600 px-5 py-3 text-sm font-bold text-white transition hover:bg-indigo-500 disabled:opacity-60"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {submitWithoutCallback.isPending ? "Submitting..." : "I've Completed UPI Payment"}
                </button>

                {(attempt.status === "FAILED" || attempt.status === "CANCELLED") && (
                  <button
                    type="button"
                    disabled={retryMutation.isPending}
                    onClick={() => retryMutation.mutate()}
                    className="flex min-h-[40px] w-full items-center justify-center gap-2 rounded-full border border-[var(--border)] text-xs font-semibold"
                  >
                    <RefreshCw className="h-3.5 w-3.5" /> Generate Fresh UPI Intent
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

        {booking.status === "CONFIRMED" && (
          <button
            type="button"
            onClick={() => router.push("/tickets")}
            className="mt-6 flex min-h-[46px] w-full items-center justify-center gap-2 rounded-full bg-emerald-600 px-6 py-3 text-sm font-bold text-white"
          >
            <ShieldCheck className="h-4 w-4" /> View Confirmed QR Pass
          </button>
        )}
      </div>
    </div>
  );
}
