"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Bookmark } from "lucide-react";
import type { EventSummary } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";
import { EventCard } from "@/components/EventCard";

export default function SavedEventsPage() {
  const { user } = useAuth();
  const { data, isLoading } = useQuery<EventSummary[]>({
    queryKey: ["saved-events"],
    queryFn: () => api.get<EventSummary[]>("/api/v1/events/saved"),
    enabled: Boolean(user),
  });

  if (!user) {
    return (
      <div className="mx-auto max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
        <Bookmark className="mx-auto h-8 w-8 text-indigo-400" />
        <h1 className="mt-3 text-xl font-bold">Sign in to view saved events</h1>
        <Link href="/login" className="mt-4 inline-block rounded-full bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white">
          Sign in
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-black tracking-tight">Saved Events</h1>
      {isLoading ? (
        <div className="h-56 animate-pulse rounded-2xl bg-[var(--surface)]" />
      ) : data && data.length > 0 ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {data.map((ev) => (
            <EventCard key={ev.id} event={ev} />
          ))}
        </div>
      ) : (
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center text-sm text-[var(--text-secondary)]">
          No saved events yet. Tap Save on any event page to bookmark it here.
        </div>
      )}
    </div>
  );
}
