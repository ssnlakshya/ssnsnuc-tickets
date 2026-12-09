"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Calendar, Download, MapPin, QrCode, Ticket, XCircle } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import type { BookingSummary, TicketPass } from "@ssnsnuc/shared-types";
import { api, getStoredTokens } from "@/lib/api";
import { useAuth } from "@/components/providers";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function MyTicketsPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [tab, setTab] = useState<"PASSES" | "HISTORY">("PASSES");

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
      <div className="mx-auto max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
        <Ticket className="mx-auto h-9 w-9 text-indigo-400" />
        <h1 className="mt-3 text-xl font-bold">Sign in to view your passes</h1>
        <p className="mt-1 text-sm text-[var(--text-secondary)]">
          Access your confirmed QR tickets, downloadable PDFs, and booking history.
        </p>
        <Link href="/login" className="mt-5 inline-block rounded-full bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white">
          Sign in
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-black tracking-tight sm:text-3xl">My Tickets &amp; Bookings</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Present your digital QR pass with your institutional ID at event checkpoints.
          </p>
        </div>

        <div className="inline-flex rounded-full border border-[var(--border)] bg-[var(--surface)] p-1">
          <button
            type="button"
            onClick={() => setTab("PASSES")}
            className={`rounded-full px-4 py-1.5 text-xs font-bold transition ${
              tab === "PASSES" ? "bg-indigo-600 text-white" : "text-[var(--text-secondary)]"
            }`}
          >
            Digital Passes ({passes?.length || 0})
          </button>
          <button
            type="button"
            onClick={() => setTab("HISTORY")}
            className={`rounded-full px-4 py-1.5 text-xs font-bold transition ${
              tab === "HISTORY" ? "bg-indigo-600 text-white" : "text-[var(--text-secondary)]"
            }`}
          >
            Bookings ({bookings?.length || 0})
          </button>
        </div>
      </div>

      {tab === "PASSES" ? (
        loadingPasses ? (
          <div className="grid gap-5 md:grid-cols-2">
            {[1, 2].map((n) => (
              <div key={n} className="h-64 animate-pulse rounded-3xl bg-[var(--surface)]" />
            ))}
          </div>
        ) : passes && passes.length > 0 ? (
          <div className="grid gap-6 md:grid-cols-2">
            {passes.map((pass) => (
              <div
                key={pass.id}
                className="flex flex-col justify-between overflow-hidden rounded-3xl border border-[var(--border)] bg-[var(--surface)] shadow-xl sm:flex-row"
              >
                <div className="flex flex-1 flex-col justify-between p-5 sm:p-6">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-bold uppercase tracking-wider text-indigo-400">
                        {pass.organization_name || "SSN Lakshya"}
                      </span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[10px] font-black uppercase ${
                          pass.status === "ACTIVE"
                            ? "bg-emerald-500/15 text-emerald-400"
                            : "bg-zinc-500/20 text-zinc-400"
                        }`}
                      >
                        {pass.status}
                      </span>
                    </div>
                    <h2 className="mt-1.5 text-lg font-black leading-snug">{pass.event_title}</h2>
                    <div className="mt-1 text-xs font-semibold text-amber-400">{pass.ticket_type_name}</div>

                    <div className="mt-4 space-y-1.5 text-xs text-[var(--text-secondary)]">
                      {pass.event_start_at && (
                        <div className="flex items-center gap-1.5">
                          <Calendar className="h-3.5 w-3.5 text-indigo-400" />
                          {new Date(pass.event_start_at).toLocaleString("en-IN")}
                        </div>
                      )}
                      {pass.venue_name && (
                        <div className="flex items-center gap-1.5">
                          <MapPin className="h-3.5 w-3.5 text-amber-400" />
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
                    {pass.status === "ACTIVE" && (
                      <button
                        type="button"
                        onClick={() => void handleDownloadPdf(pass)}
                        className="inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--bg)] px-3.5 py-1.5 text-xs font-semibold hover:border-indigo-500"
                      >
                        <Download className="h-3.5 w-3.5" /> PDF
                      </button>
                    )}
                  </div>
                </div>

                {/* QR Panel */}
                <div className="flex flex-col items-center justify-center border-t border-dashed border-[var(--border)] bg-white p-5 text-zinc-950 sm:w-44 sm:border-l sm:border-t-0">
                  {pass.qr_token ? (
                    <>
                      <QRCodeSVG value={pass.qr_token} size={120} level="M" />
                      <div className="mt-2 text-[10px] font-bold tracking-wider text-zinc-600">{pass.attendee_name}</div>
                    </>
                  ) : (
                    <div className="flex flex-col items-center text-center text-xs text-zinc-500">
                      <QrCode className="mb-1 h-8 w-8" />
                      {pass.status}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-10 text-center">
            <Ticket className="mx-auto h-10 w-10 text-indigo-400" />
            <h2 className="mt-3 text-lg font-bold">No passes yet</h2>
            <p className="mt-1 text-sm text-[var(--text-secondary)]">Explore campus events and register for free in one click.</p>
            <Link href="/" className="mt-4 inline-block rounded-full bg-indigo-600 px-5 py-2 text-xs font-bold text-white">
              Explore Events
            </Link>
          </div>
        )
      ) : loadingBookings ? (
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
                  <span className="font-mono text-xs font-bold text-indigo-400">{b.booking_reference}</span>
                  <span className="rounded-full bg-indigo-500/15 px-2.5 py-0.5 text-[10px] font-bold text-indigo-300">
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
                    className="inline-flex min-h-[38px] items-center justify-center rounded-full bg-indigo-600 px-4 py-1.5 text-xs font-semibold text-white"
                  >
                    {b.status === "PENDING_PAYMENT" ? "Complete UPI Payment" : "View Verification Status"}
                  </Link>
                )}
                {b.booking_type === "FREE" && b.status === "CONFIRMED" && (
                  <button
                    type="button"
                    disabled={cancelMutation.isPending}
                    onClick={() => cancelMutation.mutate(b.id)}
                    className="inline-flex min-h-[38px] items-center justify-center gap-1.5 rounded-full border border-red-500/40 px-4 py-1.5 text-xs font-semibold text-red-400 hover:bg-red-500/10"
                  >
                    <XCircle className="h-3.5 w-3.5" />
                    Cancel Registration
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
