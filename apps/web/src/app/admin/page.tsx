"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Activity, Building2, CalendarDays, QrCode, UserPlus } from "lucide-react";
import type { EventSummary, OrganizationSummary } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";

export default function ClubAdminOverviewPage() {
  const { user } = useAuth();

  const { data: myOrgs } = useQuery<OrganizationSummary[]>({
    queryKey: ["admin-my-orgs-overview"],
    queryFn: () => api.get<OrganizationSummary[]>("/api/v1/organizations/mine"),
  });

  const { data: myEvents } = useQuery<EventSummary[]>({
    queryKey: ["admin-manage-events-overview"],
    queryFn: () => api.get<EventSummary[]>("/api/v1/events/manage"),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black tracking-tight sm:text-3xl">Club Admin Dashboard</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Signed in as {user?.profile?.full_name || user?.username || user?.email}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            href="/admin/events/create"
            className="inline-flex items-center gap-2 rounded-full bg-[#6b3df0] px-5 py-2.5 text-xs font-bold text-white"
          >
            <CalendarDays className="h-4 w-4" /> Create Event
          </Link>
          <Link
            href="/admin/members"
            className="inline-flex items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-5 py-2.5 text-xs font-bold hover:border-[#6b3df0]"
          >
            <UserPlus className="h-4 w-4 text-[#6b3df0]" /> Manage Club Members
          </Link>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-bold text-[var(--text-secondary)]">
            <span>MY CLUBS</span>
            <Building2 className="h-4 w-4 text-[#6b3df0]" />
          </div>
          <div className="mt-2 text-3xl font-black">{myOrgs?.length ?? 0}</div>
        </div>
        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-bold text-[var(--text-secondary)]">
            <span>MANAGED EVENTS</span>
            <CalendarDays className="h-4 w-4 text-[#6b3df0]" />
          </div>
          <div className="mt-2 text-3xl font-black">{myEvents?.length ?? 0}</div>
        </div>
        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-bold text-[var(--text-secondary)]">
            <span>PUBLISHED EVENTS</span>
            <Activity className="h-4 w-4 text-emerald-500" />
          </div>
          <div className="mt-2 text-3xl font-black text-emerald-600 dark:text-emerald-400">
            {(myEvents || []).filter((e) => e.status === "PUBLISHED").length}
          </div>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <Link
          href="/admin/reports"
          className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm transition hover:border-[#6b3df0]"
        >
          <Activity className="h-5 w-5 text-[#6b3df0]" />
          <div className="mt-3 text-base font-black">Attendance &amp; Check-In Reports</div>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            Track live check-in throughput, export attendee CSVs, and perform audited check-in corrections.
          </p>
        </Link>
        <Link
          href="/operations"
          className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm transition hover:border-[#6b3df0]"
        >
          <QrCode className="h-5 w-5 text-[#6b3df0]" />
          <div className="mt-3 text-base font-black">Launch QR Scanner</div>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            Open gate admission controls for your club&apos;s published events.
          </p>
        </Link>
      </div>
    </div>
  );
}
