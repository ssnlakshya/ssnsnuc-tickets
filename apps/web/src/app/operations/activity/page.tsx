"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { api } from "@/lib/api";

interface ScanActivityItem {
  id: string;
  event_title: string;
  ticket_reference: string;
  attendee_name: string;
  checked_in_at: string;
}

export default function OperationsActivityPage() {
  const { data: myActivity, isLoading } = useQuery<ScanActivityItem[]>({
    queryKey: ["my-scan-activity-all"],
    queryFn: () => api.get<ScanActivityItem[]>("/api/v1/operations/my-activity"),
  });

  return (
    <div className="space-y-5">
      <Link href="/operations" className="inline-flex items-center gap-1.5 text-xs font-bold text-[#6b3df0]">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to Club Operations
      </Link>
      <div>
        <h1 className="text-2xl font-black tracking-tight">My Scan Activity</h1>
        <p className="text-sm text-[var(--text-secondary)]">Personal audit trail of verified attendee check-ins.</p>
      </div>

      {isLoading ? (
        <div className="h-40 animate-pulse rounded-3xl bg-[var(--surface)]" />
      ) : (
        <div className="space-y-2 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
          {(myActivity || []).map((a) => (
            <div key={a.id} className="flex flex-wrap justify-between gap-2 rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs">
              <div>
                <strong>{a.attendee_name}</strong> · {a.event_title} ·{" "}
                <span className="font-mono text-[#6b3df0]">{a.ticket_reference}</span>
              </div>
              <span className="text-[var(--text-secondary)]">
                {new Date(a.checked_in_at).toLocaleString("en-IN")}
              </span>
            </div>
          ))}
          {(!myActivity || myActivity.length === 0) && (
            <div className="py-6 text-center text-sm text-[var(--text-secondary)]">No scans recorded yet.</div>
          )}
        </div>
      )}
    </div>
  );
}
