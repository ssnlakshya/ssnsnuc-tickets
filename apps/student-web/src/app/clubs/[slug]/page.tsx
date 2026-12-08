"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import type { EventSummary, OrganizationSummary } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { EventCard } from "@/components/EventCard";

export default function ClubPublicPage() {
  const params = useParams<{ slug: string }>();
  const { data, isLoading } = useQuery<{ organization: OrganizationSummary; events: EventSummary[] }>({
    queryKey: ["club", params.slug],
    queryFn: () => api.get(`/api/v1/organizations/${params.slug}`),
  });

  if (isLoading) return <div className="h-64 animate-pulse rounded-3xl bg-[var(--surface)]" />;
  if (!data) return <div className="p-8 text-center">Club not found.</div>;

  return (
    <div className="space-y-8">
      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 sm:p-8">
        <span className="rounded-full bg-indigo-500/15 px-3 py-1 text-xs font-bold text-indigo-400">
          {data.organization.institution} · {data.organization.org_type.replace("_", " ")}
        </span>
        <h1 className="mt-3 text-3xl font-black tracking-tight">{data.organization.name}</h1>
        <p className="mt-2 max-w-2xl text-sm text-[var(--text-secondary)]">{data.organization.description}</p>
      </div>

      <section className="space-y-4">
        <h2 className="text-xl font-bold">Upcoming Events</h2>
        {data.events.length > 0 ? (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {data.events.map((ev) => (
              <EventCard key={ev.id} event={ev} />
            ))}
          </div>
        ) : (
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6 text-sm text-[var(--text-secondary)]">
            No upcoming published events from this club right now.
          </div>
        )}
      </section>
    </div>
  );
}
