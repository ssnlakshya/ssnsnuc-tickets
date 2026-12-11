"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Copy,
  ExternalLink,
  RefreshCw,
  ShieldCheck,
  Smartphone,
  Ticket,
  XCircle,
} from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { ApiClientError, formatPaiseToInr } from "@ssnsnuc/api-client";
import type { BookingPaymentStatus, BookingSummary, SubmitUtrResponse } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/ToastProvider";

export default function BookingPaymentPage() {
  const params = useParams<{ id: string }>();
  const qc = useQueryClient();
  const { user } = useAuth();
  const { pushToast } = useToast();

  const [utrInput, setUtrInput] = useState("");
  const [acknowledged, setAcknowledged] = useState(false);
  const [sourceApp, setSourceApp] = useState("UPI_APP");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data: booking, isLoading: loadingBooking } = useQuery<BookingSummary>({
    queryKey: ["booking-detail", params.id],
    queryFn: () => api.get<BookingSummary>(`/api/v1/bookings/${params.id}`),
    enabled: Boolean(user),
  });

  const {
    data: paymentStatus,
    isLoading: loadingStatus,
    isFetching: refreshingStatus,
    refetch: refetchStatus,
  } = useQuery<BookingPaymentStatus>({
    queryKey: ["booking-payment-status", params.id],
    queryFn: () => api.get<BookingPaymentStatus>(`/api/v1/bookings/${params.id}/payments/status`),
    enabled: Boolean(user),
    refetchOnWindowFocus: true,
    refetchInterval: (query) => {
      const st = query.state.data;
      if (!st || st.terminal) return false;
      return st.booking_status === "PENDING_VERIFICATION" ? 12_000 : false;
    },
  });

  const submitUtrMutation = useMutation({
    mutationFn: () =>
      api.post<SubmitUtrResponse>(`/api/v1/bookings/${params.id}/payments/submit-utr`, {
        utr: utrInput.trim(),
        acknowledged,
        source_app: sourceApp,
      }),
    onSuccess: (res) => {
      setErrorMsg(null);
      setUtrInput("");
      setAcknowledged(false);
      pushToast({
        title: "Payment reference submitted",
        description: res.message,
        tone: "success",
      });
      qc.invalidateQueries({ queryKey: ["booking-detail", params.id] });
      qc.invalidateQueries({ queryKey: ["booking-payment-status", params.id] });
      qc.invalidateQueries({ queryKey: ["my-bookings"] });
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Could not submit your UTR. Please double-check it.");
    },
  });

  const copyText = async (label: string, text: string) => {
    await navigator.clipboard.writeText(text);
    pushToast({ title: `${label} copied`, description: text, tone: "info" });
  };

  if (!user) {
    return (
      <div className="mx-auto max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
        <h1 className="text-xl font-bold">Sign in to complete payment</h1>
        <Link href={`/login?redirect=/bookings/${params.id}/pay`} className="mt-4 inline-block rounded-full bg-[var(--accent)] px-6 py-2.5 text-sm font-bold text-white">
          Sign in
        </Link>
      </div>
    );
  }

  if (loadingBooking || loadingStatus) {
    return <div className="mx-auto h-80 max-w-4xl animate-pulse rounded-3xl bg-[var(--surface)]" />;
  }

  if (!booking || !paymentStatus) {
    return (
      <div className="mx-auto max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
        <p className="font-bold">Booking not found</p>
        <Link href="/tickets" className="mt-4 inline-block text-sm font-semibold text-[var(--accent)]">
          Back to My Tickets
        </Link>
      </div>
    );
  }

  const attempt = paymentStatus.active_attempt || booking.payment_attempt;
  const amountText = `${(paymentStatus.expected_amount_paise / 100).toFixed(2)}`;
  const isConfirmed = paymentStatus.booking_status === "CONFIRMED";
  const isPendingVerif = paymentStatus.booking_status === "PENDING_VERIFICATION";
  const isRejected = paymentStatus.booking_status === "REJECTED";
  const isExpired = paymentStatus.booking_status === "EXPIRED";
  const needsCorrection = paymentStatus.can_correct_utr;

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      {/* Header Summary Card */}
      <div className="ui-card flex flex-wrap items-center justify-between gap-4 rounded-3xl p-5 sm:p-6">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-xs font-bold text-[var(--accent)]">{paymentStatus.booking_reference}</span>
            <StatusBadge status={attempt?.status === "ON_HOLD" ? "ON_HOLD" : attempt?.status === "RESUBMISSION_REQUIRED" ? "RESUBMISSION_REQUIRED" : paymentStatus.booking_status} />
          </div>
          <h1 className="text-xl font-black tracking-tight sm:text-2xl">
            {paymentStatus.event_title || "Paid Pass Checkout"}
          </h1>
          <p className="text-xs text-[var(--text-secondary)]">
            {attempt?.merchant_display_name || "SSN Lakshya"} · Centralized Merchant UPI Verification
          </p>
        </div>

        <div className="text-left sm:text-right">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            Exact Payable Amount
          </div>
          <div className="text-2xl font-black text-[var(--text-primary)]">
            {formatPaiseToInr(paymentStatus.expected_amount_paise)}
          </div>
        </div>
      </div>

      {/* State 1: Confirmed & Ticket Active */}
      {isConfirmed && (
        <div className="rounded-3xl border border-emerald-500/30 bg-emerald-500/10 p-6 sm:p-8">
          <div className="flex flex-col items-start gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-3">
              <CheckCircle2 className="mt-0.5 h-7 w-7 shrink-0 text-emerald-500" />
              <div>
                <h2 className="text-xl font-black text-emerald-700 dark:text-emerald-300">
                  Payment Verified — Your Ticket Is Ready!
                </h2>
                <p className="mt-1 text-sm text-[var(--text-secondary)]">
                  Your bank credit has been verified and your digital QR admission pass is active.
                </p>
              </div>
            </div>
            <Link
              href="/tickets"
              className="ui-btn inline-flex min-h-[44px] shrink-0 items-center gap-2 rounded-full bg-emerald-600 px-6 py-2.5 text-sm font-bold text-white hover:bg-emerald-700"
            >
              <Ticket className="h-4 w-4" />
              View My Ticket
            </Link>
          </div>
        </div>
      )}

      {/* State 2: Rejected */}
      {isRejected && (
        <div className="rounded-3xl border border-red-500/30 bg-red-500/10 p-6 sm:p-8">
          <div className="flex items-start gap-3">
            <XCircle className="mt-0.5 h-6 w-6 shrink-0 text-red-500" />
            <div className="space-y-2">
              <h2 className="text-lg font-black text-red-600 dark:text-red-400">Payment Verification Rejected</h2>
              {paymentStatus.latest_rejection_reason ? (
                <p className="text-sm text-[var(--text-primary)]">
                  <strong>Reason:</strong> {paymentStatus.latest_rejection_reason}
                </p>
              ) : null}
              <p className="text-xs text-[var(--text-secondary)]">
                If money was debited from your bank account, please reach out to SSN Lakshya Finance with your booking reference{" "}
                <span className="font-mono font-bold">{paymentStatus.booking_reference}</span> and UTR{" "}
                <span className="font-mono font-bold">{attempt?.submitted_utr_normalized || "—"}</span>.
              </p>
              <Link
                href="/tickets"
                className="mt-2 inline-flex rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-xs font-bold"
              >
                Back to My Tickets
              </Link>
            </div>
          </div>
        </div>
      )}

      {/* State 3: Pending Manual Verification (or Submitted, awaiting daily review) */}
      {isPendingVerif && !needsCorrection && attempt && (
        <div className="ui-card space-y-5 rounded-3xl p-6 sm:p-8">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-3">
              <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-amber-500/15 text-amber-600 dark:text-amber-400">
                <Clock className="h-5 w-5" />
              </div>
              <div>
                <h2 className="text-lg font-black sm:text-xl">Payment Submitted — Pending Manual Verification</h2>
                <p className="mt-1 max-w-2xl text-sm text-[var(--text-secondary)]">
                  Payment submitted successfully. Our technical team will verify the payment against official bank records during the team&apos;s daily review. Your ticket will be available automatically once approved.
                </p>
              </div>
            </div>

            <button
              type="button"
              disabled={refreshingStatus}
              onClick={() => void refetchStatus()}
              className="ui-btn inline-flex min-h-[38px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--bg)] px-4 py-2 text-xs font-bold hover:border-[var(--accent)]"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${refreshingStatus ? "animate-spin" : ""}`} />
              Refresh Status
            </button>
          </div>

          <div className="grid gap-3 rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-4 sm:grid-cols-4">
            <div>
              <div className="text-[11px] font-semibold uppercase text-[var(--text-secondary)]">Submitted UTR</div>
              <div className="mt-0.5 font-mono text-sm font-black">{attempt.submitted_utr_normalized || attempt.returned_utr_normalized || "—"}</div>
            </div>
            <div>
              <div className="text-[11px] font-semibold uppercase text-[var(--text-secondary)]">Expected Amount</div>
              <div className="mt-0.5 text-sm font-black">{formatPaiseToInr(attempt.expected_amount_paise)}</div>
            </div>
            <div>
              <div className="text-[11px] font-semibold uppercase text-[var(--text-secondary)]">Submitted At</div>
              <div className="mt-0.5 text-xs font-semibold">
                {attempt.submitted_at ? new Date(attempt.submitted_at).toLocaleString("en-IN") : "Recorded"}
              </div>
            </div>
            <div>
              <div className="text-[11px] font-semibold uppercase text-[var(--text-secondary)]">Status</div>
              <div className="mt-1">
                <StatusBadge status={attempt.status === "ON_HOLD" ? "ON_HOLD" : "PENDING_VERIFICATION"} />
              </div>
            </div>
          </div>

          {attempt.status === "ON_HOLD" && attempt.hold_reason ? (
            <div className="flex items-start gap-2.5 rounded-2xl border border-amber-500/35 bg-amber-500/10 p-4 text-xs text-amber-800 dark:text-amber-300">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <strong>Review Note:</strong> {attempt.hold_reason} Your reserved seats remain protected while our team completes review.
              </div>
            </div>
          ) : null}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <span className="text-xs text-[var(--text-secondary)]">
              Admission QR codes remain locked until bank verification completes. This page auto-refreshes gently while open.
            </span>
            <Link
              href="/tickets"
              className="rounded-full bg-[var(--accent)] px-5 py-2.5 text-xs font-bold text-white hover:bg-[var(--accent-hover)]"
            >
              Go to My Tickets
            </Link>
          </div>
        </div>
      )}

      {/* State 4: Pay + Submit UTR (PENDING_PAYMENT, ON_HOLD correction, or Late-Payment Exception) */}
      {((!isPendingVerif && !isConfirmed && !isRejected) || needsCorrection) && attempt && (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Left: Event / Merchant UPI QR & Pay Intent */}
          <div className="ui-card space-y-5 rounded-3xl p-6 text-center lg:col-span-5">
            <div className="mx-auto flex w-fit items-center gap-1.5 rounded-full bg-[var(--accent-tint)] px-3 py-1 text-[11px] font-bold text-[var(--accent)]">
              <ShieldCheck className="h-3.5 w-3.5" />
              {attempt.merchant_qr_url ? "Event Payment QR Code" : "Official Centralized Merchant"}
            </div>

            <div className="mx-auto flex w-fit flex-col items-center rounded-2xl border-2 border-[var(--border)] bg-white p-4 text-zinc-950 shadow-sm">
              {attempt.merchant_qr_url ? (
                <img
                  src={attempt.merchant_qr_url}
                  alt="Event UPI Payment QR Code"
                  className="h-52 w-52 object-contain"
                />
              ) : (
                <QRCodeSVG value={attempt.upi_intent_uri} size={196} level="M" />
              )}
            </div>

            {attempt.payment_instructions && (
              <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-3 text-left text-xs text-[var(--text-secondary)]">
                <div className="mb-0.5 text-[10px] font-bold uppercase tracking-wider text-[var(--accent)]">
                  Payment Instructions
                </div>
                {attempt.payment_instructions}
              </div>
            )}

            <div className="space-y-2 text-left">
              <div className="flex items-center justify-between gap-2 rounded-2xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5">
                <div className="min-w-0">
                  <div className="text-[10px] font-bold uppercase tracking-wider text-[var(--text-secondary)]">Merchant UPI ID</div>
                  <div className="truncate font-mono text-xs font-bold">{attempt.merchant_upi_id}</div>
                </div>
                <button
                  type="button"
                  onClick={() => void copyText("UPI ID", attempt.merchant_upi_id)}
                  className="ui-btn inline-flex shrink-0 items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-[11px] font-bold hover:border-[var(--accent)]"
                >
                  <Copy className="h-3 w-3" /> Copy
                </button>
              </div>

              <div className="flex items-center justify-between gap-2 rounded-2xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5">
                <div>
                  <div className="text-[10px] font-bold uppercase tracking-wider text-[var(--text-secondary)]">Payable Amount</div>
                  <div className="text-sm font-black">{formatPaiseToInr(paymentStatus.expected_amount_paise)}</div>
                </div>
                <button
                  type="button"
                  onClick={() => void copyText("Amount", amountText)}
                  className="ui-btn inline-flex shrink-0 items-center gap-1 rounded-full border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-[11px] font-bold hover:border-[var(--accent)]"
                >
                  <Copy className="h-3 w-3" /> Copy Amount
                </button>
              </div>
            </div>

            <a
              href={attempt.upi_intent_uri}
              className="ui-btn flex min-h-[44px] w-full items-center justify-center gap-2 rounded-full border border-[var(--accent)]/40 bg-[var(--accent-tint)] px-5 py-2.5 text-sm font-bold text-[var(--accent)] hover:bg-[var(--accent)] hover:text-white"
            >
              <Smartphone className="h-4 w-4" />
              Pay Using UPI App
              <ExternalLink className="h-3.5 w-3.5" />
            </a>

            <p className="text-[11px] leading-relaxed text-[var(--text-secondary)]">
              Pay exactly <strong>{formatPaiseToInr(paymentStatus.expected_amount_paise)}</strong> via Google Pay, PhonePe, Paytm, BHIM, or any Indian UPI app, then submit your 12-digit UTR on the right.
            </p>
          </div>

          {/* Right: Mandatory UTR Submission Form */}
          <div className="ui-card space-y-5 rounded-3xl p-6 sm:p-7 lg:col-span-7">
            <div>
              <h2 className="text-lg font-black sm:text-xl">
                {needsCorrection ? "Submit Corrected UTR Reference" : "Submit Your UPI Transaction Reference (UTR)"}
              </h2>
              <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">
                After completing the transfer of <strong>{formatPaiseToInr(paymentStatus.expected_amount_paise)}</strong> in your UPI app, copy the 12-digit UTR / UPI Reference ID from your payment receipt and enter it below.
              </p>
            </div>

            {isExpired && (
              <div className="flex items-start gap-2.5 rounded-2xl border border-amber-500/40 bg-amber-500/10 p-3.5 text-xs text-amber-800 dark:text-amber-300">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <div>
                  Your initial reservation window expired. If you already transferred funds, submit your UTR below so Finance can log it as a late-payment exception for verification or refund.
                </div>
              </div>
            )}

            {needsCorrection && paymentStatus.latest_hold_reason ? (
              <div className="flex items-start gap-2.5 rounded-2xl border border-amber-500/40 bg-amber-500/10 p-3.5 text-xs text-amber-800 dark:text-amber-300">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <div>
                  <strong>Correction requested:</strong> {paymentStatus.latest_hold_reason}
                </div>
              </div>
            ) : null}

            {errorMsg && (
              <div className="rounded-2xl border border-red-500/40 bg-red-500/10 p-3.5 text-xs font-medium text-red-600 dark:text-red-400">
                {errorMsg}
              </div>
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                setErrorMsg(null);
                submitUtrMutation.mutate();
              }}
              className="space-y-4"
            >
              <div>
                <label htmlFor="utr-input" className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                  UTR / UPI Reference ID *
                </label>
                <input
                  id="utr-input"
                  type="text"
                  required
                  minLength={6}
                  maxLength={64}
                  value={utrInput}
                  onChange={(e) => setUtrInput(e.target.value)}
                  placeholder="e.g. 431209876543 or AXISCN00123456"
                  className="min-h-[46px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 font-mono text-sm font-semibold uppercase outline-none focus:border-[var(--accent)]"
                />
                <p className="mt-1.5 text-[11px] text-[var(--text-secondary)]">
                  Where to find it: Look for <strong>&ldquo;UPI transaction ID&rdquo;</strong> (GPay), <strong>&ldquo;UTR&rdquo;</strong> (PhonePe / BHIM), or <strong>&ldquo;UPI Ref No&rdquo;</strong> (Paytm / Bank app). Leading zeroes are preserved.
                </p>
              </div>

              <div>
                <label htmlFor="upi-app" className="mb-1.5 block text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                  Payment App Used
                </label>
                <select
                  id="upi-app"
                  value={sourceApp}
                  onChange={(e) => setSourceApp(e.target.value)}
                  className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm outline-none focus:border-[var(--accent)]"
                >
                  <option value="GPay">Google Pay</option>
                  <option value="PhonePe">PhonePe</option>
                  <option value="Paytm">Paytm</option>
                  <option value="BHIM">BHIM / Bank UPI</option>
                  <option value="UPI_APP">Other UPI App</option>
                </select>
              </div>

              <label className="flex cursor-pointer items-start gap-3 rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-3.5 text-xs leading-relaxed">
                <input
                  type="checkbox"
                  checked={acknowledged}
                  onChange={(e) => setAcknowledged(e.target.checked)}
                  className="mt-0.5 h-4 w-4 shrink-0 rounded accent-[#6b3df0]"
                />
                <span className="text-[var(--text-primary)]">
                  I confirm that I have completed the UPI payment of{" "}
                  <strong>{formatPaiseToInr(paymentStatus.expected_amount_paise)}</strong> for booking{" "}
                  <span className="font-mono font-bold">{paymentStatus.booking_reference}</span> and entered the correct transaction reference number.
                </span>
              </label>

              <button
                type="submit"
                disabled={submitUtrMutation.isPending || !acknowledged || utrInput.trim().length < 6}
                className="ui-btn min-h-[48px] w-full rounded-full bg-[var(--accent)] px-6 py-3 text-sm font-bold text-white shadow-sm hover:bg-[var(--accent-hover)] disabled:cursor-not-allowed disabled:opacity-50"
              >
                {submitUtrMutation.isPending
                  ? "Submitting for verification..."
                  : needsCorrection
                    ? "Submit Corrected UTR"
                    : "Submit Payment for Verification"}
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
