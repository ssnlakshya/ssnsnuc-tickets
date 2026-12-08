"use client";

import { useAdminAuth } from "@/components/providers";

export default function AdminOverviewPage() {
  const { user } = useAdminAuth();
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Operations Overview</h1>
        <p className="text-sm text-[var(--text-secondary)]">
          Signed in as {user?.profile?.full_name || user?.email} ({user?.roles.map((r) => r.role_name).join(", ")})
        </p>
      </div>
      <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-6 text-sm text-[var(--text-secondary)]">
        Role-scoped KPIs, Finance reconciliation queues, Club event approvals, and Festival analytics will activate across Phases 2–7.
      </div>
    </div>
  );
}
