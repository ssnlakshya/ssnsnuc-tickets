"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Activity, ArrowLeft, Building2, CalendarDays, MapPin, QrCode } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";

interface AssignedEventItem {
  event_id: string;
  title: string;
  slug: string;
  organization_name: string;
  venue_name?: string | null;
  start_at: string;
  status: string;
}

interface ScanActivityItem {
  id: string;
  event_title: string;
  ticket_reference: string;
  attendee_name: string;
  checked_in_at: string;
}

export default function OperationsHomePage() {
  const { user } = useAuth();

  const { data: events, isLoading } = useQuery<AssignedEventItem[]>({
    queryKey: ["ops-assigned-events-home"],
    queryFn: () => api.get<AssignedEventItem[]>("/api/v1/operations/assigned-events"),
  });

  const { data: myActivity } = useQuery<ScanActivityItem[]>({
    queryKey: ["my-scan-activity-home"],
    queryFn: () => api.get<ScanActivityItem[]>("/api/v1/operations/my-activity"),
  });

  const memberships = user?.memberships || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black tracking-tight sm:text-3xl">Club Operations</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Manage event admissions and scan attendee QR tickets for your assigned events.
          </p>
        </div>
        <Link
          href="/"
          className="inline-flex items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-xs font-bold hover:border-[#6b3df0]"
        >
          <ArrowLeft className="h-3.5 w-3.5 text-[#6b3df0]" />
          Return to Student Experience
        </Link>
      </div>

      {memberships.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {memberships.map((m) => (
            <span
              key={m.organization_id}
              className="inline-flex items-center gap-1.5 rounded-full border border-[#6b3df0]/25 bg-[#f3effd] px-3.5 py-1.5 text-xs font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]"
            >
              <Building2 className="h-3.5 w-3.5" />
              {m.organization_name} · {m.role_title}
            </span>
          ))}
        </div>
      )}

      <section className="space-y-3">
        <h2 className="text-base font-black">Assigned Events</h2>
        {isLoading ? (
          <div className="h-32 animate-pulse rounded-3xl bg-[var(--surface)]" />
        ) : !events?.length ? (
          <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center text-sm text-[var(--text-secondary)]">
            You do not have active event scanner assignments yet. Ask your Club Head to assign you to an event.
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2">
            {events.map((ev) => (
              <div
                key={ev.event_id}
                className="flex flex-col justify-between gap-4 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm"
              >
                <div>
                  <div className="text-[11px] font-bold uppercase tracking-wider text-[#6b3df0]">
                    {ev.organization_name}
                  </div>
                  <h3 className="mt-1 text-lg font-black">{ev.title}</h3>
                  <div className="mt-2 flex flex-wrap gap-3 text-xs text-[var(--text-secondary)]">
                    <span className="inline-flex items-center gap-1">
                      <CalendarDays className="h-3.5 w-3.5 text-[#6b3df0]" />
                      {new Date(ev.start_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}
                    </span>
                    {ev.venue_name && (
                      <span className="inline-flex items-center gap-1">
                        <MapPin className="h-3.5 w-3.5 text-[#6b3df0]" />
                        {ev.venue_name}
                      </span>
                    )}
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <Link
                    href={`/operations/events/${ev.event_id}/scan`}
                    className="inline-flex flex-1 items-center justify-center gap-2 rounded-full bg-[#6b3df0] px-4 py-2.5 text-xs font-bold text-white hover:bg-[#5a2ee0]"
                  >
                    <QrCode className="h-4 w-4" /> Launch QR Scanner
                  </Link>
                  <Link
                    href={`/operations/events/${ev.event_id}`}
                    className="inline-flex items-center justify-center gap-1.5 rounded-full border border-[var(--border)] px-4 py-2.5 text-xs font-bold hover:border-[#6b3df0]"
                  >
                    <Activity className="h-4 w-4 text-[#6b3df0]" /> Attendance
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-black">Recent Scan Activity</h2>
          <Link href="/operations/activity" className="text-xs font-bold text-[#6b3df0] hover:underline">
            View all
          </Link>
        </div>
        <div className="mt-3 space-y-2 text-xs">
          {(myActivity || []).slice(0, 5).map((a) => (
            <div key={a.id} className="flex justify-between rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3">
              <div>
                <strong>{a.attendee_name}</strong> · {a.event_title} ({a.ticket_reference})
              </div>
              <span className="text-[var(--text-secondary)]">{new Date(a.checked_in_at).toLocaleTimeString()}</span>
            </div>
          ))}
          {(!myActivity || myActivity.length === 0) && (
            <div className="py-3 text-[var(--text-secondary)]">No scans recorded by you yet.</div>
          )}
        </div>
      </section>
    </div>
  );
}
