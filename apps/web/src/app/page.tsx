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
import { api } from "@/lib/api";
import { EventCard } from "@/components/EventCard";
import { FeaturedCarousel } from "@/components/ui/FeaturedCarousel";
import { EventCardSkeleton } from "@/components/ui/Skeletons";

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
            className="inline-flex shrink-0 items-center gap-1 text-xs font-bold text-[var(--accent)] hover:underline"
          >
            View all <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        )}
      </div>
      <div className="no-scrollbar -mx-4 flex snap-x snap-mandatory scroll-px-4 gap-3.5 overflow-x-auto px-4 pb-2 sm:mx-0 sm:grid sm:grid-cols-2 sm:gap-5 sm:overflow-visible sm:px-0 sm:pb-0 lg:grid-cols-4">
        {events.slice(0, 4).map((ev) => (
          <div key={ev.id} className="w-[70vw] max-w-[252px] shrink-0 snap-start sm:w-auto sm:max-w-none">
            <EventCard event={ev} />
          </div>
        ))}
        <div className="w-0.5 shrink-0 sm:hidden" aria-hidden="true" />
      </div>
    </section>
  );
}

export default function ExplorePage() {
  const router = useRouter();
  const [searchInput, setSearchInput] = useState("");
  const [activeTab, setActiveTab] = useState<DistrictTabKey>("for_you");

  const { data, isLoading, isError, refetch } = useQuery<ExploreResponse>({
    queryKey: ["explore"],
    queryFn: () => api.get<ExploreResponse>("/api/v1/events/explore"),
  });

  const handleQuickSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchInput.trim();
    router.push(q ? `/search?q=${encodeURIComponent(q)}` : "/search");
  };

  const featuredList = data?.featured?.length ? data.featured : data?.upcoming?.slice(0, 4) || [];
  const instincts = data?.festivals?.[0];
  const paidEvents = (data?.upcoming || []).filter((e) => !e.is_free);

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
    <div className="space-y-6 sm:space-y-10">
      {/* Horizontal Category Navigation */}
      <div className="-mx-4 border-b border-[var(--border)] bg-[var(--surface)] px-4 sm:mx-0 sm:rounded-2xl sm:border sm:px-5">
        <div className="no-scrollbar flex scroll-px-4 items-center gap-1 overflow-x-auto">
          {TABS.map((t) => {
            const Icon = t.icon;
            const active = activeTab === t.key;
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setActiveTab(t.key)}
                className={`ui-btn relative flex min-h-[44px] shrink-0 items-center gap-2 border-b-2 px-3.5 py-3 text-xs font-bold sm:text-sm ${
                  active
                    ? "border-[var(--accent)] text-[var(--accent)]"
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

      {/* Prominent Mobile Search */}
      <form
        onSubmit={handleQuickSearch}
        className="flex items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-2 shadow-sm focus-within:border-[var(--accent)] md:hidden"
      >
        <Search className="h-4 w-4 shrink-0 text-[var(--accent)]" />
        <input
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
          placeholder="Search events, hackathons, Instincts..."
          className="w-full bg-transparent text-sm outline-none placeholder:text-[var(--text-muted)]"
        />
        <button
          type="submit"
          className="ui-btn shrink-0 rounded-full bg-[var(--accent)] px-4 py-1.5 text-xs font-bold text-white"
        >
          Go
        </button>
      </form>

      {/* Featured Carousel */}
      {activeTab === "for_you" && featuredList.length > 0 && <FeaturedCarousel events={featuredList} />}

      {isLoading && (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((n) => (
            <EventCardSkeleton key={n} />
          ))}
        </div>
      )}

      {isError && (
        <div className="flex flex-col items-start justify-between gap-3 rounded-2xl border border-red-500/30 bg-red-500/10 p-5 text-sm text-red-600 dark:text-red-400 sm:flex-row sm:items-center">
          <span>Could not load events right now. Please verify the API connection and retry.</span>
          <button
            type="button"
            onClick={() => void refetch()}
            className="ui-btn rounded-full bg-red-600 px-4 py-1.5 text-xs font-bold text-white hover:bg-red-700"
          >
            Retry
          </button>
        </div>
      )}

      {/* Filtered View */}
      {data && activeTab !== "for_you" && (
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-extrabold tracking-tight sm:text-2xl">
              {TABS.find((t) => t.key === activeTab)?.label} Events
            </h2>
            <Link href="/search" className="text-xs font-bold text-[var(--accent)] hover:underline">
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

      {/* Featured Festival */}
      {data && activeTab === "for_you" && instincts && (
        <section className="overflow-hidden rounded-[24px] border border-[var(--accent)]/25 bg-gradient-to-r from-[var(--accent-tint)] via-[var(--surface)] to-amber-50 p-6 dark:to-amber-950/20 sm:p-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div className="space-y-1">
              <div className="text-[11px] font-extrabold uppercase tracking-widest text-[var(--accent)]">
                Featured Campus Festival
              </div>
              <h2 className="text-2xl font-black tracking-tight sm:text-3xl">{instincts.name}</h2>
              {instincts.tagline ? (
                <p className="text-sm text-[var(--text-secondary)]">{instincts.tagline}</p>
              ) : null}
            </div>
            <Link
              href={`/festivals/${instincts.slug}`}
              className="ui-btn inline-flex min-h-[44px] w-full shrink-0 items-center justify-center gap-2 rounded-full bg-[var(--accent)] px-6 py-3 text-sm font-bold text-white shadow-sm hover:bg-[var(--accent-hover)] sm:w-auto"
            >
              <Ticket className="h-4 w-4" />
              Explore Festival Passes
            </Link>
          </div>
        </section>
      )}

      {data && activeTab === "for_you" && (
        <>
          <EventSection title="Upcoming Events" events={data.upcoming} href="/search?date_range=upcoming" />
          <EventSection title="Happening Today" events={data.happening_today} href="/search?date_range=today" />
          <EventSection title="This Weekend" events={data.this_weekend} href="/search?date_range=weekend" />
          <EventSection title="Free Events" events={data.free_events} href="/search?is_free=true" />
          <EventSection title="Paid Passes" events={paidEvents} href="/search?is_free=false" />
          <EventSection title="Workshops & Bootcamps" events={data.workshops} href="/search?category=workshops" />
          <EventSection title="Technical & Competitions" events={[...data.technical, ...data.competitions]} href="/search?category=technical" />
          <EventSection title="Cultural & Pro Nights" events={data.cultural} href="/search?category=cultural" />

          {data.clubs.length > 0 && (
            <section className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-xl font-extrabold tracking-tight sm:text-2xl">Explore by Club</h2>
                <Link href="/clubs" className="inline-flex items-center gap-1 text-xs font-bold text-[var(--accent)] hover:underline">
                  All Clubs <Calendar className="h-3.5 w-3.5" />
                </Link>
              </div>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {data.clubs.map((club) => (
                  <Link
                    key={club.id}
                    href={`/clubs/${club.slug}`}
                    className="ui-card ui-card-interactive rounded-2xl p-5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="rounded-full bg-[var(--accent-tint)] px-2.5 py-0.5 text-[10px] font-extrabold text-[var(--accent)]">
                        {club.institution}
                      </span>
                      <span className="truncate text-[10px] font-semibold uppercase text-[var(--text-secondary)]">
                        {club.org_type.replace("_", " ")}
                      </span>
                    </div>
                    <h3 className="mt-3 font-bold text-[var(--text-primary)]">{club.name}</h3>
                    {club.description ? (
                      <p className="mt-1 line-clamp-2 text-xs text-[var(--text-secondary)]">{club.description}</p>
                    ) : null}
                  </Link>
                ))}
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
}
