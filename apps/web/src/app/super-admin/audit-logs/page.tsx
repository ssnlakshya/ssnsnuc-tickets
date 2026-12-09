"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ScrollText } from "lucide-react";
import { api } from "@/lib/api";

interface AuditLogItem {
  id: string;
  actor_user_id?: string | null;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  after_json?: Record<string, unknown> | null;
  created_at: string;
}

interface AuditLogPage {
  items: AuditLogItem[];
  total: number;
  page: number;
  page_size: number;
}

export default function SuperAdminAuditLogsPage() {
  const [page, setPage] = useState(1);

  const { data, isLoading } = useQuery<AuditLogPage>({
    queryKey: ["sa-audit-logs", page],
    queryFn: () => api.get<AuditLogPage>(`/api/v1/admin/audit-logs?page=${page}&page_size=30`),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black tracking-tight">Security &amp; Operations Audit Logs</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Immutable trail of logins, role assignments, club provisioning, payment approvals, and check-in actions.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            className="rounded-full border border-[var(--border)] px-3 py-1.5 font-semibold disabled:opacity-40"
          >
            Previous
          </button>
          <span className="font-bold">Page {page}</span>
          <button
            type="button"
            disabled={!data || page * 30 >= data.total}
            onClick={() => setPage((p) => p + 1)}
            className="rounded-full border border-[var(--border)] px-3 py-1.5 font-semibold disabled:opacity-40"
          >
            Next
          </button>
        </div>
      </div>

      <div className="overflow-x-auto rounded-3xl border border-[var(--border)] bg-[var(--surface)] shadow-sm">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[var(--border)] bg-[var(--bg)] font-bold uppercase text-[var(--text-secondary)]">
            <tr>
              <th className="px-4 py-3">Timestamp</th>
              <th className="px-4 py-3">Action</th>
              <th className="px-4 py-3">Entity</th>
              <th className="px-4 py-3">Details</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {isLoading ? (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-[var(--text-secondary)]">
                  Loading audit logs...
                </td>
              </tr>
            ) : !data?.items?.length ? (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-[var(--text-secondary)]">
                  <ScrollText className="mx-auto mb-2 h-6 w-6 text-[#6b3df0]" />
                  No audit events recorded yet.
                </td>
              </tr>
            ) : (
              data.items.map((log) => (
                <tr key={log.id}>
                  <td className="whitespace-nowrap px-4 py-3 text-[var(--text-secondary)]">
                    {new Date(log.created_at).toLocaleString("en-IN")}
                  </td>
                  <td className="px-4 py-3 font-mono font-bold text-[#6b3df0]">{log.action}</td>
                  <td className="px-4 py-3">
                    {log.entity_type} {log.entity_id ? `(${log.entity_id.slice(0, 8)}...)` : ""}
                  </td>
                  <td className="max-w-md truncate px-4 py-3 text-[var(--text-secondary)]">
                    {log.after_json ? JSON.stringify(log.after_json) : "—"}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
