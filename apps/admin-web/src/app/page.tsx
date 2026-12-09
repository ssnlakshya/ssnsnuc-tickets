"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Activity, CalendarDays, FileSpreadsheet, QrCode, Users } from "lucide-react";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import { adminApi } from "@/lib/api";
import { useAdminAuth } from "@/components/providers";

interface FinanceSummary {
  pending_verification: number;
  approved_payments: number;
  gross_confirmed_paise: number;
  unmatched_transactions: number;
}

interface AssignedEventItem {
  event_id: string;
  title: string;
  organization_name: string;
  venue_name?: string | null;
}

export default function AdminOverviewPage() {
  const { user } = useAdminAuth();
  const perms = new Set(user?.permissions || []);

  const { data: financeSummary } = useQuery<FinanceSummary>({
    queryKey: ["overview-finance"],
    queryFn: () => adminApi.get<FinanceSummary>("/api/v1/finance/summary"),
    enabled: perms.has("payment:view_queue"),
  });

  const { data: assignedEvents } = useQuery<AssignedEventItem[]>({
    queryKey: ["overview-assigned-events"],
    queryFn: () => adminApi.get<AssignedEventItem[]>("/api/v1/operations/assigned-events"),
    enabled: perms.has("ticket:checkin") || perms.has("checkin:stats"),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black tracking-tight sm:text-3xl">Operations Overview</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Signed in as {user?.profile?.full_name || user?.email} ·{" "}
            <span className="font-semibold text-[#6b3df0]">
              {Array.from(new Set(user?.roles.map((r) => r.role_name))).join(", ")}
            </span>
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {perms.has("ticket:checkin") && (
            <Link
              href="/scanner"
              className="inline-flex items-center gap-2 rounded-full bg-[#6b3df0] px-5 py-2.5 text-xs font-bold text-white shadow-sm hover:bg-[#5a2ee0]"
            >
              <QrCode className="h-4 w-4" /> Open QR Scanner
            </Link>
          )}
          {perms.has("event:create") && (
            <Link
              href="/events"
              className="inline-flex items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-5 py-2.5 text-xs font-bold hover:border-[#6b3df0]"
            >
              <CalendarDays className="h-4 w-4 text-[#6b3df0]" /> Manage Events
            </Link>
          )}
        </div>
      </div>

      {financeSummary && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
            <div className="flex items-center justify-between text-xs font-bold text-[var(--text-secondary)]">
              <span>PENDING VERIFICATIONS</span>
              <FileSpreadsheet className="h-4 w-4 text-amber-500" />
            </div>
            <div className="mt-2 text-3xl font-black">{financeSummary.pending_verification}</div>
          </div>
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
            <div className="text-xs font-bold text-[var(--text-secondary)]">APPROVED PAYMENTS</div>
            <div className="mt-2 text-3xl font-black text-emerald-600 dark:text-emerald-400">
              {financeSummary.approved_payments}
            </div>
          </div>
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
            <div className="text-xs font-bold text-[var(--text-secondary)]">GROSS CONFIRMED COLLECTIONS</div>
            <div className="mt-2 text-3xl font-black text-[#6b3df0]">
              {formatPaiseToInr(financeSummary.gross_confirmed_paise)}
            </div>
          </div>
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
            <div className="text-xs font-bold text-[var(--text-secondary)]">UNMATCHED BANK CREDITS</div>
            <div className="mt-2 text-3xl font-black">{financeSummary.unmatched_transactions}</div>
          </div>
        </div>
      )}

      {assignedEvents && (
        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Activity className="h-5 w-5 text-[#6b3df0]" />
              <h2 className="text-lg font-black">Assigned Operations &amp; Check-In Events</h2>
            </div>
            <Link href="/operations" className="text-xs font-bold text-[#6b3df0] hover:underline">
              View live attendance
            </Link>
          </div>
          <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {assignedEvents.slice(0, 6).map((ev) => (
              <div key={ev.event_id} className="rounded-2xl border border-[var(--border)] bg-[var(--bg)] p-4">
                <div className="text-[11px] font-bold uppercase text-[#6b3df0]">{ev.organization_name}</div>
                <div className="mt-1 font-bold">{ev.title}</div>
                <div className="mt-0.5 text-xs text-[var(--text-secondary)]">{ev.venue_name || "Campus Venue"}</div>
              </div>
            ))}
            {!assignedEvents.length && (
              <div className="col-span-full py-4 text-sm text-[var(--text-secondary)]">
                No operational events assigned to your account yet.
              </div>
            )}
          </div>
        </div>
      )}

      {perms.has("user:manage") && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-3xl border border-[#6b3df0]/25 bg-[#f3effd] p-6 dark:bg-[#20193a]">
          <div className="flex items-center gap-3">
            <Users className="h-6 w-6 text-[#6b3df0]" />
            <div>
              <div className="font-black">Platform Role Governance (4 Official Roles)</div>
              <div className="text-xs text-[var(--text-secondary)]">
                Assign Super Admin, Club Head (Admin), or Club Member scopes without touching existing Student passes.
              </div>
            </div>
          </div>
          <Link href="/users" className="rounded-full bg-[#6b3df0] px-5 py-2 text-xs font-bold text-white">
            Manage Users &amp; Roles
          </Link>
        </div>
      )}
    </div>
  );
}
