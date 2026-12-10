"use client";

import { useParams } from "next/navigation";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, CreditCard, Ticket } from "lucide-react";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import type { BookingSummary } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { StatusBadge } from "@/components/ui/StatusBadge";

export default function BookingDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { data: bookings, isLoading } = useQuery<BookingSummary[]>({
    queryKey: ["my-bookings"],
    queryFn: () => api.get<BookingSummary[]>("/api/v1/bookings/my"),
  });

  const booking = (bookings || []).find((b) => b.id === id);

  if (isLoading) {
    return <div className="h-40 animate-pulse rounded-2xl bg-[var(--surface)]" />;
  }

  if (!booking) {
    return (
      <div className="mx-auto max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
        <h1 className="text-lg font-black">Booking not found</h1>
        <Link href="/bookings" className="mt-4 inline-block text-sm font-bold text-[#6b3df0]">
          Back to My Bookings
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <Link href="/bookings" className="inline-flex items-center gap-1.5 text-xs font-bold text-[#6b3df0]">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to My Bookings
      </Link>

      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="font-mono text-xs font-bold text-[#6b3df0]">{booking.booking_reference}</div>
            <h1 className="mt-1 text-2xl font-black">{booking.event_title || booking.festival_name || "Booking"}</h1>
          </div>
          <StatusBadge status={booking.payment_attempt?.status === "ON_HOLD" ? "ON_HOLD" : booking.status} />
        </div>

        <dl className="mt-6 grid gap-4 border-t border-[var(--border)] pt-5 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-xs text-[var(--text-secondary)]">Type</dt>
            <dd className="font-bold">{booking.booking_type}</dd>
          </div>
          <div>
            <dt className="text-xs text-[var(--text-secondary)]">Amount</dt>
            <dd className="font-bold">{formatPaiseToInr(booking.total_amount_paise)}</dd>
          </div>
          <div>
            <dt className="text-xs text-[var(--text-secondary)]">Tickets Issued</dt>
            <dd className="font-bold">{booking.tickets?.length || 0}</dd>
          </div>
        </dl>

        <div className="mt-6 flex flex-wrap gap-3">
          {booking.booking_type === "PAID" && (booking.status === "PENDING_PAYMENT" || booking.status === "PENDING_VERIFICATION" || booking.status === "REJECTED") && (
            <Link
              href={`/bookings/${booking.id}/pay`}
              className="ui-btn inline-flex items-center gap-2 rounded-full bg-[var(--accent)] px-5 py-2.5 text-xs font-bold text-white"
            >
              <CreditCard className="h-4 w-4" />{" "}
              {booking.status === "PENDING_PAYMENT" ? "Pay & Submit UTR" : "View Payment Verification Status"}
            </Link>
          )}
          {booking.status === "CONFIRMED" && (
            <Link
              href="/tickets"
              className="inline-flex items-center gap-2 rounded-full bg-[#6b3df0] px-5 py-2.5 text-xs font-bold text-white"
            >
              <Ticket className="h-4 w-4" /> Open QR Passes
            </Link>
          )}
        </div>
      </div>
    </div>
  );
}
