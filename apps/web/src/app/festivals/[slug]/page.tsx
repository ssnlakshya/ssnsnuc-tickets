"use client";

import { useParams } from "next/navigation";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Calendar, Sparkles } from "lucide-react";
import type { ExploreResponse } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { EventCard } from "@/components/EventCard";

export default function FestivalDetailPage() {
  const { slug } = useParams<{ slug: string }>();
  const { data, isLoading } = useQuery<ExploreResponse>({
    queryKey: ["explore-festival-detail"],
    queryFn: () => api.get<ExploreResponse>("/api/v1/events/explore"),
  });

  if (isLoading) {
    return <div className="h-56 animate-pulse rounded-3xl bg-[var(--surface)]" />;
  }

  const fest = (data?.festivals || []).find((f) => f.slug === slug);
  if (!fest) {
    return (
      <div className="mx-auto max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
        <h1 className="text-lg font-black">Festival not found</h1>
        <Link href="/festivals" className="mt-4 inline-block text-sm font-bold text-[#6b3df0]">
          Browse Festivals
        </Link>
      </div>
    );
  }

  const festivalEvents = (data?.upcoming || []).filter((e) => e.festival_id === fest.id);

  return (
    <div className="space-y-8">
      <div className="rounded-3xl bg-[#18181f] p-7 text-white sm:p-10">
        <div className="inline-flex items-center gap-1.5 rounded-full bg-[#6b3df0] px-3 py-1 text-xs font-bold">
          <Sparkles className="h-3.5 w-3.5" /> {fest.edition || "Flagship Festival"}
        </div>
        <h1 className="mt-4 text-3xl font-black tracking-tight sm:text-4xl">{fest.name}</h1>
        {fest.tagline && <p className="mt-2 max-w-2xl text-sm text-zinc-300">{fest.tagline}</p>}
        <div className="mt-4 inline-flex items-center gap-2 text-xs font-semibold text-zinc-300">
          <Calendar className="h-4 w-4 text-[#a78bfa]" /> {fest.start_date} → {fest.end_date}
        </div>
      </div>

      <section className="space-y-4">
        <h2 className="text-xl font-black">Festival Lineup</h2>
        {festivalEvents.length === 0 ? (
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center text-sm text-[var(--text-secondary)]">
            Festival schedule events are being finalized.
          </div>
        ) : (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {festivalEvents.map((ev) => (
              <EventCard key={ev.id} event={ev} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
