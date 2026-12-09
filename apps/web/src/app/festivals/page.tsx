"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Calendar, Sparkles } from "lucide-react";
import type { ExploreResponse } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";

export default function FestivalsIndexPage() {
  const { data, isLoading } = useQuery<ExploreResponse>({
    queryKey: ["explore-festivals"],
    queryFn: () => api.get<ExploreResponse>("/api/v1/events/explore"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-black tracking-tight sm:text-3xl">Instincts &amp; Campus Festivals</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Multi-day flagship festivals and curated campus celebrations.
        </p>
      </div>

      {isLoading ? (
        <div className="h-44 animate-pulse rounded-3xl bg-[var(--surface)]" />
      ) : !data?.festivals?.length ? (
        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-10 text-center text-sm text-[var(--text-secondary)]">
          No active festivals listed yet. Check back closer to Instincts!
        </div>
      ) : (
        <div className="grid gap-5 md:grid-cols-2">
          {data.festivals.map((fest) => (
            <Link
              key={fest.id}
              href={`/festivals/${fest.slug}`}
              className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm transition hover:border-[#6b3df0]"
            >
              <div className="inline-flex items-center gap-1.5 rounded-full bg-[#f3effd] px-3 py-1 text-[11px] font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
                <Sparkles className="h-3.5 w-3.5" /> {fest.edition || "Campus Festival"}
              </div>
              <h2 className="mt-3 text-xl font-black">{fest.name}</h2>
              {fest.tagline && <p className="mt-1 text-sm text-[var(--text-secondary)]">{fest.tagline}</p>}
              <div className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--text-secondary)]">
                <Calendar className="h-3.5 w-3.5 text-[#6b3df0]" />
                {fest.start_date} → {fest.end_date}
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
