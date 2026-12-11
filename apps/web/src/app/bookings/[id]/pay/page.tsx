"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  Calendar,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  Edit3,
  ExternalLink,
  MapPin,
  QrCode,
  RefreshCw,
  ShieldCheck,
  Smartphone,
  Ticket,
  X,
  XCircle,
} from "lucide-react";
import { ApiClientError, formatPaiseToInr } from "@ssnsnuc/api-client";
import type { BookingPaymentStatus, BookingSummary, SubmitUtrResponse } from "@ssnsnuc/shared-types";
import { api, resolveMediaUrl } from "@/lib/api";
import { useAuth } from "@/components/providers";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/ToastProvider";

function formatCountdown(targetIso?: string | null, nowMs?: number): { label: string; expired: boolean } {
  if (!targetIso || !nowMs) return { label: "15:00", expired: false };
  const diffSec = Math.floor((new Date(targetIso).getTime() - nowMs) / 1000);
  if (diffSec <= 0) return { label: "00:00", expired: true };
  const mins = Math.floor(diffSec / 60);
  const secs = diffSec % 60;
  return {
    label: `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`,
    expired: false,
  };
}

export default function BookingPaymentPage() {
  const params = useParams<{ id: string }>();
  const qc = useQueryClient();
  const { user } = useAuth();
  const { pushToast } = useToast();

  const [isPayModalOpen, setIsPayModalOpen] = useState(false);
  const [utrInput, setUtrInput] = useState("");
  const [acknowledged, setAcknowledged] = useState(false);
  const [sourceApp, setSourceApp] = useState("GPay");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState<number>(() => Date.now());

  useEffect(() => {
    const id = setInterval(() => setNowMs(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);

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
      setIsPayModalOpen(false);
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

  const countdown = useMemo(
    () => formatCountdown(paymentStatus?.reservation_expires_at, nowMs),
    [paymentStatus?.reservation_expires_at, nowMs]
  );

  if (!user) {
    return (
      <div className="mx-auto max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
        <h1 className="text-xl font-bold">Sign in to complete payment</h1>
        <Link
          href={`/login?redirect=${encodeURIComponent(`/bookings/${params.id}/pay`)}`}
          className="mt-4 inline-block rounded-full bg-[var(--accent)] px-6 py-2.5 text-sm font-bold text-white"
        >
          Sign in
        </Link>
      </div>
    );
  }

  if (loadingBooking || loadingStatus) {
    return <div className="mx-auto h-96 max-w-5xl animate-pulse rounded-3xl bg-[var(--surface)]" />;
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
  const lineItems = (paymentStatus.items && paymentStatus.items.length > 0 ? paymentStatus.items : booking.items) || [];
  const totalInrLabel = formatPaiseToInr(paymentStatus.expected_amount_paise);
  const amountText = `${(paymentStatus.expected_amount_paise / 100).toFixed(2)}`;
  const isConfirmed = paymentStatus.booking_status === "CONFIRMED";
  const isPendingVerif = paymentStatus.booking_status === "PENDING_VERIFICATION";
  const isRejected = paymentStatus.booking_status === "REJECTED";
  const isExpired = paymentStatus.booking_status === "EXPIRED";
  const needsCorrection = paymentStatus.can_correct_utr;
  const canPayNow = ((!isPendingVerif && !isConfirmed && !isRejected) || needsCorrection) && Boolean(attempt);
  const eventQrUrl = resolveMediaUrl(attempt?.merchant_qr_url);
  const posterUrl = resolveMediaUrl(paymentStatus.event_poster_url);
  const eventDateLabel = paymentStatus.event_start_at
    ? new Date(paymentStatus.event_start_at).toLocaleString("en-IN", {
        weekday: "short",
        day: "numeric",
        month: "short",
        hour: "numeric",
        minute: "2-digit",
      })
    : null;

  const buyerMetaParts = [
    paymentStatus.buyer_phone || user.profile?.phone,
    paymentStatus.buyer_email || user.email,
    paymentStatus.buyer_institution || user.profile?.institution,
  ].filter(Boolean);

  return (
    <div className="mx-auto max-w-5xl space-y-6 pb-24 lg:pb-8">
      {/* Top Countdown Banner (shown while booking is awaiting payment / UTR submission) */}
      {canPayNow && (
        <div
          className={`flex items-center justify-center gap-2 rounded-2xl px-4 py-2.5 text-xs font-semibold ${
            countdown.expired || isExpired
              ? "border border-amber-500/30 bg-amber-500/15 text-amber-800 dark:text-amber-300"
              : "bg-emerald-500/15 text-emerald-800 dark:text-emerald-300"
          }`}
        >
          <Clock className="h-3.5 w-3.5 shrink-0" />
          {countdown.expired || isExpired
            ? "Reservation hold elapsed — if you already transferred via UPI, submit your UTR now for Finance review."
            : `Complete your booking in ${countdown.label} mins`}
        </div>
      )}

      {/* District-style Stepper Header */}
      <div className="mx-auto max-w-2xl px-2 pt-1">
        <div className="flex items-center">
          <div className="flex items-center gap-2">
            <span className="flex h-6 w-6 items-center justify-center rounded-full bg-[#6b3df0] text-white">
              <Check className="h-3.5 w-3.5 stroke-[3]" />
            </span>
            <span className="text-xs font-semibold text-[var(--text-secondary)]">Buyer details</span>
          </div>
          <div className="mx-3 h-[2px] flex-1 bg-[#6b3df0]" />
          <div className="flex items-center gap-2">
            <span
              className={`flex h-6 w-6 items-center justify-center rounded-full border-2 ${
                isConfirmed
                  ? "border-emerald-600 bg-emerald-600 text-white"
                  : "border-[#6b3df0] bg-[var(--surface)]"
              }`}
            >
              {isConfirmed ? <Check className="h-3.5 w-3.5 stroke-[3]" /> : <span className="h-2 w-2 rounded-full bg-[#6b3df0]" />}
            </span>
            <span className="text-xs font-bold text-[var(--text-primary)]">
              {isConfirmed ? "Booking confirmed" : "Review booking"}
            </span>
          </div>
        </div>
      </div>

      {/* State 1: Confirmed & Digital Ticket Active */}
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
                  Your bank credit has been verified against the event statement and your digital QR admission pass is active.
                </p>
              </div>
            </div>
            <Link
              href="/tickets"
              className="inline-flex min-h-[44px] shrink-0 items-center gap-2 rounded-full bg-emerald-600 px-6 py-2.5 text-sm font-bold text-white hover:bg-emerald-700"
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
                If money was debited, reach out to the event organizer or SSN Lakshya Finance with booking reference{" "}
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

      {/* State 3: Submitted / Awaiting Bank Statement Verification */}
      {isPendingVerif && !needsCorrection && attempt && (
        <div className="space-y-5 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm sm:p-8">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-3">
              <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-amber-500/15 text-amber-600 dark:text-amber-400">
                <Clock className="h-5 w-5" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-lg font-black sm:text-xl">Payment Submitted — Pending Bank Verification</h2>
                  <StatusBadge status={attempt.status === "ON_HOLD" ? "ON_HOLD" : "PENDING_VERIFICATION"} />
                </div>
                <p className="mt-1 max-w-2xl text-sm text-[var(--text-secondary)]">
                  Your UTR has been recorded for <strong>{paymentStatus.event_title}</strong>. Once the event organizer uploads the bank statement CSV, your entry QR ticket activates automatically.
                </p>
              </div>
            </div>

            <button
              type="button"
              disabled={refreshingStatus}
              onClick={() => void refetchStatus()}
              className="inline-flex min-h-[38px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--bg)] px-4 py-2 text-xs font-bold hover:border-[#6b3df0]"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${refreshingStatus ? "animate-spin" : ""}`} />
              Refresh Status
            </button>
          </div>

          <div className="grid gap-3 rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-4 sm:grid-cols-4">
            <div>
              <div className="text-[11px] font-semibold uppercase text-[var(--text-secondary)]">Submitted UTR</div>
              <div className="mt-0.5 font-mono text-sm font-black">
                {attempt.submitted_utr_normalized || attempt.returned_utr_normalized || "—"}
              </div>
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
              <div className="text-[11px] font-semibold uppercase text-[var(--text-secondary)]">Booking Ref</div>
              <div className="mt-0.5 font-mono text-xs font-bold">{paymentStatus.booking_reference}</div>
            </div>
          </div>

          {attempt.status === "ON_HOLD" && attempt.hold_reason ? (
            <div className="flex items-start gap-2.5 rounded-2xl border border-amber-500/35 bg-amber-500/10 p-4 text-xs text-amber-800 dark:text-amber-300">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <strong>Review Note:</strong> {attempt.hold_reason}
              </div>
            </div>
          ) : null}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <span className="text-xs text-[var(--text-secondary)]">
              Admission QR passes remain locked until bank statement reconciliation completes.
            </span>
            <Link
              href="/tickets"
              className="rounded-full bg-[#6b3df0] px-5 py-2.5 text-xs font-bold text-white hover:bg-[#5a2ee0]"
            >
              Go to My Tickets
            </Link>
          </div>
        </div>
      )}

      {/* State 4: Review Booking Screen (District Screenshot 1 Template — NO Offers) */}
      {canPayNow && attempt && (
        <>
          <div className="grid items-start gap-6 lg:grid-cols-12">
            {/* Left Column: Buyer Details + Payment Summary (No Offers section) */}
            <div className="space-y-6 lg:col-span-7">
              <div className="space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <h1 className="text-xl font-black tracking-tight sm:text-2xl">Confirm details and payment</h1>
                  <StatusBadge status={needsCorrection ? "RESUBMISSION_REQUIRED" : paymentStatus.booking_status} />
                </div>

                {needsCorrection && paymentStatus.latest_hold_reason ? (
                  <div className="flex items-start gap-2.5 rounded-2xl border border-amber-500/40 bg-amber-500/10 p-3.5 text-xs text-amber-800 dark:text-amber-300">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                    <div>
                      <strong>UTR Correction Required:</strong> {paymentStatus.latest_hold_reason}
                    </div>
                  </div>
                ) : null}

                {/* Buyer Card */}
                <div className="flex items-start justify-between gap-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm sm:p-5">
                  <div className="space-y-1">
                    <div className="text-sm font-medium text-[var(--text-secondary)]">
                      Buying tickets for{" "}
                      <strong className="font-bold text-[var(--text-primary)]">
                        {paymentStatus.buyer_name || user.profile?.full_name || user.email}
                      </strong>
                    </div>
                    <div className="text-xs text-[var(--text-secondary)]">
                      {buyerMetaParts.join("  |  ")}
                    </div>
                    <div className="pt-0.5 font-mono text-[11px] font-semibold text-[#6b3df0]">
                      Ref: {paymentStatus.booking_reference}
                    </div>
                  </div>
                  <Link
                    href="/profile"
                    title="Edit profile details"
                    className="rounded-lg p-2 text-[var(--text-secondary)] transition hover:bg-[var(--bg)] hover:text-[var(--text-primary)]"
                  >
                    <Edit3 className="h-4 w-4" />
                  </Link>
                </div>
              </div>

              {/* Payment Summary Card */}
              <div className="space-y-3">
                <h2 className="text-lg font-black tracking-tight">Payment summary</h2>
                <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 shadow-sm sm:p-5">
                  <div className="space-y-2.5 text-sm">
                    {lineItems.map((it) => (
                      <div key={it.ticket_type_id} className="flex items-center justify-between text-[var(--text-secondary)]">
                        <span>
                          {it.quantity} × {it.ticket_type_name}
                        </span>
                        <span className="font-semibold text-[var(--text-primary)]">{formatPaiseToInr(it.subtotal_paise)}</span>
                      </div>
                    ))}
                  </div>
                  <div className="mt-3 flex items-center justify-between border-t border-[var(--border)] pt-3">
                    <span className="text-sm font-bold text-[var(--text-primary)]">To pay now</span>
                    <span className="text-base font-black text-[var(--text-primary)]">{totalInrLabel}</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Right Column: Sticky Event Review & Pay Now Card */}
            <div className="lg:col-span-5">
              <div className="space-y-4 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm lg:sticky lg:top-24">
                <div className="flex items-start gap-3.5">
                  <div className="h-16 w-16 shrink-0 overflow-hidden rounded-xl bg-[var(--bg)]">
                    {posterUrl ? (
                      <img src={posterUrl} alt={paymentStatus.event_title || "Event"} className="h-full w-full object-cover" />
                    ) : (
                      <div className="flex h-full w-full items-center justify-center bg-[#f3effd] text-[#6b3df0] dark:bg-[#20193a]">
                        <Ticket className="h-6 w-6" />
                      </div>
                    )}
                  </div>
                  <div className="min-w-0">
                    <h2 className="line-clamp-2 text-sm font-black leading-snug text-[var(--text-primary)]">
                      {paymentStatus.event_title || "Event Pass"}
                    </h2>
                    <div className="mt-1 flex items-center gap-1 text-xs text-[var(--text-secondary)]">
                      <MapPin className="h-3 w-3 shrink-0" />
                      <span className="truncate">
                        {paymentStatus.event_venue_name || paymentStatus.organization_name || "Campus Venue"}
                      </span>
                    </div>
                  </div>
                </div>

                {eventDateLabel && (
                  <div className="flex items-center gap-2 border-t border-[var(--border)] pt-3 text-xs font-bold text-[var(--text-primary)]">
                    <Calendar className="h-3.5 w-3.5 text-[#6b3df0]" />
                    {eventDateLabel}
                  </div>
                )}

                <div className="space-y-2 border-t border-[var(--border)] pt-3">
                  {lineItems.map((it) => (
                    <div key={it.ticket_type_id} className="flex items-start justify-between text-sm">
                      <div>
                        <div className="font-bold">
                          {it.quantity} × {it.ticket_type_name}
                        </div>
                        {paymentStatus.event_slug && (
                          <Link
                            href={`/events/${paymentStatus.event_slug}`}
                            className="text-[11px] font-semibold text-[var(--text-secondary)] underline underline-offset-2 hover:text-[#6b3df0]"
                          >
                            View event details
                          </Link>
                        )}
                      </div>
                      <div className="font-bold">{formatPaiseToInr(it.subtotal_paise)}</div>
                    </div>
                  ))}
                </div>

                <div className="flex items-center gap-2 border-t border-[var(--border)] pt-3 text-xs text-[var(--text-secondary)]">
                  <Ticket className="h-4 w-4 shrink-0 text-[#6b3df0]" />
                  <span>M-Ticket: Digital QR entry pass delivered after bank verification</span>
                </div>

                {/* Desktop High-Contrast Pay Now Pill */}
                <button
                  type="button"
                  onClick={() => setIsPayModalOpen(true)}
                  className="hidden w-full items-center justify-between rounded-2xl bg-zinc-950 px-5 py-3.5 text-white transition hover:bg-zinc-800 dark:bg-[#6b3df0] dark:hover:bg-[#5a2ee0] lg:flex"
                >
                  <div className="text-left">
                    <div className="text-base font-black leading-none">{totalInrLabel}</div>
                    <div className="mt-0.5 text-[10px] font-bold tracking-wider text-zinc-300">TOTAL</div>
                  </div>
                  <span className="text-sm font-black">{needsCorrection ? "Submit UTR" : "Pay Now"}</span>
                </button>
              </div>
            </div>
          </div>

          {/* Mobile Sticky Bottom Pay Bar */}
          <div className="fixed bottom-[60px] left-0 right-0 z-30 border-t border-[var(--border)] bg-[var(--surface)]/95 px-4 py-3 backdrop-blur-xl md:bottom-0 lg:hidden">
            <button
              type="button"
              onClick={() => setIsPayModalOpen(true)}
              className="flex min-h-[48px] w-full items-center justify-between rounded-2xl bg-zinc-950 px-5 py-2.5 text-white dark:bg-[#6b3df0]"
            >
              <div className="text-left">
                <div className="text-base font-black leading-none">{totalInrLabel}</div>
                <div className="mt-0.5 text-[10px] font-bold tracking-wider text-zinc-300">TOTAL</div>
              </div>
              <span className="text-sm font-black">{needsCorrection ? "Submit UTR" : "Pay Now"}</span>
            </button>
          </div>

          {/* District Screenshot 2 Modal: "To pay: ₹XXX" + Event-Specific UPI QR + UTR Confirmation */}
          {isPayModalOpen && (
            <div
              className="fixed inset-0 z-50 flex items-end justify-center bg-black/60 p-0 backdrop-blur-sm sm:items-center sm:p-4"
              role="dialog"
              aria-modal="true"
              aria-labelledby="pay-modal-title"
            >
              <div className="max-h-[92vh] w-full max-w-3xl overflow-y-auto rounded-t-3xl border border-[var(--border)] bg-[var(--surface)] shadow-2xl sm:rounded-3xl">
                {/* Modal Top Header */}
                <div className="flex items-center justify-between border-b border-[var(--border)] px-5 py-4 sm:px-6">
                  <div>
                    <h2 id="pay-modal-title" className="text-xl font-black tracking-tight">
                      To pay: {totalInrLabel}
                    </h2>
                    <div className="text-[11px] font-medium text-[var(--text-secondary)]">
                      {paymentStatus.organization_name || "Event Organizer"} · {paymentStatus.booking_reference}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setIsPayModalOpen(false)}
                    aria-label="Close payment modal"
                    className="flex h-9 w-9 items-center justify-center rounded-full border border-[var(--border)] text-[var(--text-secondary)] hover:bg-[var(--bg)] hover:text-[var(--text-primary)]"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>

                {/* Modal Two-Pane Body */}
                <div className="grid md:grid-cols-12">
                  {/* Left Rail: Event UPI QR Method */}
                  <div className="space-y-4 border-b border-[var(--border)] bg-[var(--bg)]/50 p-4 md:col-span-4 md:border-b-0 md:border-r md:p-5">
                    <div className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                      Event Payment
                    </div>
                    <div className="flex items-center justify-between rounded-xl border-l-4 border-[#6b3df0] bg-[var(--surface)] px-3.5 py-3 shadow-sm">
                      <div>
                        <div className="text-sm font-bold text-[var(--text-primary)]">Scan QR to pay</div>
                        <div className="mt-1 flex flex-wrap gap-1 text-[10px] font-semibold text-[var(--text-secondary)]">
                          <span className="rounded bg-[var(--bg)] px-1.5 py-0.5">GPay</span>
                          <span className="rounded bg-[var(--bg)] px-1.5 py-0.5">PhonePe</span>
                          <span className="rounded bg-[var(--bg)] px-1.5 py-0.5">Paytm</span>
                        </div>
                      </div>
                      <QrCode className="h-5 w-5 shrink-0 text-[#6b3df0]" />
                    </div>

                    {attempt.merchant_upi_id && (
                      <div className="space-y-2 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-3 text-xs">
                        <div className="text-[10px] font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                          Event UPI ID
                        </div>
                        <div className="truncate font-mono font-bold text-[var(--text-primary)]">
                          {attempt.merchant_upi_id}
                        </div>
                        <div className="flex flex-wrap gap-1.5 pt-1">
                          <button
                            type="button"
                            onClick={() => void copyText("Event UPI ID", attempt.merchant_upi_id)}
                            className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] px-2.5 py-1 text-[11px] font-bold hover:border-[#6b3df0]"
                          >
                            <Copy className="h-3 w-3" /> Copy ID
                          </button>
                          {attempt.upi_intent_uri && (
                            <a
                              href={attempt.upi_intent_uri}
                              className="inline-flex items-center gap-1 rounded-full bg-[#f3effd] px-2.5 py-1 text-[11px] font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]"
                            >
                              <Smartphone className="h-3 w-3" /> Open App
                              <ExternalLink className="h-2.5 w-2.5" />
                            </a>
                          )}
                        </div>
                      </div>
                    )}

                    <div className="flex items-start gap-2 rounded-xl bg-[#f3effd]/60 p-3 text-[11px] text-[var(--text-secondary)] dark:bg-[#20193a]/50">
                      <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#6b3df0]" />
                      <span>QR uploaded directly by {paymentStatus.organization_name || "the Event Admin"} for this event.</span>
                    </div>
                  </div>

                  {/* Right Pane: QR Card + UTR Submission Form */}
                  <div className="space-y-5 p-5 sm:p-6 md:col-span-8">
                    <div>
                      <div className="text-sm font-black text-[var(--text-primary)]">UPI QR</div>
                      <div className="mt-3 rounded-2xl border border-[var(--border)] bg-[var(--bg)]/40 p-4 sm:p-5">
                        <div className="flex flex-col items-center gap-5 sm:flex-row">
                          <div className="shrink-0 rounded-2xl border-2 border-[#6b3df0]/50 bg-white p-3 shadow-sm">
                            {eventQrUrl ? (
                              <img
                                src={eventQrUrl}
                                alt="Event UPI Payment QR Code"
                                className="h-44 w-44 object-contain"
                              />
                            ) : (
                              <div className="flex h-44 w-44 flex-col items-center justify-center p-3 text-center text-xs text-zinc-500">
                                Event Payment QR unavailable. Contact organizer.
                              </div>
                            )}
                          </div>

                          <div className="space-y-3 text-center sm:text-left">
                            <div className="text-sm font-semibold text-[var(--text-primary)]">
                              Scan the QR using any UPI App
                            </div>
                            <div className="flex flex-wrap items-center justify-center gap-1.5 sm:justify-start">
                              <span className="rounded-full border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-bold">
                                Google Pay
                              </span>
                              <span className="rounded-full border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-bold">
                                PhonePe
                              </span>
                              <span className="rounded-full border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-bold">
                                Paytm
                              </span>
                              <span className="rounded-full border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1 text-[11px] font-bold">
                                BHIM
                              </span>
                            </div>
                            <div className="inline-flex items-center gap-1.5 rounded-full border border-amber-400/50 bg-amber-50 px-3 py-1 text-xs font-bold text-amber-800 dark:bg-amber-500/15 dark:text-amber-300">
                              <Clock className="h-3.5 w-3.5" />
                              {countdown.expired ? "Hold window elapsed" : `${countdown.label} remaining`}
                            </div>
                            <div className="text-xs text-[var(--text-secondary)]">
                              Pay exact amount: <strong className="text-[var(--text-primary)]">{totalInrLabel}</strong>
                              <button
                                type="button"
                                onClick={() => void copyText("Amount", amountText)}
                                className="ml-2 font-bold text-[#6b3df0] hover:underline"
                              >
                                Copy
                              </button>
                            </div>
                          </div>
                        </div>

                        {attempt.payment_instructions && (
                          <div className="mt-4 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3.5 py-2.5 text-xs text-[var(--text-secondary)]">
                            <strong className="text-[var(--text-primary)]">Organizer Note:</strong>{" "}
                            {attempt.payment_instructions}
                          </div>
                        )}
                      </div>
                    </div>

                    {/* Enter UTR after scanning & paying */}
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        setErrorMsg(null);
                        submitUtrMutation.mutate();
                      }}
                      className="space-y-3.5 border-t border-[var(--border)] pt-4"
                    >
                      <div className="text-sm font-black">After paying, enter your UPI Transaction ID (UTR)</div>

                      {errorMsg && (
                        <div className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-xs font-medium text-red-600 dark:text-red-400">
                          {errorMsg}
                        </div>
                      )}

                      <div className="grid gap-3 sm:grid-cols-3">
                        <div className="sm:col-span-2">
                          <label htmlFor="modal-utr-input" className="mb-1 block text-[11px] font-bold uppercase text-[var(--text-secondary)]">
                            UTR / UPI Reference ID *
                          </label>
                          <input
                            id="modal-utr-input"
                            type="text"
                            required
                            minLength={6}
                            maxLength={64}
                            value={utrInput}
                            onChange={(e) => setUtrInput(e.target.value)}
                            placeholder="e.g. 431209876543"
                            className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 font-mono text-sm font-bold uppercase outline-none focus:border-[#6b3df0]"
                          />
                        </div>
                        <div>
                          <label htmlFor="modal-upi-app" className="mb-1 block text-[11px] font-bold uppercase text-[var(--text-secondary)]">
                            UPI App Used
                          </label>
                          <select
                            id="modal-upi-app"
                            value={sourceApp}
                            onChange={(e) => setSourceApp(e.target.value)}
                            className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-2.5 py-2 text-xs font-semibold outline-none focus:border-[#6b3df0]"
                          >
                            <option value="GPay">Google Pay</option>
                            <option value="PhonePe">PhonePe</option>
                            <option value="Paytm">Paytm</option>
                            <option value="BHIM">BHIM / Bank</option>
                            <option value="UPI_APP">Other UPI App</option>
                          </select>
                        </div>
                      </div>

                      <label className="flex cursor-pointer items-start gap-2.5 rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs leading-relaxed">
                        <input
                          type="checkbox"
                          checked={acknowledged}
                          onChange={(e) => setAcknowledged(e.target.checked)}
                          className="mt-0.5 h-4 w-4 shrink-0 rounded accent-[#6b3df0]"
                        />
                        <span>
                          I have completed the UPI transfer of <strong>{totalInrLabel}</strong> using the event QR above and verified the UTR.
                        </span>
                      </label>

                      <button
                        type="submit"
                        disabled={submitUtrMutation.isPending || !acknowledged || utrInput.trim().length < 6 || !eventQrUrl}
                        className="min-h-[46px] w-full rounded-full bg-[#6b3df0] px-6 py-2.5 text-sm font-bold text-white transition hover:bg-[#5a2ee0] disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        {submitUtrMutation.isPending
                          ? "Submitting UTR..."
                          : needsCorrection
                            ? "Submit Corrected UTR"
                            : "Submit UTR & Complete Booking"}
                      </button>
                    </form>
                  </div>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
