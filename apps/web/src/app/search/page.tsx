"use client";

import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Filter, Search as SearchIcon } from "lucide-react";
import type { EventSummary, ExploreResponse, PaginatedResponse } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { EventCard } from "@/components/EventCard";
import { EventCardSkeleton } from "@/components/ui/Skeletons";

function SearchContent() {
  const sp = useSearchParams();
  const [q, setQ] = useState(sp.get("q") || "");
  const [debouncedQ, setDebouncedQ] = useState(q);
  const [category, setCategory] = useState(sp.get("category") || "");
  const [institution, setInstitution] = useState(sp.get("institution") || "");
  const [isFree, setIsFree] = useState(sp.get("is_free") || "");
  const [dateRange, setDateRange] = useState(sp.get("date_range") || "");
  const [participation, setParticipation] = useState("");
  const [page, setPage] = useState(1);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedQ(q);
      setPage(1);
    }, 280);
    return () => clearTimeout(t);
  }, [q]);

  const { data: meta } = useQuery<ExploreResponse>({
    queryKey: ["explore-meta"],
    queryFn: () => api.get<ExploreResponse>("/api/v1/events/explore"),
  });

  const params = new URLSearchParams();
  if (debouncedQ) params.set("q", debouncedQ);
  if (category) params.set("category", category);
  if (institution) params.set("institution", institution);
  if (isFree) params.set("is_free", isFree);
  if (dateRange) params.set("date_range", dateRange);
  if (participation) params.set("participation", participation);
  params.set("page", String(page));
  params.set("page_size", "12");

  const { data, isLoading } = useQuery<PaginatedResponse<EventSummary>>({
    queryKey: ["events-search", params.toString()],
    queryFn: () => api.get<PaginatedResponse<EventSummary>>(`/api/v1/events?${params.toString()}`),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-black tracking-tight sm:text-3xl">Discover Events</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            {data ? `${data.total} event${data.total === 1 ? "" : "s"} matching current filters` : "Filter across SSN & SNUC clubs, fests, workshops, and free registrations."}
          </p>
        </div>
        {(q || category || institution || isFree || dateRange || participation) && (
          <button
            type="button"
            onClick={() => {
              setQ("");
              setDebouncedQ("");
              setCategory("");
              setInstitution("");
              setIsFree("");
              setDateRange("");
              setParticipation("");
              setPage(1);
            }}
            className="ui-btn self-start rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-1.5 text-xs font-bold hover:border-[var(--accent)]"
          >
            Clear Filters
          </button>
        )}
      </div>

      {/* Filter Bar */}
      <div className="grid gap-3 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4 sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative lg:col-span-2">
          <SearchIcon className="absolute left-3 top-3 h-4 w-4 text-[var(--text-secondary)]" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search events, clubs, topics..."
            className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] py-2 pl-9 pr-3 text-sm outline-none focus:border-indigo-500"
          />
        </div>
        <select
          value={category}
          onChange={(e) => {
            setCategory(e.target.value);
            setPage(1);
          }}
          className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
        >
          <option value="">All Categories</option>
          {meta?.categories.map((c) => (
            <option key={c.id} value={c.slug}>
              {c.name}
            </option>
          ))}
        </select>
        <select
          value={institution}
          onChange={(e) => {
            setInstitution(e.target.value);
            setPage(1);
          }}
          className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
        >
          <option value="">SSN &amp; SNUC</option>
          <option value="SSN">SSN Only</option>
          <option value="SNUC">SNUC Only</option>
        </select>
        <select
          value={isFree}
          onChange={(e) => {
            setIsFree(e.target.value);
            setPage(1);
          }}
          className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
        >
          <option value="">Free &amp; Paid</option>
          <option value="true">Free Only</option>
          <option value="false">Paid Only</option>
        </select>
        <select
          value={participation}
          onChange={(e) => {
            setParticipation(e.target.value);
            setPage(1);
          }}
          className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
        >
          <option value="">Individual &amp; Team</option>
          <option value="individual">Individual</option>
          <option value="team">Team Events</option>
        </select>
      </div>

      {isLoading ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((n) => (
            <EventCardSkeleton key={n} />
          ))}
        </div>
      ) : data && data.items.length > 0 ? (
        <>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {data.items.map((ev) => (
              <EventCard key={ev.id} event={ev} />
            ))}
          </div>
          {data.total_pages > 1 && (
            <div className="flex items-center justify-center gap-3 pt-4">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="rounded-full border border-[var(--border)] px-4 py-1.5 text-xs font-semibold disabled:opacity-40"
              >
                Previous
              </button>
              <span className="text-xs text-[var(--text-secondary)]">
                Page {data.page} of {data.total_pages}
              </span>
              <button
                type="button"
                disabled={page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="rounded-full border border-[var(--border)] px-4 py-1.5 text-xs font-semibold disabled:opacity-40"
              >
                Next
              </button>
            </div>
          )}
        </>
      ) : (
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-10 text-center">
          <Filter className="mx-auto h-8 w-8 text-[var(--text-secondary)]" />
          <p className="mt-2 font-semibold">No matching events found</p>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">Try clearing filters or searching another keyword.</p>
        </div>
      )}
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense fallback={<div className="h-60 animate-pulse rounded-2xl bg-[var(--surface)]" />}>
      <SearchContent />
    </Suspense>
  );
}
