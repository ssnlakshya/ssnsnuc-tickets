"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, Minus, Plus, Users } from "lucide-react";
import { ApiClientError, formatPaiseToInr } from "@ssnsnuc/api-client";
import type { BookingSummary, EventDetail } from "@ssnsnuc/shared-types";
import { api, resolveMediaUrl } from "@/lib/api";
import { useAuth } from "@/components/providers";

interface TeamMemberDraft {
  full_name: string;
  email: string;
  phone: string;
  institution: string;
  roll_number: string;
}

export default function EventBookPage() {
  const params = useParams<{ slug: string }>();
  const router = useRouter();
  const { user } = useAuth();

  const [selectedTierId, setSelectedTierId] = useState<string>("");
  const [quantity, setQuantity] = useState(1);
  const [teamName, setTeamName] = useState("");
  const [members, setMembers] = useState<TeamMemberDraft[]>([]);
  const [formResponses, setFormResponses] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  const { data: event, isLoading } = useQuery<EventDetail>({
    queryKey: ["event-book", params.slug],
    queryFn: async () => {
      const d = await api.get<EventDetail>(`/api/v1/events/${params.slug}`);
      if (d.ticket_types.length > 0) {
        setSelectedTierId(d.ticket_types[0].id);
      }
      if (d.is_team_event) {
        setMembers(
          Array.from({ length: d.min_team_size }, () => ({
            full_name: "",
            email: "",
            phone: "",
            institution: "SSN",
            roll_number: "",
          }))
        );
      }
      return d;
    },
  });

  const activeTier = event?.ticket_types.find((t) => t.id === selectedTierId) || event?.ticket_types[0];
  const isFreeSelection = activeTier ? activeTier.price_paise === 0 : true;

  const freeBookingMutation = useMutation({
    mutationFn: async () => {
      if (!event || !activeTier) throw new Error("Select a ticket tier.");
      const idemKey = `free-${event.id}-${user?.id || "anon"}-${Date.now()}`;
      return api.post<BookingSummary>(
        "/api/v1/bookings/free",
        {
          event_id: event.id,
          items: [{ ticket_type_id: activeTier.id, quantity }],
          is_team_booking: event.is_team_event,
          team_name: event.is_team_event ? teamName : undefined,
          attendees: event.is_team_event
            ? members.map((m, idx) => ({ ...m, is_team_leader: idx === 0 }))
            : [],
          form_responses: formResponses,
        },
        { "Idempotency-Key": idemKey }
      );
    },
    onSuccess: () => {
      router.push("/tickets?booked=1");
    },
    onError: (err) => {
      setError(err instanceof ApiClientError ? err.message : "Could not complete registration.");
    },
  });

  const paidBookingMutation = useMutation({
    mutationFn: async () => {
      if (!event || !activeTier) throw new Error("Select a ticket tier.");
      const idemKey = `paid-${event.id}-${user?.id || "anon"}-${Date.now()}`;
      return api.post<BookingSummary>(
        "/api/v1/payments/bookings/paid",
        {
          event_id: event.id,
          items: [{ ticket_type_id: activeTier.id, quantity }],
          is_team_booking: event.is_team_event,
          team_name: event.is_team_event ? teamName : undefined,
          attendees: event.is_team_event
            ? members.map((m, idx) => ({ ...m, is_team_leader: idx === 0 }))
            : [],
          form_responses: formResponses,
        },
        { "Idempotency-Key": idemKey }
      );
    },
    onSuccess: (booking) => {
      router.push(`/bookings/${booking.id}/pay`);
    },
    onError: (err) => {
      setError(err instanceof ApiClientError ? err.message : "Could not initiate paid booking.");
    },
  });

  if (isLoading || !event) {
    return <div className="h-72 animate-pulse rounded-3xl bg-[var(--surface)]" />;
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
        <h1 className="text-xl font-bold">Sign in to register</h1>
        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          Sign in with your SSN, SNUC, or attendee account to lock your pass.
        </p>
        <Link href="/login" className="mt-5 inline-block rounded-full bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white">
          Sign in
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6 pb-20 lg:pb-8">
      <Link href={`/events/${event.slug}`} className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#6b3df0] hover:underline">
        <ArrowLeft className="h-4 w-4" /> Back to {event.title}
      </Link>

      {/* District-style Checkout Stepper */}
      <div className="mx-auto max-w-2xl px-2">
        <div className="flex items-center">
          <div className="flex items-center gap-2">
            <span className="flex h-6 w-6 items-center justify-center rounded-full border-2 border-[#6b3df0] bg-[var(--surface)]">
              <span className="h-2 w-2 rounded-full bg-[#6b3df0]" />
            </span>
            <span className="text-xs font-bold text-[var(--text-primary)]">Buyer details</span>
          </div>
          <div className="mx-3 h-[2px] flex-1 bg-[var(--border)]" />
          <div className="flex items-center gap-2">
            <span className="h-5 w-5 rounded-full border-2 border-[var(--border)] bg-[var(--bg)]" />
            <span className="text-xs font-semibold text-[var(--text-secondary)]">
              {isFreeSelection ? "Confirm pass" : "Review booking"}
            </span>
          </div>
        </div>
      </div>

      <div className="grid items-start gap-6 lg:grid-cols-12">
        <div className="ui-card rounded-3xl p-5 sm:p-7 lg:col-span-7">
          <div className="text-xs font-bold uppercase tracking-wider text-[var(--accent)]">{event.organization_name}</div>
          <h1 className="mt-1 text-2xl font-black tracking-tight sm:text-3xl">{event.title}</h1>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            {new Date(event.start_at).toLocaleString("en-IN")} · {event.venue_name || "Campus Venue"}
          </p>

          {error && (
            <div className="mt-4 rounded-2xl border border-red-500/40 bg-red-500/10 p-3.5 text-sm text-red-400">
              {error}
            </div>
          )}

        {/* Step 1: Select Ticket Tier */}
        <div className="mt-6 space-y-3">
          <h2 className="text-sm font-bold uppercase tracking-wider text-[var(--text-secondary)]">1. Select Pass</h2>
          {event.ticket_types.map((tt) => {
            const selected = activeTier?.id === tt.id;
            return (
              <button
                key={tt.id}
                type="button"
                onClick={() => {
                  setSelectedTierId(tt.id);
                  setQuantity(tt.min_per_booking);
                }}
                className={`flex w-full items-center justify-between rounded-2xl border p-4 text-left transition ${
                  selected
                    ? "border-indigo-500 bg-indigo-500/10"
                    : "border-[var(--border)] bg-[var(--bg)] hover:border-indigo-500/40"
                }`}
              >
                <div>
                  <div className="font-bold">{tt.name}</div>
                  <div className="text-xs text-[var(--text-secondary)]">{tt.available_count} remaining</div>
                </div>
                <div className="text-base font-black">{formatPaiseToInr(tt.price_paise)}</div>
              </button>
            );
          })}
        </div>

        {/* Quantity Stepper */}
        {activeTier && !event.is_team_event && (
          <div className="mt-5 flex items-center justify-between rounded-2xl border border-[var(--border)] bg-[var(--bg)] px-4 py-3">
            <span className="text-sm font-semibold">Quantity</span>
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setQuantity((q) => Math.max(activeTier.min_per_booking, q - 1))}
                className="flex h-9 w-9 items-center justify-center rounded-full border border-[var(--border)]"
              >
                <Minus className="h-4 w-4" />
              </button>
              <span className="w-6 text-center text-sm font-bold">{quantity}</span>
              <button
                type="button"
                onClick={() =>
                  setQuantity((q) => Math.min(activeTier.max_per_booking, activeTier.available_count, q + 1))
                }
                className="flex h-9 w-9 items-center justify-center rounded-full border border-[var(--border)]"
              >
                <Plus className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}

        {/* Team Details */}
        {event.is_team_event && (
          <div className="mt-6 space-y-4 rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-4">
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-sm font-bold">
                <Users className="h-4 w-4 text-indigo-400" />
                Team Details ({event.min_team_size}–{event.max_team_size} members)
              </h2>
              {members.length < event.max_team_size && (
                <button
                  type="button"
                  onClick={() =>
                    setMembers((m) => [
                      ...m,
                      { full_name: "", email: "", phone: "", institution: "SSN", roll_number: "" },
                    ])
                  }
                  className="text-xs font-semibold text-indigo-400 hover:underline"
                >
                  + Add Member
                </button>
              )}
            </div>

            <input
              required
              value={teamName}
              onChange={(e) => setTeamName(e.target.value)}
              placeholder="Team Name"
              className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3.5 py-2 text-base sm:text-sm"
            />

            {members.map((m, idx) => (
              <div key={idx} className="grid gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3 sm:grid-cols-3">
                <input
                  required
                  value={m.full_name}
                  onChange={(e) => {
                    const next = [...members];
                    next[idx].full_name = e.target.value;
                    setMembers(next);
                  }}
                  placeholder={idx === 0 ? "Team Leader Name" : `Member ${idx + 1} Name`}
                  className="rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-xs"
                />
                <input
                  required
                  type="email"
                  value={m.email}
                  onChange={(e) => {
                    const next = [...members];
                    next[idx].email = e.target.value;
                    setMembers(next);
                  }}
                  placeholder="Email"
                  className="rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-xs"
                />
                <input
                  value={m.roll_number}
                  onChange={(e) => {
                    const next = [...members];
                    next[idx].roll_number = e.target.value;
                    setMembers(next);
                  }}
                  placeholder="Roll Number"
                  className="rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-xs"
                />
              </div>
            ))}
          </div>
        )}

        {/* Custom Registration Form Fields */}
        {event.registration_fields.length > 0 && (
          <div className="mt-6 space-y-3">
            <h2 className="text-sm font-bold uppercase tracking-wider text-[var(--text-secondary)]">2. Registration Details</h2>
            {event.registration_fields.map((fld) => (
              <div key={fld.id}>
                <label className="mb-1 block text-xs font-semibold">
                  {fld.label} {fld.is_required ? "*" : ""}
                </label>
                {fld.field_type === "DROPDOWN" && fld.options_json ? (
                  <select
                    required={fld.is_required}
                    value={formResponses[fld.field_key] || ""}
                    onChange={(e) => setFormResponses((prev) => ({ ...prev, [fld.field_key]: e.target.value }))}
                    className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
                  >
                    <option value="">Select...</option>
                    {fld.options_json.map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    required={fld.is_required}
                    value={formResponses[fld.field_key] || ""}
                    onChange={(e) => setFormResponses((prev) => ({ ...prev, [fld.field_key]: e.target.value }))}
                    className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-base sm:text-sm"
                  />
                )}
              </div>
            ))}
          </div>
        )}

        {/* Summary + Action */}
        <div className="mt-8 space-y-4 border-t border-[var(--border)] pt-6">
          {activeTier && (
            <div className="flex items-center justify-between rounded-2xl border border-[var(--border)] bg-[var(--bg)] px-4 py-3 text-sm">
              <div>
                <div className="font-bold">{activeTier.name} × {event.is_team_event ? 1 : quantity}</div>
                <div className="text-xs text-[var(--text-secondary)]">
                  {isFreeSelection
                    ? "Free pass — QR ticket is issued immediately."
                    : "Paid pass — complete UPI transfer & submit UTR for manual bank verification."}
                </div>
              </div>
              <div className="text-lg font-black">
                {isFreeSelection ? "FREE" : formatPaiseToInr(activeTier.price_paise * (event.is_team_event ? 1 : quantity))}
              </div>
            </div>
          )}

          {isFreeSelection ? (
            <button
              type="button"
              disabled={freeBookingMutation.isPending || !activeTier || activeTier.available_count < quantity}
              onClick={() => freeBookingMutation.mutate()}
              className="ui-btn flex min-h-[48px] w-full items-center justify-center gap-2 rounded-full bg-[var(--accent)] px-6 py-3 text-sm font-bold text-white hover:bg-[var(--accent-hover)] disabled:opacity-50"
            >
              <CheckCircle2 className="h-4 w-4" />
              {freeBookingMutation.isPending ? "Confirming your QR pass..." : "Confirm Free Registration"}
            </button>
          ) : (
            <button
              type="button"
              disabled={paidBookingMutation.isPending || !activeTier || activeTier.available_count < quantity}
              onClick={() => paidBookingMutation.mutate()}
              className="ui-btn flex min-h-[48px] w-full items-center justify-center gap-2 rounded-full bg-zinc-950 px-6 py-3 text-sm font-bold text-white hover:bg-zinc-800 dark:bg-[#6b3df0] dark:hover:bg-[#5a2ee0] disabled:opacity-50"
            >
              {paidBookingMutation.isPending
                ? "Reserving seats..."
                : `Review & Pay (${formatPaiseToInr((activeTier?.price_paise || 0) * quantity)})`}
            </button>
          )}
        </div>
        </div>

        {/* Right Sticky Order Summary Card */}
        <div className="lg:col-span-5">
          <div className="space-y-4 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm lg:sticky lg:top-24">
            <div className="flex items-start gap-3">
              {event.poster_url && (
                <img
                  src={resolveMediaUrl(event.poster_url)}
                  alt={event.title}
                  className="h-16 w-16 shrink-0 rounded-xl object-cover"
                />
              )}
              <div className="min-w-0">
                <div className="text-sm font-black leading-snug">{event.title}</div>
                <div className="mt-1 text-xs text-[var(--text-secondary)]">
                  {event.venue_name || event.organization_name}
                </div>
              </div>
            </div>
            <div className="border-t border-[var(--border)] pt-3 text-xs text-[var(--text-secondary)]">
              <div>
                Buyer: <strong className="text-[var(--text-primary)]">{user.profile?.full_name || user.email}</strong>
              </div>
              <div className="mt-0.5">{user.email}</div>
            </div>
            {activeTier && (
              <div className="flex items-center justify-between border-t border-[var(--border)] pt-3 text-sm font-bold">
                <span>
                  {event.is_team_event ? 1 : quantity} × {activeTier.name}
                </span>
                <span>{isFreeSelection ? "FREE" : formatPaiseToInr(activeTier.price_paise * (event.is_team_event ? 1 : quantity))}</span>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
