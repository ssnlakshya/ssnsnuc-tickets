"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, QrCode, RotateCcw, Users } from "lucide-react";
import { ApiClientError } from "@ssnsnuc/api-client";
import { api, API_BASE } from "@/lib/api";

interface AssignedEvent {
  event_id: string;
  title: string;
  venue_name?: string | null;
  start_at: string;
}

interface OpsSummary {
  event_id: string;
  title: string;
  venue_name?: string | null;
  total_confirmed_tickets: number;
  checked_in_count: number;
  remaining_count: number;
  attendance_percentage: number;
  invalid_scan_attempts?: number;
  checkins_by_member?: Array<{ email: string; count: number }>;
  tier_breakdown?: Array<{ tier_name: string; issued: number }>;
  recent_scans: Array<{
    check_in_id: string;
    ticket_reference: string;
    attendee_name: string;
    ticket_tier: string;
    scan_method: string;
    checked_in_at: string;
  }>;
}

export function OperationsSummaryPanel({
  fixedEventId,
  allowReversal = false,
}: {
  fixedEventId?: string;
  allowReversal?: boolean;
}) {
  const qc = useQueryClient();
  const [selectedEventId, setSelectedEventId] = useState(fixedEventId || "");
  const [reverseReason, setReverseReason] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: events } = useQuery<AssignedEvent[]>({
    queryKey: ["ops-assigned-events"],
    queryFn: async () => {
      const list = await api.get<AssignedEvent[]>("/api/v1/operations/assigned-events");
      if (list.length && !selectedEventId && !fixedEventId) setSelectedEventId(list[0].event_id);
      return list;
    },
    enabled: !fixedEventId,
  });

  const activeEventId = fixedEventId || selectedEventId || events?.[0]?.event_id || "";

  const { data: summary } = useQuery<OpsSummary>({
    queryKey: ["ops-summary", activeEventId],
    queryFn: () => api.get<OpsSummary>(`/api/v1/operations/events/${activeEventId}/summary`),
    enabled: Boolean(activeEventId),
    refetchInterval: 10_000,
  });

  const reverseMutation = useMutation({
    mutationFn: (checkInId: string) =>
      api.post(`/api/v1/operations/check-ins/${checkInId}/reverse`, {
        reason: reverseReason || "Admin correction",
      }),
    onSuccess: () => {
      setMsg("Check-in reversed and audited. Ticket is ACTIVE again.");
      setReverseReason("");
      setErr(null);
      qc.invalidateQueries({ queryKey: ["ops-summary", activeEventId] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Could not reverse check-in."),
  });

  const handleExportCsv = async () => {
    if (!activeEventId) return;
    const res = await fetch(`${API_BASE}/api/v1/operations/events/${activeEventId}/export.csv`, {
      credentials: "include",
    });
    if (!res.ok) return;
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `event-${activeEventId}-attendees.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-black tracking-tight sm:text-2xl">
            {summary?.title || "Event Operations & Attendance"}
          </h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Live check-in throughput, tier breakdown, scanner logs, and attendance reporting.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {!fixedEventId && (
            <select
              value={activeEventId}
              onChange={(e) => setSelectedEventId(e.target.value)}
              className="min-h-[40px] rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-sm"
            >
              {(events || []).map((ev) => (
                <option key={ev.event_id} value={ev.event_id}>
                  {ev.title}
                </option>
              ))}
            </select>
          )}
          {activeEventId && (
            <Link
              href={`/operations/events/${activeEventId}/scan`}
              className="inline-flex min-h-[40px] items-center gap-2 rounded-full bg-[#6b3df0] px-4 text-xs font-bold text-white"
            >
              <QrCode className="h-4 w-4" /> Open QR Scanner
            </Link>
          )}
          {activeEventId && allowReversal && (
            <button
              type="button"
              onClick={() => void handleExportCsv()}
              className="inline-flex min-h-[40px] items-center gap-2 rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 text-xs font-semibold"
            >
              <Download className="h-4 w-4" /> Export CSV
            </button>
          )}
        </div>
      </div>

      {msg && <div className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-700 dark:text-emerald-400">{msg}</div>}
      {err && <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-600 dark:text-red-400">{err}</div>}

      {summary ? (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
              <div className="text-xs text-[var(--text-secondary)]">Confirmed Tickets</div>
              <div className="mt-1 text-2xl font-black">{summary.total_confirmed_tickets}</div>
            </div>
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
              <div className="text-xs text-[var(--text-secondary)]">Checked In</div>
              <div className="mt-1 text-2xl font-black text-emerald-600 dark:text-emerald-400">{summary.checked_in_count}</div>
            </div>
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
              <div className="text-xs text-[var(--text-secondary)]">Remaining</div>
              <div className="mt-1 text-2xl font-black text-amber-600 dark:text-amber-400">{summary.remaining_count}</div>
            </div>
            <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-4">
              <div className="text-xs text-[var(--text-secondary)]">Attendance %</div>
              <div className="mt-1 text-2xl font-black text-[#6b3df0]">{summary.attendance_percentage}%</div>
            </div>
          </div>

          {summary.checkins_by_member && (
            <div className="grid gap-4 md:grid-cols-2">
              <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5">
                <h2 className="mb-3 text-sm font-bold">Check-ins by Staff Member</h2>
                <div className="space-y-2 text-xs">
                  {summary.checkins_by_member.map((m) => (
                    <div key={m.email} className="flex justify-between rounded-xl bg-[var(--bg)] px-3 py-2">
                      <span>{m.email}</span>
                      <strong>{m.count}</strong>
                    </div>
                  ))}
                  {summary.checkins_by_member.length === 0 && <div className="text-[var(--text-secondary)]">No scans yet.</div>}
                </div>
              </div>
              <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5">
                <h2 className="mb-3 text-sm font-bold">Ticket Tier &amp; Invalid Scans</h2>
                <div className="space-y-2 text-xs">
                  {(summary.tier_breakdown || []).map((t) => (
                    <div key={t.tier_name} className="flex justify-between rounded-xl bg-[var(--bg)] px-3 py-2">
                      <span>{t.tier_name}</span>
                      <strong>{t.issued} issued</strong>
                    </div>
                  ))}
                  <div className="flex justify-between rounded-xl border border-red-500/20 bg-red-500/10 px-3 py-2 text-red-600 dark:text-red-400">
                    <span>Invalid / Rejected Scan Attempts</span>
                    <strong>{summary.invalid_scan_attempts ?? 0}</strong>
                  </div>
                </div>
              </div>
            </div>
          )}

          <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-bold">Recent Admissions</h2>
              {allowReversal && (
                <input
                  value={reverseReason}
                  onChange={(e) => setReverseReason(e.target.value)}
                  placeholder="Correction reason (for Admin reversal)"
                  className="min-h-[36px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 text-xs"
                />
              )}
            </div>
            <div className="space-y-2">
              {summary.recent_scans.map((s) => (
                <div key={s.check_in_id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3 text-xs">
                  <div>
                    <strong>{s.attendee_name}</strong> · <span className="font-mono text-[#6b3df0]">{s.ticket_reference}</span> · {s.ticket_tier} ({s.scan_method})
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-[var(--text-secondary)]">{new Date(s.checked_in_at).toLocaleTimeString()}</span>
                    {allowReversal && (
                      <button
                        type="button"
                        onClick={() => reverseMutation.mutate(s.check_in_id)}
                        className="inline-flex items-center gap-1 rounded-full border border-amber-500/40 px-2.5 py-1 text-[11px] font-semibold text-amber-600 dark:text-amber-400"
                      >
                        <RotateCcw className="h-3 w-3" /> Reverse
                      </button>
                    )}
                  </div>
                </div>
              ))}
              {summary.recent_scans.length === 0 && (
                <div className="py-6 text-center text-xs text-[var(--text-secondary)]">
                  <Users className="mx-auto mb-1 h-6 w-6 text-[#6b3df0]" />
                  Waiting for first attendee check-in.
                </div>
              )}
            </div>
          </div>
        </>
      ) : (
        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center text-sm text-[var(--text-secondary)]">
          No assigned events available for operations.
        </div>
      )}
    </div>
  );
}
