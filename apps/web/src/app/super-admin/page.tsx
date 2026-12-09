"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Building2, CalendarDays, CreditCard, FileSpreadsheet, ScrollText, Users } from "lucide-react";
import { formatPaiseToInr } from "@ssnsnuc/api-client";
import type { EventSummary } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";

interface FinanceSummary {
  pending_verification: number;
  approved_payments: number;
  gross_confirmed_paise: number;
  unmatched_merchant_transactions: number;
}

export default function SuperAdminOverviewPage() {
  const { user } = useAuth();

  const { data: financeSummary } = useQuery<FinanceSummary>({
    queryKey: ["sa-overview-finance"],
    queryFn: () => api.get<FinanceSummary>("/api/v1/finance/summary"),
  });

  const { data: events } = useQuery<EventSummary[]>({
    queryKey: ["sa-overview-events"],
    queryFn: () => api.get<EventSummary[]>("/api/v1/events/manage"),
  });

  const pendingApprovals = (events || []).filter((e) => e.status === "PENDING_APPROVAL").length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black tracking-tight sm:text-3xl">Super Admin Console</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Platform governance · Signed in as {user?.profile?.full_name || user?.email}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            href="/super-admin/clubs"
            className="inline-flex items-center gap-2 rounded-full bg-[#6b3df0] px-5 py-2.5 text-xs font-bold text-white"
          >
            <Building2 className="h-4 w-4" /> Provision Club &amp; Admin
          </Link>
          <Link
            href="/super-admin/reconciliation"
            className="inline-flex items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-5 py-2.5 text-xs font-bold hover:border-[#6b3df0]"
          >
            <FileSpreadsheet className="h-4 w-4 text-[#6b3df0]" /> Verify UPI Payments
          </Link>
        </div>
      </div>

      {financeSummary && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
            <div className="text-xs font-bold text-[var(--text-secondary)]">PENDING VERIFICATIONS</div>
            <div className="mt-2 text-3xl font-black text-amber-500">{financeSummary.pending_verification}</div>
          </div>
          <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
            <div className="text-xs font-bold text-[var(--text-secondary)]">APPROVED PAYMENTS</div>
            <div className="mt-2 text-3xl font-black text-emerald-600 dark:text-emerald-400">
              {financeSummary.approved_payments}
            </div>
          </div>
          <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
            <div className="text-xs font-bold text-[var(--text-secondary)]">GROSS COLLECTIONS</div>
            <div className="mt-2 text-3xl font-black text-[#6b3df0]">
              {formatPaiseToInr(financeSummary.gross_confirmed_paise)}
            </div>
          </div>
          <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
            <div className="text-xs font-bold text-[var(--text-secondary)]">EVENT APPROVALS PENDING</div>
            <div className="mt-2 text-3xl font-black">{pendingApprovals}</div>
          </div>
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Link href="/super-admin/clubs" className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm hover:border-[#6b3df0]">
          <Building2 className="h-5 w-5 text-[#6b3df0]" />
          <div className="mt-3 font-black">Clubs &amp; Club Admins</div>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">Create clubs, provision Club Admin accounts, reset credentials.</p>
        </Link>
        <Link href="/super-admin/events" className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm hover:border-[#6b3df0]">
          <CalendarDays className="h-5 w-5 text-[#6b3df0]" />
          <div className="mt-3 font-black">Events &amp; Approvals</div>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">Approve or request changes for submitted club events.</p>
        </Link>
        <Link href="/super-admin/merchant" className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm hover:border-[#6b3df0]">
          <CreditCard className="h-5 w-5 text-[#6b3df0]" />
          <div className="mt-3 font-black">Central Merchant UPI</div>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">Manage official SSN Lakshya UPI configuration.</p>
        </Link>
        <Link href="/super-admin/audit-logs" className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm hover:border-[#6b3df0]">
          <ScrollText className="h-5 w-5 text-[#6b3df0]" />
          <div className="mt-3 font-black">Security Audit Logs</div>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">Inspect provisioning, RBAC, and payment audit trails.</p>
        </Link>
      </div>
    </div>
  );
}
