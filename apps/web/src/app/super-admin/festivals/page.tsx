"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Calendar, Sparkles } from "lucide-react";
import type { ExploreResponse } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";

export default function SuperAdminFestivalsPage() {
  const { data, isLoading } = useQuery<ExploreResponse>({
    queryKey: ["sa-festivals"],
    queryFn: () => api.get<ExploreResponse>("/api/v1/events/explore"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-black tracking-tight">Instincts &amp; Festival Governance</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Platform oversight for Instincts and multi-day campus festivals.
        </p>
      </div>

      {isLoading ? (
        <div className="h-40 animate-pulse rounded-3xl bg-[var(--surface)]" />
      ) : !data?.festivals?.length ? (
        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center text-sm text-[var(--text-secondary)]">
          No festivals configured yet.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {data.festivals.map((fest) => (
            <div key={fest.id} className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm">
              <div className="inline-flex items-center gap-1.5 rounded-full bg-[#f3effd] px-3 py-1 text-[11px] font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
                <Sparkles className="h-3.5 w-3.5" /> {fest.edition || "Festival"}
              </div>
              <h2 className="mt-3 text-xl font-black">{fest.name}</h2>
              {fest.tagline && <p className="mt-1 text-xs text-[var(--text-secondary)]">{fest.tagline}</p>}
              <div className="mt-3 flex items-center justify-between text-xs text-[var(--text-secondary)]">
                <span className="inline-flex items-center gap-1">
                  <Calendar className="h-3.5 w-3.5 text-[#6b3df0]" /> {fest.start_date} → {fest.end_date}
                </span>
                <Link href={`/festivals/${fest.slug}`} className="font-bold text-[#6b3df0] hover:underline">
                  View Public Page
                </Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
