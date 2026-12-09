"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, Calendar, CheckCircle2, MapPin, Share2, ShieldAlert, Users } from "lucide-react";
import type { EventDetail } from "@ssnsnuc/shared-types";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";
import { EventCard } from "@/components/EventCard";

export default function EventDetailPage() {
  const params = useParams<{ slug: string }>();
  const router = useRouter();
  const qc = useQueryClient();
  const { user } = useAuth();
  const [copied, setCopied] = useState(false);

  const { data: event, isLoading, isError } = useQuery<EventDetail>({
    queryKey: ["event-detail", params.slug],
    queryFn: () => api.get<EventDetail>(`/api/v1/events/${params.slug}`),
  });

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!event) return;
      if (event.is_saved) {
        await api.delete(`/api/v1/events/${event.id}/save`);
      } else {
        await api.post(`/api/v1/events/${event.id}/save`);
      }
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["event-detail", params.slug] }),
  });

  if (isLoading) {
    return <div className="h-96 animate-pulse rounded-3xl bg-[var(--surface)]" />;
  }

  if (isError || !event) {
    return (
      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-10 text-center">
        <h1 className="text-xl font-bold">Event not found</h1>
        <Link href="/" className="mt-4 inline-block text-sm font-semibold text-indigo-400">
          Back to Explore
        </Link>
      </div>
    );
  }

  const start = new Date(event.start_at);
  const end = new Date(event.end_at);
  const ctaLabel: Record<string, string> = {
    REGISTER_FREE: "Register for Free",
    BOOK_TICKETS: "Book Tickets",
    SOLD_OUT: "Sold Out",
    REGISTRATION_CLOSED: "Registration Closed",
    COMING_SOON: "Coming Soon",
    JOIN_WAITLIST: "Join Waitlist",
    CANCELLED: "Event Cancelled",
  };
  const canBook = event.cta_state === "REGISTER_FREE" || event.cta_state === "BOOK_TICKETS" || event.cta_state === "JOIN_WAITLIST";

  const handleShare = async () => {
    await navigator.clipboard.writeText(window.location.href);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="space-y-8 pb-24 sm:space-y-10 lg:pb-0">
      {/* Banner — tall enough on mobile phones so title & actions never clip */}
      <div className="relative overflow-hidden rounded-3xl border border-[var(--border)] bg-[var(--surface)]">
        <div className="relative min-h-[260px] w-full overflow-hidden bg-zinc-900 sm:min-h-[340px] lg:aspect-[21/9]">
          {event.banner_url || event.poster_url ? (
            <img
              src={event.banner_url || event.poster_url || ""}
              alt={event.title}
              className="absolute inset-0 h-full w-full object-cover"
            />
          ) : null}
          <div className="absolute inset-0 bg-gradient-to-t from-black via-black/55 to-black/15" />
        </div>
        <div className="absolute bottom-0 left-0 right-0 flex flex-col justify-between gap-4 p-5 text-white sm:flex-row sm:items-end sm:p-8">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              {event.category_name && (
                <span className="rounded-full bg-indigo-600 px-3 py-1 text-xs font-bold">{event.category_name}</span>
              )}
              <Link
                href={`/clubs/${event.organization_slug}`}
                className="rounded-full bg-white/15 px-3 py-1 text-xs font-semibold backdrop-blur-md hover:bg-white/25"
              >
                {event.organization_name}
              </Link>
            </div>
            <h1 className="mt-2.5 text-xl font-black leading-tight tracking-tight sm:mt-3 sm:text-4xl">{event.title}</h1>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={() => (user ? saveMutation.mutate() : router.push("/login"))}
              className={`inline-flex min-h-[40px] items-center gap-1.5 rounded-full border px-4 py-2 text-xs font-semibold backdrop-blur-md ${
                event.is_saved ? "border-amber-400 bg-amber-500/20 text-amber-300" : "border-white/25 bg-black/45 text-white"
              }`}
            >
              <Bookmark className="h-4 w-4" />
              {event.is_saved ? "Saved" : "Save"}
            </button>
            <button
              type="button"
              onClick={() => void handleShare()}
              className="inline-flex min-h-[40px] items-center gap-1.5 rounded-full border border-white/25 bg-black/45 px-4 py-2 text-xs font-semibold text-white backdrop-blur-md"
            >
              <Share2 className="h-4 w-4" />
              {copied ? "Link Copied" : "Share"}
            </button>
          </div>
        </div>
      </div>

      {/* Main Content + Sticky Checkout Card */}
      <div className="grid gap-8 lg:grid-cols-12">
        <div className="space-y-8 lg:col-span-8">
          <div className="grid gap-4 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 sm:grid-cols-3">
            <div className="flex items-start gap-3">
              <Calendar className="mt-0.5 h-5 w-5 shrink-0 text-indigo-400" />
              <div>
                <div className="text-xs font-semibold text-[var(--text-secondary)]">Date &amp; Time</div>
                <div className="mt-0.5 text-sm font-bold">
                  {start.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}
                </div>
                <div className="text-xs text-[var(--text-secondary)]">
                  {start.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })} –{" "}
                  {end.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}
                </div>
              </div>
            </div>
            <div className="flex items-start gap-3">
              <MapPin className="mt-0.5 h-5 w-5 shrink-0 text-amber-400" />
              <div>
                <div className="text-xs font-semibold text-[var(--text-secondary)]">Venue</div>
                <div className="mt-0.5 text-sm font-bold">{event.venue_name || "Campus Venue TBA"}</div>
              </div>
            </div>
            <div className="flex items-start gap-3">
              <Users className="mt-0.5 h-5 w-5 shrink-0 text-emerald-400" />
              <div>
                <div className="text-xs font-semibold text-[var(--text-secondary)]">Eligibility</div>
                <div className="mt-0.5 text-sm font-bold">{event.eligibility_policy.replace("_", " ")}</div>
                {event.is_team_event && (
                  <div className="text-xs text-[var(--text-secondary)]">
                    Team ({event.min_team_size}–{event.max_team_size} members)
                  </div>
                )}
              </div>
            </div>
          </div>

          <section className="space-y-3">
            <h2 className="text-xl font-bold">About the Event</h2>
            <p className="whitespace-pre-line text-sm leading-relaxed text-[var(--text-secondary)]">
              {event.description || event.short_description}
            </p>
          </section>

          {event.highlights && event.highlights.length > 0 && (
            <section className="space-y-3">
              <h2 className="text-xl font-bold">Highlights</h2>
              <ul className="grid gap-2 sm:grid-cols-2">
                {event.highlights.map((h, i) => (
                  <li key={i} className="flex items-center gap-2 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-3 text-sm">
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                    {h}
                  </li>
                ))}
              </ul>
            </section>
          )}

          {event.rules && (
            <section className="space-y-2 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5">
              <h2 className="flex items-center gap-2 text-base font-bold">
                <ShieldAlert className="h-4 w-4 text-amber-400" />
                Rules &amp; Guidelines
              </h2>
              <p className="text-sm text-[var(--text-secondary)]">{event.rules}</p>
            </section>
          )}

          {event.faqs.length > 0 && (
            <section className="space-y-3">
              <h2 className="text-xl font-bold">FAQs</h2>
              <div className="space-y-2">
                {event.faqs.map((faq) => (
                  <div key={faq.id} className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
                    <div className="font-semibold">{faq.question}</div>
                    <div className="mt-1 text-sm text-[var(--text-secondary)]">{faq.answer}</div>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>

        {/* Desktop & Tablet Ticket Card (visible on mobile too above sticky bar if desired, sticky on lg+) */}
        <aside className="lg:col-span-4">
          <div className="space-y-4 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-xl sm:p-6 lg:sticky lg:top-24">
            <div className="text-xs font-bold uppercase tracking-wider text-indigo-400">Passes &amp; Categories</div>
            <div className="space-y-2.5">
              {event.ticket_types.map((tt) => (
                <div key={tt.id} className="flex items-center justify-between gap-2 rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-3.5">
                  <div className="min-w-0">
                    <div className="truncate text-sm font-bold">{tt.name}</div>
                    <div className="text-xs text-[var(--text-secondary)]">{tt.available_count} left</div>
                  </div>
                  <div className="shrink-0 text-sm font-extrabold">{formatPaiseToInr(tt.price_paise)}</div>
                </div>
              ))}
            </div>
            <button
              type="button"
              disabled={!canBook}
              onClick={() => router.push(`/events/${event.slug}/book`)}
              className="hidden w-full rounded-full bg-indigo-600 py-3.5 text-sm font-bold text-white transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:bg-zinc-700 lg:block"
            >
              {ctaLabel[event.cta_state] || event.cta_state}
            </button>
            {event.refund_policy && (
              <p className="text-[11px] text-[var(--text-secondary)]">{event.refund_policy}</p>
            )}
          </div>
        </aside>
      </div>

      {/* Mobile & Tablet Sticky Bottom CTA (clears 5-tab bar on <md and sits at bottom on md..lg) */}
      <div className="fixed bottom-[60px] left-0 right-0 z-30 flex items-center justify-between border-t border-[var(--border)] bg-[var(--surface)]/95 px-4 py-3 backdrop-blur-xl md:bottom-0 lg:hidden">
        <div>
          <div className="text-xs text-[var(--text-secondary)]">Starting from</div>
          <div className="text-base font-black">{event.is_free ? "FREE" : formatPaiseToInr(event.min_price_paise)}</div>
        </div>
        <button
          type="button"
          disabled={!canBook}
          onClick={() => router.push(`/events/${event.slug}/book`)}
          className="min-h-[44px] rounded-full bg-indigo-600 px-6 py-2.5 text-sm font-bold text-white disabled:bg-zinc-700"
        >
          {ctaLabel[event.cta_state] || event.cta_state}
        </button>
      </div>

      {event.related_events.length > 0 && (
        <section className="space-y-4">
          <h2 className="text-xl font-bold">More on Campus</h2>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {event.related_events.map((rel) => (
              <EventCard key={rel.id} event={rel} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
