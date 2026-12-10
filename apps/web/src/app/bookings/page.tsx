"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { CreditCard, Receipt, Ticket } from "lucide-react";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import type { BookingSummary } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";
import { StatusBadge } from "@/components/ui/StatusBadge";

export default function BookingsPage() {
  const { user } = useAuth();
  const { data: bookings, isLoading } = useQuery<BookingSummary[]>({
    queryKey: ["my-bookings"],
    queryFn: () => api.get<BookingSummary[]>("/api/v1/bookings/my"),
    enabled: Boolean(user),
  });

  if (!user) {
    return (
      <div className="mx-auto max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center shadow-sm">
        <Receipt className="mx-auto h-9 w-9 text-[#6b3df0]" />
        <h1 className="mt-3 text-xl font-black">Sign in to view your bookings</h1>
        <Link href="/login?redirect=/bookings" className="mt-5 inline-block rounded-full bg-[#6b3df0] px-6 py-2.5 text-sm font-bold text-white">
          Sign in
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black tracking-tight">My Bookings</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Track free registrations, UPI payment submissions, and verified tickets.
          </p>
        </div>
        <Link href="/tickets" className="inline-flex items-center gap-2 rounded-full bg-[#6b3df0] px-5 py-2 text-xs font-bold text-white">
          <Ticket className="h-4 w-4" /> View QR Passes
        </Link>
      </div>

      {isLoading ? (
        <div className="h-40 animate-pulse rounded-2xl bg-[var(--surface)]" />
      ) : !bookings?.length ? (
        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-10 text-center text-sm text-[var(--text-secondary)]">
          No bookings yet. Explore campus events to book your first pass!
        </div>
      ) : (
        <div className="space-y-3">
          {bookings.map((b) => (
            <div
              key={b.id}
              className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm"
            >
              <div>
                <div className="font-mono text-xs font-bold text-[#6b3df0]">{b.booking_reference}</div>
                <div className="mt-0.5 text-base font-bold">{b.event_title || b.festival_name || "Event Booking"}</div>
                <div className="mt-1 text-xs text-[var(--text-secondary)]">
                  {b.booking_type} · {formatPaiseToInr(b.total_amount_paise)} ·{" "}
                  {new Date(b.created_at).toLocaleString("en-IN")}
                </div>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={b.payment_attempt?.status === "ON_HOLD" ? "ON_HOLD" : b.status} />
                {b.booking_type === "PAID" && (b.status === "PENDING_PAYMENT" || b.status === "PENDING_VERIFICATION") && (
                  <Link
                    href={`/bookings/${b.id}/pay`}
                    className="ui-btn inline-flex items-center gap-1.5 rounded-full bg-[var(--accent)] px-4 py-1.5 text-xs font-bold text-white"
                  >
                    <CreditCard className="h-3.5 w-3.5" />{" "}
                    {b.status === "PENDING_PAYMENT" ? "Pay & Submit UTR" : "Payment Status"}
                  </Link>
                )}
                <Link
                  href={`/bookings/${b.id}`}
                  className="rounded-full border border-[var(--border)] px-4 py-1.5 text-xs font-semibold hover:border-[#6b3df0]"
                >
                  Details
                </Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
