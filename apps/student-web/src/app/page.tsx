"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Calendar, Search, Sparkles, Ticket } from "lucide-react";
import type { EventSummary, ExploreResponse } from "@ssnsnuc/shared-types";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import { api } from "@/lib/api";
import { EventCard } from "@/components/EventCard";

function EventSection({ title, events, href }: { title: string; events: EventSummary[]; href?: string }) {
  if (!events.length) return null;
  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-lg font-extrabold tracking-tight sm:text-2xl">{title}</h2>
        {href && (
          <Link href={href} className="inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-indigo-400 hover:underline">
            See all <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        )}
      </div>
      {/* Horizontal snap carousel on mobile phones; responsive grid on tablet/laptop/desktop */}
      <div className="-mx-4 flex snap-x snap-mandatory gap-4 overflow-x-auto px-4 pb-2 sm:mx-0 sm:grid sm:grid-cols-2 sm:gap-5 sm:overflow-visible sm:px-0 sm:pb-0 lg:grid-cols-4">
        {events.slice(0, 4).map((ev) => (
          <div key={ev.id} className="w-[78vw] max-w-[300px] shrink-0 snap-start sm:w-auto sm:max-w-none">
            <EventCard event={ev} />
          </div>
        ))}
      </div>
    </section>
  );
}

