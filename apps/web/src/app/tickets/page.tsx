"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Calendar, Clock, Download, Maximize2, MapPin, QrCode, Ticket, X, XCircle } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import type { BookingSummary, TicketPass } from "@ssnsnuc/shared-types";
import { api, API_BASE } from "@/lib/api";
import { useAuth } from "@/components/providers";
import { StatusBadge } from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/ToastProvider";

type TicketTab = "UPCOMING" | "PENDING" | "PAST" | "CANCELLED" | "REJECTED";

export default function MyTicketsPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const { pushToast } = useToast();
  const [tab, setTab] = useState<TicketTab>("UPCOMING");
  const [zoomPass, setZoomPass] = useState<TicketPass | null>(null);
  const [nowMs] = useState(() => Date.now());

  const { data: passes, isLoading: loadingPasses } = useQuery<TicketPass[]>({
    queryKey: ["my-passes"],
    queryFn: () => api.get<TicketPass[]>("/api/v1/passes/my"),
    enabled: Boolean(user),
  });

  const { data: bookings, isLoading: loadingBookings } = useQuery<BookingSummary[]>({
    queryKey: ["my-bookings"],
    queryFn: () => api.get<BookingSummary[]>("/api/v1/bookings/my"),
    enabled: Boolean(user),
  });

  const cancelMutation = useMutation({
    mutationFn: (bookingId: string) =>
      api.post<BookingSummary>(`/api/v1/bookings/${bookingId}/cancel`, { reason: "Cancelled by attendee" }),
    onSuccess: () => {
      pushToast({ title: "Registration cancelled", tone: "info" });
      qc.invalidateQueries({ queryKey: ["my-passes"] });
      qc.invalidateQueries({ queryKey: ["my-bookings"] });
    },
  });

  const handleDownloadPdf = async (pass: TicketPass) => {
    const res = await fetch(`${API_BASE}/api/v1/passes/${pass.id}/pdf`, {
      credentials: "include",
    });
    if (!res.ok) {
      pushToast({
        title: "Ticket PDF unavailable",
        description: "Passes become downloadable only after payment verification completes.",
        tone: "error",
      });
      return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${pass.ticket_reference}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!user) {
    return (
      <div className="ui-card mx-auto max-w-md rounded-3xl p-8 text-center">
        <Ticket className="mx-auto h-9 w-9 text-[var(--accent)]" />
        <h1 className="mt-3 text-xl font-black">Sign in to view your passes</h1>
        <p className="mt-1 text-sm text-[var(--text-secondary)]">
          Access your confirmed QR tickets, downloadable PDFs, and payment verification status.
        </p>
        <Link href="/login?redirect=/tickets" className="mt-5 inline-block rounded-full bg-[var(--accent)] px-6 py-2.5 text-sm font-bold text-white">
          Sign in
        </Link>
      </div>
    );
  }

  const upcomingPasses = (passes || []).filter(
    (p) => p.status === "ACTIVE" && p.qr_token && (!p.event_start_at || new Date(p.event_start_at).getTime() >= nowMs - 86_400_000)
  );
  const pastPasses = (passes || []).filter(
    (p) => p.status === "USED" || (p.qr_token && p.event_start_at && new Date(p.event_start_at).getTime() < nowMs - 86_400_000)
  );
  const pendingBookings = (bookings || []).filter(
    (b) => b.status === "PENDING_PAYMENT" || b.status === "PENDING_VERIFICATION"
  );
  const cancelledBookings = (bookings || []).filter(
    (b) => b.status === "CANCELLED" || b.status === "EXPIRED" || b.status === "REFUNDED" || b.status === "REFUND_PENDING"
  );
  const rejectedBookings = (bookings || []).filter((b) => b.status === "REJECTED");

  const activePassList = tab === "UPCOMING" ? upcomingPasses : tab === "PAST" ? pastPasses : [];
  const activeBookingList =
    tab === "PENDING" ? pendingBookings : tab === "CANCELLED" ? cancelledBookings : tab === "REJECTED" ? rejectedBookings : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-2xl font-black tracking-tight sm:text-3xl">My Tickets &amp; Bookings</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Present your digital QR pass at entry checkpoints. Pending UPI payments unlock passes once verified.
          </p>
        </div>

        <div className="flex flex-wrap gap-1 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-1">
          {[
            { id: "UPCOMING" as const, label: `Upcoming (${upcomingPasses.length})` },
            { id: "PENDING" as const, label: `Pending Verification (${pendingBookings.length})` },
            { id: "PAST" as const, label: `Past (${pastPasses.length})` },
            { id: "CANCELLED" as const, label: `Cancelled (${cancelledBookings.length})` },
            { id: "REJECTED" as const, label: `Rejected (${rejectedBookings.length})` },
          ].map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setTab(item.id)}
              className={`ui-btn rounded-xl px-3.5 py-2 text-xs font-bold ${
                tab === item.id
                  ? "bg-[var(--accent)] text-white"
                  : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {(tab === "UPCOMING" || tab === "PAST") && (
        loadingPasses ? (
          <div className="grid gap-5 md:grid-cols-2">
            {[1, 2].map((n) => (
              <div key={n} className="h-64 animate-pulse rounded-3xl bg-[var(--surface)]" />
            ))}
          </div>
        ) : activePassList.length > 0 ? (
          <div className="grid gap-6 md:grid-cols-2">
            {activePassList.map((pass) => (
              <div
                key={pass.id}
                className="ui-card flex flex-col justify-between overflow-hidden rounded-3xl sm:flex-row"
              >
                <div className="flex flex-1 flex-col justify-between p-5 sm:p-6">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-bold uppercase tracking-wider text-[var(--accent)]">
                        {pass.organization_name || "SSN Lakshya"}
                      </span>
                      <StatusBadge status={pass.status} />
                    </div>
                    <h2 className="mt-1.5 text-lg font-black leading-snug">{pass.event_title}</h2>
                    <div className="mt-1 text-xs font-bold text-[var(--accent-warm)]">{pass.ticket_type_name}</div>

                    <div className="mt-4 space-y-1.5 text-xs text-[var(--text-secondary)]">
                      {pass.event_start_at && (
                        <div className="flex items-center gap-1.5">
                          <Calendar className="h-3.5 w-3.5 text-[var(--accent)]" />
                          {new Date(pass.event_start_at).toLocaleString("en-IN")}
                        </div>
                      )}
                      {pass.venue_name && (
                        <div className="flex items-center gap-1.5">
                          <MapPin className="h-3.5 w-3.5 text-[var(--accent-warm)]" />
                          {pass.venue_name}
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-dashed border-[var(--border)] pt-4">
                    <div>
                      <div className="text-[10px] uppercase text-[var(--text-secondary)]">Booking · Pass Ref</div>
                      <div className="font-mono text-xs font-bold">{pass.booking_reference} · {pass.ticket_reference}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      {pass.qr_token && (
                        <button
                          type="button"
                          onClick={() => setZoomPass(pass)}
                          className="ui-btn inline-flex min-h-[36px] items-center gap-1.5 rounded-full bg-[var(--accent-tint)] px-3.5 py-1.5 text-xs font-bold text-[var(--accent)]"
                        >
                          <Maximize2 className="h-3.5 w-3.5" /> View QR
                        </button>
                      )}
                      {pass.status === "ACTIVE" && pass.qr_token && (
                        <button
                          type="button"
                          onClick={() => void handleDownloadPdf(pass)}
                          className="ui-btn inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--bg)] px-3.5 py-1.5 text-xs font-semibold hover:border-[var(--accent)]"
                        >
                          <Download className="h-3.5 w-3.5" /> PDF
                        </button>
                      )}
                    </div>
                  </div>
                </div>

                {/* High-contrast white QR Panel */}
                <button
                  type="button"
                  onClick={() => pass.qr_token && setZoomPass(pass)}
                  className="flex flex-col items-center justify-center border-t border-dashed border-[var(--border)] bg-white p-5 text-zinc-950 sm:w-44 sm:border-l sm:border-t-0"
                >
                  {pass.qr_token ? (
                    <>
                      <QRCodeSVG value={pass.qr_token} size={124} level="M" />
                      <div className="mt-2 text-[10px] font-bold tracking-wider text-zinc-600">{pass.attendee_name}</div>
                    </>
                  ) : (
                    <div className="flex flex-col items-center text-center text-xs text-zinc-500">
                      <QrCode className="mb-1 h-8 w-8" />
                      Locked
                    </div>
                  )}
                </button>
              </div>
            ))}
          </div>
        ) : (
          <div className="ui-card rounded-3xl p-10 text-center">
            <Ticket className="mx-auto h-10 w-10 text-[var(--accent)]" />
            <h2 className="mt-3 text-lg font-bold">No passes in this section</h2>
            <p className="mt-1 text-sm text-[var(--text-secondary)]">Explore campus events and register in one click.</p>
            <Link href="/" className="mt-4 inline-block rounded-full bg-[var(--accent)] px-5 py-2 text-xs font-bold text-white">
              Explore Events
            </Link>
          </div>
        )
      )}

      {(tab === "PENDING" || tab === "CANCELLED" || tab === "REJECTED") && (
        loadingBookings ? (
          <div className="h-48 animate-pulse rounded-3xl bg-[var(--surface)]" />
        ) : !activeBookingList.length ? (
          <div className="ui-card rounded-3xl p-10 text-center text-sm text-[var(--text-secondary)]">
            No bookings in this category.
          </div>
        ) : (
          <div className="space-y-3">
            {activeBookingList.map((b) => {
              const utr = b.payment_attempt?.submitted_utr_normalized || b.payment_attempt?.returned_utr_normalized;
              return (
                <div
                  key={b.id}
                  className="ui-card flex flex-col justify-between gap-4 rounded-2xl p-5 sm:flex-row sm:items-center"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Clock className="h-4 w-4 text-amber-500" />
                      <span className="font-mono text-xs font-bold text-[var(--accent)]">{b.booking_reference}</span>
                      <StatusBadge status={b.payment_attempt?.status === "ON_HOLD" ? "ON_HOLD" : b.status} />
                    </div>
                    <div className="font-bold">{b.event_title || b.festival_name || "Campus Booking"}</div>
                    <div className="text-xs text-[var(--text-secondary)]">
                      {b.total_amount_paise === 0 ? "Free" : formatPaiseToInr(b.total_amount_paise)} · Submitted{" "}
                      {new Date(b.created_at).toLocaleString("en-IN")}
                      {utr ? (
                        <>
                          {" "}
                          · UTR: <span className="font-mono font-bold text-[var(--text-primary)]">{utr}</span>
                        </>
                      ) : null}
                    </div>
                    {b.status === "PENDING_VERIFICATION" && (
                      <div className="text-[11px] text-[var(--text-secondary)]">
                        Our Finance team manually verifies submitted UTRs against bank records. Tickets activate automatically upon approval.
                      </div>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {b.booking_type === "PAID" && (b.status === "PENDING_PAYMENT" || b.status === "PENDING_VERIFICATION" || b.status === "REJECTED") && (
                      <Link
                        href={`/bookings/${b.id}/pay`}
                        className="ui-btn inline-flex min-h-[38px] items-center justify-center rounded-full bg-[var(--accent)] px-5 py-2 text-xs font-bold text-white hover:bg-[var(--accent-hover)]"
                      >
                        {b.status === "PENDING_PAYMENT" ? "Pay & Submit UTR" : "View Payment Details"}
                      </Link>
                    )}
                    {b.booking_type === "FREE" && b.status === "CONFIRMED" && (
                      <button
                        type="button"
                        disabled={cancelMutation.isPending}
                        onClick={() => cancelMutation.mutate(b.id)}
                        className="ui-btn inline-flex min-h-[38px] items-center justify-center gap-1.5 rounded-full border border-red-500/40 px-4 py-1.5 text-xs font-semibold text-red-500 hover:bg-red-500/10"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Cancel Registration
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )
      )}

      {/* High-contrast Scannable QR Modal */}
      {zoomPass && zoomPass.qr_token && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
          onClick={() => setZoomPass(null)}
        >
          <div
            className="w-full max-w-sm rounded-3xl bg-white p-6 text-center text-zinc-950 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-extrabold uppercase tracking-wider text-[#6b3df0]">
                {zoomPass.ticket_type_name}
              </span>
              <button
                type="button"
                onClick={() => setZoomPass(null)}
                aria-label="Close QR dialog"
                className="rounded-full p-1 text-zinc-500 hover:bg-zinc-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <h3 className="mt-1 text-lg font-black">{zoomPass.event_title}</h3>
            <div className="mx-auto my-5 flex w-fit justify-center rounded-2xl border-2 border-zinc-200 bg-white p-4">
              <QRCodeSVG value={zoomPass.qr_token} size={220} level="H" />
            </div>
            <div className="font-mono text-sm font-black tracking-widest">{zoomPass.ticket_reference}</div>
            <div className="mt-1 text-xs font-semibold text-zinc-600">{zoomPass.attendee_name}</div>
          </div>
        </div>
      )}
    </div>
  );
}
