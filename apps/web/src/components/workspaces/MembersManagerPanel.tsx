"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarPlus, Search, Trash2, UserPlus, Users } from "lucide-react";
import { ApiClientError } from "@ssnsnuc/api-client";
import type { EventSummary, OrganizationSummary } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";

interface MemberRow {
  member_id: string;
  user_id: string;
  full_name: string;
  email: string;
  role_title: string;
  is_active: boolean;
  created_at: string;
  assigned_events: Array<{ event_id: string; title: string }>;
  total_scans: number;
}

interface MembersResponse {
  items: MemberRow[];
  total: number;
  pending_invitations: Array<{ id: string; email: string; status: string; expires_at: string }>;
}

export function MembersManagerPanel() {
  const qc = useQueryClient();
  const [selectedOrgId, setSelectedOrgId] = useState("");
  const [search, setSearch] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [roleTitle, setRoleTitle] = useState("Club Member");
  const [assignEventByUser, setAssignEventByUser] = useState<Record<string, string>>({});
  const [banner, setBanner] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: myOrgs } = useQuery<OrganizationSummary[]>({
    queryKey: ["my-orgs-members"],
    queryFn: async () => {
      const list = await api.get<OrganizationSummary[]>("/api/v1/organizations/mine");
      if (list.length && !selectedOrgId) setSelectedOrgId(list[0].id);
      return list;
    },
  });

  const activeOrgId = selectedOrgId || myOrgs?.[0]?.id || "";

  const { data: membersData } = useQuery<MembersResponse>({
    queryKey: ["org-members", activeOrgId, search],
    queryFn: () =>
      api.get<MembersResponse>(`/api/v1/organizations/${activeOrgId}/members?search=${encodeURIComponent(search)}`),
    enabled: Boolean(activeOrgId),
  });

  const { data: orgEvents } = useQuery<EventSummary[]>({
    queryKey: ["org-events-for-assign", activeOrgId],
    queryFn: async () => {
      const all = await api.get<EventSummary[]>("/api/v1/events/manage");
      return all.filter((e) => e.organization_id === activeOrgId);
    },
    enabled: Boolean(activeOrgId),
  });

  const addMutation = useMutation({
    mutationFn: () =>
      api.post<{ mode: string; email: string }>(`/api/v1/organizations/${activeOrgId}/members`, {
        email: inviteEmail,
        role_title: roleTitle,
      }),
    onSuccess: (res) => {
      setBanner(
        res.mode === "ADDED_DIRECTLY"
          ? `${res.email} added as an active Club Member. Their student account remains intact.`
          : `Student not yet registered. An invitation email was sent to ${res.email} to complete Gmail OTP registration first.`
      );
      setErr(null);
      setInviteEmail("");
      qc.invalidateQueries({ queryKey: ["org-members", activeOrgId] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Could not add member."),
  });

  const revokeMemberMutation = useMutation({
    mutationFn: (memberId: string) => api.delete(`/api/v1/organizations/${activeOrgId}/members/${memberId}`),
    onSuccess: () => {
      setBanner("Club Member access revoked. Student account and bookings preserved.");
      qc.invalidateQueries({ queryKey: ["org-members", activeOrgId] });
    },
  });

  const assignEventMutation = useMutation({
    mutationFn: ({ eventId, userId }: { eventId: string; userId: string }) =>
      api.post(`/api/v1/events/${eventId}/staff`, { user_id: userId, can_scan: true }),
    onSuccess: () => {
      setBanner("Assigned scanner access to event.");
      qc.invalidateQueries({ queryKey: ["org-members", activeOrgId] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : "Could not assign event."),
  });

  const revokeEventMutation = useMutation({
    mutationFn: ({ eventId, userId }: { eventId: string; userId: string }) =>
      api.delete(`/api/v1/events/${eventId}/staff/${userId}`),
    onSuccess: () => {
      setBanner("Event scanner permission revoked immediately.");
      qc.invalidateQueries({ queryKey: ["org-members", activeOrgId] });
    },
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-black tracking-tight sm:text-2xl">Club Members &amp; Event Staff</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Add registered students by Gmail as Club Members and grant explicit event-level QR scanning access.
          </p>
        </div>

        {(myOrgs?.length || 0) > 1 && (
          <select
            value={activeOrgId}
            onChange={(e) => setSelectedOrgId(e.target.value)}
            className="min-h-[40px] rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-sm"
          >
            {(myOrgs || []).map((o) => (
              <option key={o.id} value={o.id}>
                {o.name}
              </option>
            ))}
          </select>
        )}
      </div>

      {banner && <div className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-3.5 text-sm text-emerald-700 dark:text-emerald-400">{banner}</div>}
      {err && <div className="rounded-2xl border border-red-500/30 bg-red-500/10 p-3.5 text-sm text-red-600 dark:text-red-400">{err}</div>}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          addMutation.mutate();
        }}
        className="grid gap-3 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm sm:grid-cols-12"
      >
        <div className="sm:col-span-5">
          <input
            type="email"
            required
            value={inviteEmail}
            onChange={(e) => setInviteEmail(e.target.value)}
            placeholder="Registered student Gmail (e.g. student@gmail.com)"
            className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2 text-sm"
          />
        </div>
        <div className="sm:col-span-4">
          <input
            value={roleTitle}
            onChange={(e) => setRoleTitle(e.target.value)}
            placeholder="Role title (e.g. Gate Volunteer)"
            className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2 text-sm"
          />
        </div>
        <button
          type="submit"
          disabled={!activeOrgId || addMutation.isPending}
          className="inline-flex min-h-[42px] items-center justify-center gap-2 rounded-full bg-[#6b3df0] px-5 text-xs font-bold text-white hover:bg-[#5a2ee0] sm:col-span-3"
        >
          <UserPlus className="h-4 w-4" />
          {addMutation.isPending ? "Adding..." : "Add Member"}
        </button>
      </form>

      <div className="relative max-w-sm">
        <Search className="absolute left-3 top-3 h-4 w-4 text-[var(--text-secondary)]" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search club members by email..."
          className="min-h-[40px] w-full rounded-full border border-[var(--border)] bg-[var(--surface)] py-2 pl-9 pr-3 text-sm"
        />
      </div>

      <div className="space-y-3">
        {(membersData?.items || []).map((m) => (
          <div key={m.member_id} className="space-y-3 rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-bold">{m.full_name}</span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                      m.is_active ? "bg-emerald-500/15 text-emerald-700 dark:text-emerald-400" : "bg-zinc-500/20 text-zinc-400"
                    }`}
                  >
                    {m.is_active ? "ACTIVE" : "REVOKED"}
                  </span>
                </div>
                <div className="text-xs text-[var(--text-secondary)]">
                  {m.email} · {m.role_title} · Added {new Date(m.created_at).toLocaleDateString()} · {m.total_scans} check-ins
                </div>
              </div>
              {m.is_active && (
                <button
                  type="button"
                  onClick={() => revokeMemberMutation.mutate(m.member_id)}
                  className="inline-flex items-center gap-1 rounded-full border border-red-500/40 px-3 py-1.5 text-xs font-semibold text-red-500 hover:bg-red-500/10"
                >
                  <Trash2 className="h-3.5 w-3.5" /> Revoke Membership
                </button>
              )}
            </div>

            {m.is_active && (
              <div className="space-y-2 border-t border-[var(--border)] pt-3">
                <div className="flex flex-wrap gap-2">
                  {m.assigned_events.map((ae) => (
                    <span
                      key={ae.event_id}
                      className="inline-flex items-center gap-1.5 rounded-full bg-[#f3effd] px-3 py-1 text-xs font-semibold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]"
                    >
                      {ae.title}
                      <button
                        type="button"
                        onClick={() => revokeEventMutation.mutate({ eventId: ae.event_id, userId: m.user_id })}
                        className="text-red-500 hover:text-red-400"
                        aria-label="Remove event assignment"
                      >
                        ×
                      </button>
                    </span>
                  ))}
                  {m.assigned_events.length === 0 && (
                    <span className="text-xs text-[var(--text-secondary)]">No event scanning permissions assigned yet.</span>
                  )}
                </div>

                <div className="flex flex-wrap gap-2 pt-1">
                  <select
                    value={assignEventByUser[m.user_id] || ""}
                    onChange={(e) => setAssignEventByUser((p) => ({ ...p, [m.user_id]: e.target.value }))}
                    className="min-h-[36px] rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 text-xs"
                  >
                    <option value="">Assign to event...</option>
                    {(orgEvents || []).map((ev) => (
                      <option key={ev.id} value={ev.id}>
                        {ev.title}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    disabled={!assignEventByUser[m.user_id]}
                    onClick={() => assignEventMutation.mutate({ eventId: assignEventByUser[m.user_id], userId: m.user_id })}
                    className="inline-flex min-h-[36px] items-center gap-1 rounded-full bg-[#6b3df0] px-3.5 text-xs font-semibold text-white disabled:opacity-40"
                  >
                    <CalendarPlus className="h-3.5 w-3.5" /> Assign Event
                  </button>
                </div>
              </div>
            )}
          </div>
        ))}

        {membersData?.items.length === 0 && (
          <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center text-sm text-[var(--text-secondary)]">
            <Users className="mx-auto mb-2 h-8 w-8 text-[#6b3df0]" />
            No club members found.
          </div>
        )}
      </div>

      {(membersData?.pending_invitations?.length || 0) > 0 && (
        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5">
          <h2 className="mb-3 text-sm font-bold">Pending Email Invitations</h2>
          <div className="space-y-2 text-xs">
            {membersData?.pending_invitations.map((inv) => (
              <div key={inv.id} className="flex justify-between rounded-xl border border-[var(--border)] bg-[var(--bg)] p-3">
                <span>{inv.email}</span>
                <span className="text-amber-600 dark:text-amber-400">Expires {new Date(inv.expires_at).toLocaleDateString()}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
