"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Calendar, Clock, Download, Maximize2, MapPin, QrCode, Ticket, X, XCircle } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import type { BookingSummary, TicketPass } from "@ssnsnuc/shared-types";
import { api, getStoredTokens } from "@/lib/api";
import { useAuth } from "@/components/providers";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

type TicketTab = "UPCOMING" | "PENDING" | "COMPLETED" | "HISTORY";

export default function MyTicketsPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [tab, setTab] = useState<TicketTab>("UPCOMING");
  const [zoomPass, setZoomPass] = useState<TicketPass | null>(null);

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
      qc.invalidateQueries({ queryKey: ["my-passes"] });
      qc.invalidateQueries({ queryKey: ["my-bookings"] });
    },
  });

  const handleDownloadPdf = async (pass: TicketPass) => {
    const { access } = getStoredTokens();
    const res = await fetch(`${API_BASE}/api/v1/passes/${pass.id}/pdf`, {
      headers: access ? { Authorization: `Bearer ${access}` } : {},
    });
    if (!res.ok) return;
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
      <div className="mx-auto max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center shadow-sm">
        <Ticket className="mx-auto h-9 w-9 text-[#6b3df0]" />
        <h1 className="mt-3 text-xl font-black">Sign in to view your passes</h1>
        <p className="mt-1 text-sm text-[var(--text-secondary)]">
          Access your confirmed QR tickets, downloadable PDFs, and payment verification status.
        </p>
        <Link href="/login" className="mt-5 inline-block rounded-full bg-[#6b3df0] px-6 py-2.5 text-sm font-bold text-white">
          Sign in
        </Link>
      </div>
    );
  }

  const nowMs = Date.now();
  const upcomingPasses = (passes || []).filter(
    (p) => p.status === "ACTIVE" && (!p.event_start_at || new Date(p.event_start_at).getTime() >= nowMs - 86_400_000)
  );
  const completedPasses = (passes || []).filter(
    (p) => p.status === "USED" || (p.event_start_at && new Date(p.event_start_at).getTime() < nowMs - 86_400_000)
  );
  const pendingBookings = (bookings || []).filter(
    (b) => b.status === "PENDING_PAYMENT" || b.status === "PENDING_VERIFICATION"
  );

  const activePassList = tab === "UPCOMING" ? upcomingPasses : tab === "COMPLETED" ? completedPasses : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-2xl font-black tracking-tight sm:text-3xl">My Tickets &amp; Bookings</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Present your high-contrast digital QR pass with your institutional ID at checkpoints.
          </p>
        </div>

        <div className="flex flex-wrap gap-1 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-1">
          {[
            { id: "UPCOMING" as const, label: `Upcoming (${upcomingPasses.length})` },
            { id: "PENDING" as const, label: `Pending Verification (${pendingBookings.length})` },
            { id: "COMPLETED" as const, label: `Completed (${completedPasses.length})` },
            { id: "HISTORY" as const, label: `All Bookings (${bookings?.length || 0})` },
          ].map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setTab(item.id)}
              className={`rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                tab === item.id
                  ? "bg-[#6b3df0] text-white"
                  : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      </div>

      {(tab === "UPCOMING" || tab === "COMPLETED") && (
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
                className="flex flex-col justify-between overflow-hidden rounded-3xl border border-[var(--border)] bg-[var(--surface)] shadow-sm sm:flex-row"
              >
                <div className="flex flex-1 flex-col justify-between p-5 sm:p-6">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-bold uppercase tracking-wider text-[#6b3df0]">
                        {pass.organization_name || "SSN Lakshya"}
                      </span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[10px] font-black uppercase ${
                          pass.status === "ACTIVE"
                            ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400"
                            : "bg-zinc-500/15 text-zinc-600 dark:text-zinc-400"
                        }`}
                      >
                        {pass.status}
                      </span>
                    </div>
                    <h2 className="mt-1.5 text-lg font-black leading-snug">{pass.event_title}</h2>
                    <div className="mt-1 text-xs font-bold text-[#6b6b4f] dark:text-amber-300">{pass.ticket_type_name}</div>

                    <div className="mt-4 space-y-1.5 text-xs text-[var(--text-secondary)]">
                      {pass.event_start_at && (
                        <div className="flex items-center gap-1.5">
                          <Calendar className="h-3.5 w-3.5 text-[#6b3df0]" />
                          {new Date(pass.event_start_at).toLocaleString("en-IN")}
                        </div>
                      )}
                      {pass.venue_name && (
                        <div className="flex items-center gap-1.5">
                          <MapPin className="h-3.5 w-3.5 text-[#6b6b4f]" />
                          {pass.venue_name}
                        </div>
                      )}
                    </div>
                  </div>

                  <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-dashed border-[var(--border)] pt-4">
                    <div>
                      <div className="text-[10px] uppercase text-[var(--text-secondary)]">Pass Ref</div>
                      <div className="font-mono text-xs font-bold">{pass.ticket_reference}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      {pass.qr_token && (
                        <button
                          type="button"
                          onClick={() => setZoomPass(pass)}
                          className="inline-flex min-h-[36px] items-center gap-1.5 rounded-full bg-[#f3effd] px-3.5 py-1.5 text-xs font-bold text-[#6b3df0] hover:bg-[#e8e0fc] dark:bg-[#20193a] dark:text-[#b49eff]"
                        >
                          <Maximize2 className="h-3.5 w-3.5" /> Enlarge QR
                        </button>
                      )}
                      {pass.status === "ACTIVE" && (
                        <button
                          type="button"
                          onClick={() => void handleDownloadPdf(pass)}
                          className="inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--bg)] px-3.5 py-1.5 text-xs font-semibold hover:border-[#6b3df0]"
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
                      {pass.status}
                    </div>
                  )}
                </button>
              </div>
            ))}
          </div>
        ) : (
          <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-10 text-center">
            <Ticket className="mx-auto h-10 w-10 text-[#6b3df0]" />
            <h2 className="mt-3 text-lg font-bold">No passes in this section</h2>
            <p className="mt-1 text-sm text-[var(--text-secondary)]">Explore campus events and register in one click.</p>
            <Link href="/" className="mt-4 inline-block rounded-full bg-[#6b3df0] px-5 py-2 text-xs font-bold text-white">
              Explore Events
            </Link>
          </div>
        )
      )}

      {tab === "PENDING" && (
        <div className="space-y-3">
          {!pendingBookings.length ? (
            <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-10 text-center text-sm text-[var(--text-secondary)]">
              No payments pending bank reconciliation.
            </div>
          ) : (
            pendingBookings.map((b) => (
              <div
                key={b.id}
                className="flex flex-col justify-between gap-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 sm:flex-row sm:items-center"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <Clock className="h-4 w-4 text-amber-500" />
                    <span className="font-mono text-xs font-bold text-[#6b3df0]">{b.booking_reference}</span>
                    <span className="rounded-full bg-amber-500/15 px-2.5 py-0.5 text-[10px] font-bold text-amber-700 dark:text-amber-300">
                      {b.status === "PENDING_PAYMENT" ? "Awaiting UPI Payment" : "Awaiting Finance Reconciliation"}
                    </span>
                  </div>
                  <div className="mt-1 font-bold">{b.event_title || b.festival_name || "Paid Booking"}</div>
                  <div className="text-xs text-[var(--text-secondary)]">
                    Amount: {formatPaiseToInr(b.total_amount_paise)} · Tickets mint automatically upon Finance verification.
                  </div>
                </div>
                <Link
                  href={`/bookings/${b.id}/pay`}
                  className="inline-flex min-h-[38px] items-center justify-center rounded-full bg-[#6b3df0] px-5 py-2 text-xs font-bold text-white"
                >
                  {b.status === "PENDING_PAYMENT" ? "Complete UPI Payment" : "Check Verification Status"}
                </Link>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "HISTORY" && (
        loadingBookings ? (
          <div className="h-48 animate-pulse rounded-3xl bg-[var(--surface)]" />
        ) : (
          <div className="space-y-3">
            {(bookings || []).map((b) => (
              <div
                key={b.id}
                className="flex flex-col justify-between gap-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 sm:flex-row sm:items-center"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-[#6b3df0]">{b.booking_reference}</span>
                    <span className="rounded-full bg-[#f3effd] px-2.5 py-0.5 text-[10px] font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
                      {b.status}
                    </span>
                  </div>
                  <div className="mt-1 font-bold">{b.event_title || b.festival_name || "Campus Booking"}</div>
                  <div className="text-xs text-[var(--text-secondary)]">
                    {new Date(b.created_at).toLocaleString("en-IN")} ·{" "}
                    {b.total_amount_paise === 0 ? "Free" : formatPaiseToInr(b.total_amount_paise)}
                  </div>
                </div>

                <div className="flex flex-wrap gap-2">
                  {b.booking_type === "PAID" && (b.status === "PENDING_PAYMENT" || b.status === "PENDING_VERIFICATION") && (
                    <Link
                      href={`/bookings/${b.id}/pay`}
                      className="inline-flex min-h-[38px] items-center justify-center rounded-full bg-[#6b3df0] px-4 py-1.5 text-xs font-bold text-white"
                    >
                      {b.status === "PENDING_PAYMENT" ? "Complete UPI Payment" : "View Verification Status"}
                    </Link>
                  )}
                  {b.booking_type === "FREE" && b.status === "CONFIRMED" && (
                    <button
                      type="button"
                      disabled={cancelMutation.isPending}
                      onClick={() => cancelMutation.mutate(b.id)}
                      className="inline-flex min-h-[38px] items-center justify-center gap-1.5 rounded-full border border-red-500/40 px-4 py-1.5 text-xs font-semibold text-red-500 hover:bg-red-500/10"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      Cancel Registration
                    </button>
                  )}
                </div>
              </div>
            ))}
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