export default function ExplorePage() {
  const router = useRouter();
  const [searchInput, setSearchInput] = useState("");
  const { data, isLoading, isError } = useQuery<ExploreResponse>({
    queryKey: ["explore"],
    queryFn: () => api.get<ExploreResponse>("/api/v1/events/explore"),
  });

  const handleQuickSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchInput.trim();
    router.push(q ? `/search?q=${encodeURIComponent(q)}` : "/search");
  };

  const hero = data?.featured?.[0];
  const instincts = data?.festivals?.[0];

  return (
    <div className="space-y-8 sm:space-y-10">
      {/* District-inspired Hero + Quick Search */}
      <section className="relative overflow-hidden rounded-3xl border border-[var(--border)] bg-gradient-to-br from-indigo-950 via-[#12121a] to-amber-950/30 p-5 sm:p-8 lg:p-10">
        <div className="grid items-center gap-6 lg:grid-cols-12 lg:gap-8">
          <div className="space-y-4 sm:space-y-5 lg:col-span-7">
            <div className="inline-flex items-center gap-2 rounded-full border border-indigo-400/30 bg-indigo-500/15 px-3 py-1 text-[11px] font-semibold text-indigo-300 sm:text-xs">
              <Sparkles className="h-3.5 w-3.5 shrink-0" />
              <span className="truncate">SSN &amp; SNUC Campus Discovery · SSN Lakshya</span>
            </div>
            <h1 className="text-2xl font-black leading-tight tracking-tight text-white sm:text-4xl lg:text-5xl">
              Your campus nights, hackathons &amp; fests in one pass.
            </h1>
            <p className="max-w-xl text-sm text-zinc-300 sm:text-base">
              Book free club registrations in one tap or pay for Instincts &amp; workshops via centralized SSN Lakshya UPI.
            </p>

            <form
              onSubmit={handleQuickSearch}
              className="flex max-w-lg items-center gap-2 rounded-full border border-white/15 bg-black/45 p-1.5 backdrop-blur-md"
            >
              <Search className="ml-3 h-4 w-4 shrink-0 text-zinc-400" />
              <input
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search hackathons, concerts, clubs..."
                className="w-full bg-transparent px-2 py-2 text-base text-white outline-none placeholder:text-zinc-400 sm:text-sm"
              />
              <button
                type="submit"
                className="shrink-0 rounded-full bg-indigo-600 px-4 py-2 text-xs font-bold text-white transition hover:bg-indigo-500 sm:px-5"
              >
                Explore
              </button>
            </form>
          </div>

          {hero && (
            <Link
              href={`/events/${hero.slug}`}
              className="group relative overflow-hidden rounded-2xl border border-white/10 bg-black/50 lg:col-span-5"
            >
              <div className="aspect-[16/10] w-full overflow-hidden">
                {hero.poster_url && (
                  <img
                    src={hero.poster_url}
                    alt={hero.title}
                    className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
                  />
                )}
              </div>
              <div className="absolute inset-0 bg-gradient-to-t from-black via-black/40 to-transparent" />
              <div className="absolute bottom-0 left-0 right-0 p-4 text-white sm:p-5">
                <span className="rounded-full bg-amber-500 px-2.5 py-0.5 text-[10px] font-black uppercase text-black">
                  Featured Spotlight
                </span>
                <h2 className="mt-2 line-clamp-1 text-base font-extrabold sm:text-lg">{hero.title}</h2>
                <div className="mt-1 flex items-center justify-between text-xs text-zinc-300">
                  <span className="truncate">{hero.organization_name}</span>
                  <span className="shrink-0 font-bold text-white">
                    {hero.is_free ? "Free Entry" : formatPaiseToInr(hero.min_price_paise)}
                  </span>
                </div>
              </div>
            </Link>
          )}
        </div>
      </section>

      {/* Category Chips */}
      {data?.categories && (
        <div className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 sm:mx-0 sm:flex-wrap sm:px-0">
          <Link
            href="/search?is_free=true"
            className="shrink-0 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-4 py-2 text-xs font-bold text-emerald-400 transition hover:bg-emerald-500/20"
          >
            Free Events
          </Link>
          {data.categories.map((cat) => (
            <Link
              key={cat.id}
              href={`/search?category=${cat.slug}`}
              className="shrink-0 rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-xs font-semibold transition hover:border-indigo-500"
            >
              {cat.name}
            </Link>
          ))}
        </div>
      )}

      {isLoading && (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="h-72 animate-pulse rounded-2xl bg-[var(--surface)]" />
          ))}
        </div>
      )}

      {isError && (
        <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-6 text-sm text-red-400">
          Could not load events from backend API. Make sure FastAPI is running on port 8000.
        </div>
      )}

      {/* Instincts Festival Spotlight */}
      {instincts && (
        <section className="overflow-hidden rounded-3xl border border-amber-500/30 bg-gradient-to-r from-amber-500/15 via-[var(--surface)] to-indigo-500/15 p-5 sm:p-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <div className="text-xs font-black uppercase tracking-widest text-amber-400">
                Annual Flagship Festival
              </div>
              <h2 className="mt-1 text-2xl font-black tracking-tight sm:text-3xl">{instincts.name}</h2>
              <p className="mt-1 text-sm text-[var(--text-secondary)]">{instincts.tagline}</p>
            </div>
            <Link
              href={`/festivals/${instincts.slug}`}
              className="inline-flex w-full shrink-0 items-center justify-center gap-2 rounded-full bg-amber-500 px-5 py-3 text-sm font-bold text-black transition hover:bg-amber-400 sm:w-auto sm:py-2.5"
            >
              <Ticket className="h-4 w-4" />
              Explore Instincts Passes
            </Link>
          </div>
        </section>
      )}

      {data && (
        <>
          <EventSection title="Trending on Campus" events={data.trending} href="/search" />
          <EventSection title="Happening Today" events={data.happening_today} href="/search?date_range=today" />
          <EventSection title="This Weekend" events={data.this_weekend} href="/search?date_range=weekend" />
          <EventSection title="Free Events" events={data.free_events} href="/search?is_free=true" />
          <EventSection title="Technical & Hackathons" events={[...data.technical, ...data.competitions]} href="/search?category=technical" />
          <EventSection title="Workshops" events={data.workshops} href="/search?category=workshops" />
          <EventSection title="Cultural & Pro Nights" events={data.cultural} href="/search?category=cultural" />
          <EventSection title="Upcoming Events" events={data.upcoming} href="/search?date_range=upcoming" />

          {/* Clubs & Organizations */}
          <section className="space-y-4">
            <h2 className="text-lg font-extrabold tracking-tight sm:text-2xl">Clubs &amp; Chapters</h2>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {data.clubs.map((club) => (
                <Link
                  key={club.id}
                  href={`/clubs/${club.slug}`}
                  className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 transition hover:border-indigo-500/50"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-md bg-indigo-500/15 px-2 py-0.5 text-[10px] font-bold text-indigo-400">
                      {club.institution}
                    </span>
                    <span className="truncate text-[10px] uppercase text-[var(--text-secondary)]">
                      {club.org_type.replace("_", " ")}
                    </span>
                  </div>
                  <h3 className="mt-3 font-bold">{club.name}</h3>
                  <p className="mt-1 line-clamp-2 text-xs text-[var(--text-secondary)]">{club.description}</p>
                </Link>
              ))}
            </div>
          </section>
        </>
      )}

      <footer className="border-t border-[var(--border)] pt-6 text-center text-xs text-[var(--text-secondary)]">
        <Calendar className="mx-auto mb-1 h-4 w-4 text-indigo-400" />
        SSN SNUC Tickets · Managed by SSN Lakshya · Centralized Merchant UPI Ticketing
      </footer>
    </div>
  );
}
