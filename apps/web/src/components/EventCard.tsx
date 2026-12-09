"use client";

import { useState } from "react";
import Link from "next/link";
import { Bookmark, MapPin, Tag, Users } from "lucide-react";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import type { EventSummary } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";

export function EventCard({
  event,
  initialSaved = false,
}: {
  event: EventSummary;
  initialSaved?: boolean;
}) {
  const { user } = useAuth();
  const [saved, setSaved] = useState(initialSaved);
  const [saving, setSaving] = useState(false);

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

  const handleToggleSave = async (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (!user || saving) return;
    setSaving(true);
    try {
      if (saved) {
        await api.delete(`/api/v1/events/${event.id}/save`);
        setSaved(false);
      } else {
        await api.post(`/api/v1/events/${event.id}/save`, {});
        setSaved(true);
      }
    } catch {
      // ignore toggle failure
    } finally {
      setSaving(false);
    }
  };

  return (
    <Link href={`/events/${event.slug}`} className="group flex flex-col">
      {/* District-inspired 3:4 Portrait Poster Card */}
      <div className="relative aspect-[3/4] w-full overflow-hidden rounded-2xl bg-[var(--surface-elevated)] shadow-sm ring-1 ring-black/5 transition duration-300 group-hover:-translate-y-1 group-hover:shadow-xl group-hover:shadow-[#6b3df0]/15 dark:ring-white/10">
        {event.poster_url ? (
          <img
            src={event.poster_url}
            alt={event.title}
            className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-[#6b3df0]/20 via-[#f3effd] to-amber-500/15 p-4 text-center text-xs font-bold text-[#6b3df0] dark:from-[#6b3df0]/30 dark:to-[#13131a] dark:text-zinc-200">
            {event.organization_name}
          </div>
        )}

        {/* Top badges */}
        <div className="absolute left-3 right-3 top-3 flex items-start justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            {event.category_name && (
              <span className="rounded-full bg-black/65 px-2.5 py-1 text-[10px] font-bold tracking-wide text-white backdrop-blur-md">
                {event.category_name}
              </span>
            )}
            {event.is_team_event && (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-400 px-2 py-1 text-[10px] font-extrabold text-zinc-950">
                <Users className="h-3 w-3" /> Team
              </span>
            )}
          </div>

          {user && (
            <button
              type="button"
              onClick={handleToggleSave}
              aria-label={saved ? "Remove from saved" : "Save event"}
              className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full backdrop-blur-md transition ${
                saved
                  ? "bg-[#6b3df0] text-white"
                  : "bg-black/45 text-white hover:bg-black/70"
              }`}
            >
              <Bookmark className={`h-3.5 w-3.5 ${saved ? "fill-current" : ""}`} />
            </button>
          )}
        </div>

        {/* Signature District Royal Purple Price / Offer Band */}
        <div className="absolute inset-x-0 bottom-0 flex items-center gap-1.5 bg-[#6b3df0] px-3 py-2 text-[11px] font-bold tracking-wide text-white">
          <Tag className="h-3.5 w-3.5 shrink-0 opacity-90" />
          <span className="truncate">
            {event.is_free ? "FREE REGISTRATION" : `Passes from ${formatPaiseToInr(event.min_price_paise)}`}
          </span>
        </div>
      </div>

      {/* Clean borderless editorial metadata below poster */}
      <div className="mt-2.5 space-y-1 px-0.5">
        <div className="truncate text-[11px] font-semibold text-[#6b6b4f] dark:text-amber-300">
          {dateLabel}, {timeLabel}
        </div>
        <h3 className="line-clamp-2 text-[15px] font-bold leading-snug tracking-tight text-[var(--text-primary)] group-hover:text-[#6b3df0]">
          {event.title}
        </h3>
        <div className="flex items-center gap-1 truncate text-xs text-[var(--text-secondary)]">
          <span className="font-medium text-[var(--text-primary)]/80">{event.organization_name}</span>
          {event.venue_name && (
            <>
              <span>·</span>
              <MapPin className="h-3 w-3 shrink-0 text-[var(--text-secondary)]" />
              <span className="truncate">{event.venue_name}</span>
            </>
          )}
        </div>
      </div>
    </Link>
  );
}
