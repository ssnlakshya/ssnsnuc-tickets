"use client";

import Link from "next/link";
import { Calendar, MapPin, Users } from "lucide-react";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import type { EventSummary } from "@ssnsnuc/shared-types";

export function EventCard({ event }: { event: EventSummary }) {
  const start = new Date(event.start_at);
  const dateLabel = start.toLocaleDateString("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
  const timeLabel = start.toLocaleTimeString("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <Link
      href={`/events/${event.slug}`}
      className="group flex flex-col overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--surface)] transition duration-200 hover:-translate-y-1 hover:border-indigo-500/50 hover:shadow-xl hover:shadow-indigo-500/10"
    >
      <div className="relative aspect-[16/10] w-full overflow-hidden bg-[var(--surface-elevated)]">
        {event.poster_url ? (
          <img
            src={event.poster_url}
            alt={event.title}
            className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-indigo-900/50 to-amber-900/30 text-xs font-semibold text-[var(--text-secondary)]">
            {event.organization_name}
          </div>
        )}
        <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/15 to-transparent" />
        <div className="absolute left-3 top-3 flex items-center gap-1.5">
          {event.category_name && (
            <span className="rounded-full bg-black/65 px-2.5 py-1 text-[11px] font-semibold text-white backdrop-blur-md">
              {event.category_name}
            </span>
          )}
          {event.is_team_event && (
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/90 px-2 py-1 text-[10px] font-bold text-black">
              <Users className="h-3 w-3" /> Team
            </span>
          )}
        </div>
        <div className="absolute bottom-3 right-3 rounded-full bg-white/95 px-3 py-1 text-xs font-extrabold text-zinc-950 shadow">
          {event.is_free ? "FREE" : `${formatPaiseToInr(event.min_price_paise)}+`}
        </div>
      </div>

      <div className="flex flex-1 flex-col justify-between p-4">
        <div>
          <div className="text-[11px] font-semibold uppercase tracking-wider text-indigo-400">
            {event.organization_name}
          </div>
          <h3 className="mt-1 line-clamp-2 text-base font-bold leading-snug tracking-tight group-hover:text-indigo-400">
            {event.title}
          </h3>
        </div>

        <div className="mt-3 space-y-1.5 border-t border-[var(--border)] pt-3 text-xs text-[var(--text-secondary)]">
          <div className="flex items-center gap-1.5">
            <Calendar className="h-3.5 w-3.5 shrink-0 text-indigo-400" />
            <span className="truncate">
              {dateLabel} · {timeLabel}
            </span>
          </div>
          {event.venue_name && (
            <div className="flex items-center gap-1.5">
              <MapPin className="h-3.5 w-3.5 shrink-0 text-amber-400" />
              <span className="truncate">{event.venue_name}</span>
            </div>
          )}
        </div>
      </div>
    </Link>
  );
}
