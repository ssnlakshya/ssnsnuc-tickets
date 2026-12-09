"use client";

import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  Calendar,
  Compass,
  Flame,
  Search,
  Sparkles,
  Ticket,
  Trophy,
  Wrench,
} from "lucide-react";
import type { EventSummary, ExploreResponse } from "@ssnsnuc/shared-types";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import { api } from "@/lib/api";
import { EventCard } from "@/components/EventCard";

type DistrictTabKey = "for_you" | "technical" | "cultural" | "workshops" | "competitions" | "sports" | "free";

const TABS: Array<{ key: DistrictTabKey; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { key: "for_you", label: "For you", icon: Compass },
  { key: "technical", label: "Technical", icon: Flame },
  { key: "cultural", label: "Cultural", icon: Sparkles },
  { key: "workshops", label: "Workshops", icon: Wrench },
  { key: "competitions", label: "Competitions", icon: Trophy },
  { key: "free", label: "Free Entry", icon: Ticket },
];

function EventSection({ title, events, href }: { title: string; events: EventSummary[]; href?: string }) {
  if (!events.length) return null;
  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-2xl">{title}</h2>
        {href && (
          <Link
            href={href}
            className="inline-flex shrink-0 items-center gap-1 text-xs font-bold text-[#6b3df0] hover:underline"
          >
            View all <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        )}
      </div>
      {/* Horizontal snap strip on phones; crisp 4-column portrait showcase on desktop */}
      <div className="-mx-4 flex snap-x snap-mandatory gap-4 overflow-x-auto px-4 pb-2 sm:mx-0 sm:grid sm:grid-cols-2 sm:gap-5 sm:overflow-visible sm:px-0 sm:pb-0 lg:grid-cols-4">
        {events.slice(0, 4).map((ev) => (
          <div key={ev.id} className="w-[66vw] max-w-[260px] shrink-0 snap-start sm:w-auto sm:max-w-none">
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
  const [activeTab, setActiveTab] = useState<DistrictTabKey>("for_you");

  const { data, isLoading, isError } = useQuery<ExploreResponse>({
    queryKey: ["explore"],
    queryFn: () => api.get<ExploreResponse>("/api/v1/events/explore"),
  });

  const handleQuickSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchInput.trim();
    router.push(q ? `/search?q=${encodeURIComponent(q)}` : "/search");
  };

  const hero = data?.featured?.[0] || data?.upcoming?.[0];
  const instincts = data?.festivals?.[0];

  const tabFilteredEvents: EventSummary[] = data
    ? activeTab === "technical"
      ? data.technical
      : activeTab === "cultural"
        ? data.cultural
        : activeTab === "workshops"
          ? data.workshops
          : activeTab === "competitions"
            ? data.competitions
            : activeTab === "sports"
              ? data.sports
              : activeTab === "free"
                ? data.free_events
                : []
    : [];

  return (
    <div className="space-y-8 sm:space-y-10">
      {/* District Horizontal Underline Tab Navigation */}
      <div className="-mx-4 border-b border-[var(--border)] bg-[var(--surface)] px-4 sm:mx-0 sm:rounded-2xl sm:border sm:px-5">
        <div className="flex items-center gap-1 overflow-x-auto">
          {TABS.map((t) => {
            const Icon = t.icon;
            const active = activeTab === t.key;
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setActiveTab(t.key)}
                className={`relative flex shrink-0 items-center gap-2 border-b-2 px-3.5 py-3.5 text-xs font-bold transition sm:text-sm ${
                  active
                    ? "border-[#6b3df0] text-[#6b3df0]"
                    : "border-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                <Icon className="h-4 w-4" />
                {t.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Mobile Search Bar */}
      <form
        onSubmit={handleQuickSearch}
        className="flex items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-2 shadow-sm md:hidden"
      >
        <Search className="h-4 w-4 shrink-0 text-[#6b3df0]" />
        <input
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
          placeholder="Search events, hackathons, Instincts..."
          className="w-full bg-transparent text-sm outline-none placeholder:text-[var(--text-secondary)]"
        />
        <button
          type="submit"
          className="shrink-0 rounded-full bg-[#6b3df0] px-3.5 py-1.5 text-xs font-bold text-white"
        >
          Go
        </button>
      </form>

      {/* Editorial Campus Spotlight */}
      {activeTab === "for_you" && (
        <section className="overflow-hidden rounded-3xl border border-[var(--border)] bg-[var(--surface)] shadow-sm">
          <div className="grid items-center gap-6 p-5 sm:p-8 lg:grid-cols-12 lg:gap-10">
            <div className="space-y-4 lg:col-span-7">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#f3effd] px-3 py-1 text-xs font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
                <Sparkles className="h-3.5 w-3.5" />
                SSN &amp; SNUC Campus Discovery · SSN Lakshya
              </span>
              <h1 className="text-2xl font-black leading-[1.15] tracking-tight text-[var(--text-primary)] sm:text-4xl lg:text-[42px]">
                Campus nights, hackathons &amp; fests — one digital pass.
              </h1>
              <p className="max-w-xl text-sm leading-relaxed text-[var(--text-secondary)] sm:text-base">
                Book free club events instantly or pay cleanly for Instincts, workshops, and pro shows through the
                centralized SSN Lakshya UPI merchant workflow.
              </p>

              <div className="flex flex-wrap gap-3 pt-1">
                <Link
                  href="/search"
                  className="inline-flex items-center gap-2 rounded-full bg-[#6b3df0] px-6 py-2.5 text-sm font-bold text-white shadow-sm transition hover:bg-[#5a2ee0]"
                >
                  Browse All Events
                  <ArrowRight className="h-4 w-4" />
                </Link>
                {instincts && (
                  <Link
                    href={`/festivals/${instincts.slug}`}
                    className="inline-flex items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--bg)] px-5 py-2.5 text-sm font-bold text-[var(--text-primary)] transition hover:border-[#6b3df0]"
                  >
                    <Ticket className="h-4 w-4 text-[#6b3df0]" />
                    {instincts.name}
                  </Link>
                )}
              </div>
            </div>

            {hero && (
              <Link
                href={`/events/${hero.slug}`}
                className="group relative overflow-hidden rounded-2xl border border-[var(--border)] bg-[var(--bg)] lg:col-span-5"
              >
                <div className="aspect-[16/10] w-full overflow-hidden">
                  {hero.poster_url ? (
                    <img
                      src={hero.poster_url}
                      alt={hero.title}
                      className="h-full w-full object-cover transition duration-500 group-hover:scale-105"
                    />
                  ) : (
                    <div className="flex h-full items-center justify-center bg-[#f3effd] text-sm font-bold text-[#6b3df0]">
                      {hero.organization_name}
                    </div>
                  )}
                </div>
                <div className="flex items-center justify-between gap-3 bg-[var(--surface)] px-4 py-3">
                  <div className="min-w-0">
                    <div className="text-[10px] font-extrabold uppercase tracking-wider text-[#6b3df0]">
                      Featured Event
                    </div>
                    <div className="truncate text-sm font-bold text-[var(--text-primary)]">{hero.title}</div>
                  </div>
                  <span className="shrink-0 rounded-full bg-[#6b3df0] px-3 py-1 text-xs font-bold text-white">
                    {hero.is_free ? "FREE" : formatPaiseToInr(hero.min_price_paise)}
                  </span>
                </div>
              </Link>
            )}
          </div>
        </section>
      )}

      {isLoading && (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="space-y-3">
              <div className="aspect-[3/4] animate-pulse rounded-2xl bg-[var(--surface)]" />
              <div className="h-4 w-3/4 animate-pulse rounded bg-[var(--surface)]" />
            </div>
          ))}
        </div>
      )}

      {isError && (
        <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-6 text-sm text-red-600 dark:text-red-400">
          Could not load events from backend API. Make sure FastAPI is running on port 8000.
        </div>
      )}

      {/* Filtered View when selecting a specific District category tab */}
      {data && activeTab !== "for_you" && (
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-extrabold tracking-tight sm:text-2xl">
              {TABS.find((t) => t.key === activeTab)?.label} Events
            </h2>
            <Link href="/search" className="text-xs font-bold text-[#6b3df0] hover:underline">
              Open advanced filters
            </Link>
          </div>
          {!tabFilteredEvents.length ? (
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-10 text-center text-sm text-[var(--text-secondary)]">
              No published events found in this category yet.
            </div>
          ) : (
            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {tabFilteredEvents.map((ev) => (
                <EventCard key={ev.id} event={ev} />
              ))}
            </div>
          )}
        </section>
      )}

      {/* Instincts Banner */}
      {data && activeTab === "for_you" && instincts && (
        <section className="overflow-hidden rounded-3xl border border-[#6b3df0]/25 bg-gradient-to-r from-[#f3effd] via-[var(--surface)] to-amber-50 p-6 dark:from-[#20193a] dark:via-[#13131a] dark:to-amber-950/20 sm:p-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div className="space-y-1">
              <div className="text-xs font-black uppercase tracking-widest text-[#6b3df0]">
                Campus Flagship Festival
              </div>
              <h2 className="text-2xl font-black tracking-tight sm:text-3xl">{instincts.name}</h2>
              <p className="text-sm text-[var(--text-secondary)]">{instincts.tagline}</p>
            </div>
            <Link
              href={`/festivals/${instincts.slug}`}
              className="inline-flex w-full shrink-0 items-center justify-center gap-2 rounded-full bg-[#6b3df0] px-6 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-[#5a2ee0] sm:w-auto"
            >
              <Ticket className="h-4 w-4" />
              Explore Festival Passes
            </Link>
          </div>
        </section>
      )}

      {data && activeTab === "for_you" && (
        <>
          <EventSection title="Trending on Campus" events={data.trending} href="/search" />
          <EventSection title="Happening Today" events={data.happening_today} href="/search?date_range=today" />
          <EventSection title="This Weekend" events={data.this_weekend} href="/search?date_range=weekend" />
          <EventSection title="Free Events" events={data.free_events} href="/search?is_free=true" />
          <EventSection
            title="Technical & Hackathons"
            events={[...data.technical, ...data.competitions]}
            href="/search?category=technical"
          />
          <EventSection title="Workshops" events={data.workshops} href="/search?category=workshops" />
          <EventSection title="Cultural & Pro Nights" events={data.cultural} href="/search?category=cultural" />
          <EventSection title="All Upcoming Events" events={data.upcoming} href="/search?date_range=upcoming" />

          {/* Clubs & Chapters */}
          <section className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-extrabold tracking-tight sm:text-2xl">Explore Clubs &amp; Chapters</h2>
              <Calendar className="h-4 w-4 text-[#6b3df0]" />
            </div>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {data.clubs.map((club) => (
                <Link
                  key={club.id}
                  href={`/clubs/${club.slug}`}
                  className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 transition hover:-translate-y-0.5 hover:border-[#6b3df0]/40 hover:shadow-md"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-full bg-[#f3effd] px-2.5 py-0.5 text-[10px] font-extrabold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
                      {club.institution}
                    </span>
                    <span className="truncate text-[10px] font-semibold uppercase text-[var(--text-secondary)]">
                      {club.org_type.replace("_", " ")}
                    </span>
                  </div>
                  <h3 className="mt-3 font-bold text-[var(--text-primary)]">{club.name}</h3>
                  <p className="mt-1 line-clamp-2 text-xs text-[var(--text-secondary)]">{club.description}</p>
                </Link>
              ))}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
