"use client";

import { useState } from "react";
import Link from "next/link";
import { Bookmark, MapPin, Tag, Users } from "lucide-react";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import type { EventSummary } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";
import { useToast } from "@/components/ui/ToastProvider";

export function EventCard({
  event,
  initialSaved = false,
}: {
  event: EventSummary;
  initialSaved?: boolean;
}) {
  const { user } = useAuth();
  const { pushToast } = useToast();
  const [saved, setSaved] = useState(initialSaved);
  const [saving, setSaving] = useState(false);
  const [imgFailed, setImgFailed] = useState(false);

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
        pushToast({ title: "Removed from saved events", tone: "info" });
      } else {
        await api.post(`/api/v1/events/${event.id}/save`, {});
        setSaved(true);
        pushToast({ title: "Event saved to your list", tone: "success" });
      }
    } catch {
      pushToast({ title: "Could not update saved status", tone: "error" });
    } finally {
      setSaving(false);
    }
  };

  return (
    <Link href={`/events/${event.slug}`} className="group flex flex-col focus-visible:outline-none">
      {/* District-inspired 3:4 Portrait Poster Card */}
      <div className="relative aspect-[3/4] w-full overflow-hidden rounded-[20px] bg-[var(--surface-elevated)] shadow-[var(--shadow-card)] ring-1 ring-black/5 transition-all duration-200 group-hover:-translate-y-1 group-hover:shadow-[var(--shadow-hover)] dark:ring-white/10">
        {event.poster_url && !imgFailed ? (
          <img
            src={event.poster_url}
            alt={event.title}
            loading="lazy"
            onError={() => setImgFailed(true)}
            className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
          />
        ) : (
          <div className="flex h-full w-full flex-col items-center justify-center bg-gradient-to-br from-[#6b3df0]/20 via-[var(--surface-elevated)] to-amber-500/15 p-5 text-center">
            <span className="text-[10px] font-extrabold uppercase tracking-widest text-[var(--accent)]">
              {event.category_name || "Campus Event"}
            </span>
            <span className="mt-2 line-clamp-3 text-sm font-extrabold text-[var(--text-primary)]">
              {event.title}
            </span>
            <span className="mt-1 text-[11px] font-semibold text-[var(--text-secondary)]">
              {event.organization_name}
            </span>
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
              className={`ui-btn flex h-9 w-9 shrink-0 items-center justify-center rounded-full backdrop-blur-md ${
                saved
                  ? "bg-[var(--accent)] text-white"
                  : "bg-black/45 text-white hover:bg-black/70"
              }`}
            >
              <Bookmark className={`h-3.5 w-3.5 ${saved ? "fill-current" : ""}`} />
            </button>
          )}
        </div>

        {/* Availability warning chip when low seats */}
        {event.total_available > 0 && event.total_available <= 10 ? (
          <div className="absolute bottom-11 left-3 rounded-full bg-amber-500/95 px-2.5 py-0.5 text-[10px] font-extrabold text-zinc-950 shadow">
            Only {event.total_available} left
          </div>
        ) : event.total_available <= 0 ? (
          <div className="absolute bottom-11 left-3 rounded-full bg-zinc-900/90 px-2.5 py-0.5 text-[10px] font-bold text-white">
            Sold Out
          </div>
        ) : null}

        {/* Signature District Royal Purple Price Band */}
        <div className="absolute inset-x-0 bottom-0 flex items-center gap-1.5 bg-[var(--accent)] px-3.5 py-2.5 text-[11px] font-bold tracking-wide text-white">
          <Tag className="h-3.5 w-3.5 shrink-0 opacity-90" />
          <span className="truncate">
            {event.is_free ? "FREE REGISTRATION" : `From ${formatPaiseToInr(event.min_price_paise)}`}
          </span>
        </div>
      </div>

      {/* Editorial metadata below poster */}
      <div className="mt-2.5 space-y-1 px-0.5">
        <div className="truncate text-[11px] font-semibold text-[var(--accent-warm)]">
          {dateLabel}, {timeLabel}
        </div>
        <h3 className="line-clamp-2 text-[15px] font-bold leading-snug tracking-tight text-[var(--text-primary)] transition-colors duration-150 group-hover:text-[var(--accent)]">
          {event.title}
        </h3>
        <div className="flex items-center gap-1 truncate text-xs text-[var(--text-secondary)]">
          <span className="truncate font-medium text-[var(--text-primary)]/85">{event.organization_name}</span>
          {event.venue_name && (
            <>
              <span aria-hidden="true">·</span>
              <MapPin className="h-3 w-3 shrink-0 text-[var(--text-muted)]" />
              <span className="truncate">{event.venue_name}</span>
            </>
          )}
        </div>
      </div>
    </Link>
  );
}
