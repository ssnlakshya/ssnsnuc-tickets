"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Calendar, ChevronLeft, ChevronRight, MapPin, Pause, Play, Sparkles } from "lucide-react";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import type { EventSummary } from "@ssnsnuc/shared-types";

export function FeaturedCarousel({ events }: { events: EventSummary[] }) {
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);

  const count = events.length;
  const safeIndex = count > 0 ? index % count : 0;
  const active = events[safeIndex];

  useEffect(() => {
    if (paused || count <= 1) return;
    const timer = setInterval(() => {
      setIndex((i) => (i + 1) % count);
    }, 6500);
    return () => clearInterval(timer);
  }, [paused, count]);

  if (!active) return null;

  const start = new Date(active.start_at);
  const art = active.banner_url || active.poster_url;

  return (
    <section
      aria-roledescription="carousel"
      aria-label="Featured campus events"
      className="relative overflow-hidden rounded-[26px] border border-[var(--border)] bg-[#14131c] text-white shadow-xl"
    >
      <div className="relative grid min-h-[340px] lg:min-h-[400px] lg:grid-cols-12">
        <div className="relative z-10 flex flex-col justify-between p-6 sm:p-9 lg:col-span-7">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-violet-200 backdrop-blur-md">
              <Sparkles className="h-3.5 w-3.5 text-violet-300" />
              {active.festival_name || active.category_name || "Featured Campus Event"}
            </div>
            <h2 className="mt-4 text-2xl font-extrabold leading-tight tracking-tight text-white sm:text-4xl">
              {active.title}
            </h2>
            <p className="mt-2.5 line-clamp-2 max-w-xl text-sm text-zinc-300">
              {active.short_description || `Hosted by ${active.organization_name} for SSN & SNUC campus attendees.`}
            </p>
          </div>

          <div className="mt-6 space-y-5">
            <div className="flex flex-wrap items-center gap-4 text-xs font-medium text-zinc-200">
              <span className="inline-flex items-center gap-1.5">
                <Calendar className="h-3.5 w-3.5 text-violet-300" />
                {start.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })} ·{" "}
                {start.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <MapPin className="h-3.5 w-3.5 text-amber-300" />
                {active.venue_name || "Campus Venue"}
              </span>
              <span className="rounded-full bg-white/10 px-2.5 py-0.5 font-bold text-white">
                {active.is_free ? "FREE ENTRY" : formatPaiseToInr(active.min_price_paise)}
              </span>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <Link
                  href={`/events/${active.slug}`}
                  className="ui-btn inline-flex min-h-[42px] items-center rounded-full bg-[#6b3df0] px-6 py-2.5 text-sm font-bold text-white shadow-lg shadow-[#6b3df0]/30 hover:bg-[#5a2ee0]"
                >
                  {active.is_free ? "Register Free" : "Book Tickets"}
                </Link>
                <Link
                  href={`/clubs/${active.organization_slug}`}
                  className="inline-flex min-h-[42px] items-center rounded-full border border-white/20 bg-white/5 px-4 py-2 text-xs font-semibold text-zinc-100 hover:bg-white/10"
                >
                  {active.organization_name}
                </Link>
              </div>

              {count > 1 ? (
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setPaused((p) => !p)}
                    aria-label={paused ? "Resume carousel rotation" : "Pause carousel rotation"}
                    className="flex h-9 w-9 items-center justify-center rounded-full border border-white/20 bg-black/40 text-white hover:bg-white/15"
                  >
                    {paused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
                  </button>
                  <button
                    type="button"
                    onClick={() => setIndex((i) => (i - 1 + count) % count)}
                    aria-label="Previous featured event"
                    className="flex h-9 w-9 items-center justify-center rounded-full border border-white/20 bg-black/40 text-white hover:bg-white/15"
                  >
                    <ChevronLeft className="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => setIndex((i) => (i + 1) % count)}
                    aria-label="Next featured event"
                    className="flex h-9 w-9 items-center justify-center rounded-full border border-white/20 bg-black/40 text-white hover:bg-white/15"
                  >
                    <ChevronRight className="h-4 w-4" />
                  </button>
                </div>
              ) : null}
            </div>
          </div>
        </div>

        <div className="order-first relative aspect-[16/9] w-full overflow-hidden lg:order-last lg:col-span-5 lg:aspect-auto lg:min-h-[200px]">
          {art ? (
            <img src={art} alt={active.title} className="h-full w-full object-cover" />
          ) : (
            <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-[#2a1f52] via-[#1c1a2e] to-[#12121a] p-8 text-center">
              <span className="text-lg font-extrabold tracking-tight text-violet-200/80">
                {active.organization_name}
              </span>
            </div>
          )}
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#14131c] via-transparent to-transparent lg:bg-gradient-to-r lg:from-[#14131c] lg:via-[#14131c]/30 lg:to-transparent" />
        </div>
      </div>

      {count > 1 ? (
        <div className="flex items-center justify-center gap-1.5 border-t border-white/10 bg-black/25 py-2.5">
          {events.map((ev, i) => (
            <button
              key={ev.id}
              type="button"
              onClick={() => setIndex(i)}
              aria-label={`View featured event ${i + 1}: ${ev.title}`}
              className={`h-1.5 rounded-full transition-all duration-200 ${
                i === safeIndex ? "w-6 bg-violet-400" : "w-1.5 bg-white/30 hover:bg-white/50"
              }`}
            />
          ))}
        </div>
      ) : null}
    </section>
  );
}
