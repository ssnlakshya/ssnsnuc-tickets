"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LogOut, ShieldBan, ShieldCheck, Trash2, UserPlus } from "lucide-react";
import type { OrganizationSummary, PaginatedResponse, User } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";

const OFFICIAL_ROLES = ["SUPER_ADMIN", "ADMIN", "CLUB_MEMBER", "STUDENT"] as const;

export default function SuperAdminUsersPage() {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [selectedUserId, setSelectedUserId] = useState("");
  const [roleName, setRoleName] = useState<string>("ADMIN");
  const [orgId, setOrgId] = useState<string>("");
  const [banner, setBanner] = useState<string | null>(null);

  const { data: usersPage, isLoading } = useQuery<PaginatedResponse<User>>({
    queryKey: ["sa-admin-users", search],
    queryFn: () =>
      api.get<PaginatedResponse<User>>(
        `/api/v1/admin/users?page=1&page_size=50${search ? `&search=${encodeURIComponent(search)}` : ""}`
      ),
  });

  const { data: orgs } = useQuery<OrganizationSummary[]>({
    queryKey: ["sa-admin-orgs"],
    queryFn: () => api.get<OrganizationSummary[]>("/api/v1/organizations"),
  });

  const assignMutation = useMutation({
    mutationFn: () =>
      api.post("/api/v1/admin/roles/assign", {
        user_id: selectedUserId,
        role_name: roleName,
        organization_id: roleName === "ADMIN" || roleName === "CLUB_MEMBER" ? orgId || null : null,
      }),
    onSuccess: () => {
      setSelectedUserId("");
      setBanner("Role assigned.");
      qc.invalidateQueries({ queryKey: ["sa-admin-users"] });
    },
  });

  const revokeMutation = useMutation({
    mutationFn: (assignmentId: string) => api.delete(`/api/v1/admin/roles/assignments/${assignmentId}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sa-admin-users"] }),
  });

  const suspendMutation = useMutation({
    mutationFn: (payload: { id: string; is_suspended: boolean }) =>
      api.patch(`/api/v1/admin/users/${payload.id}/suspend`, {
        is_suspended: payload.is_suspended,
        reason: payload.is_suspended ? "Suspended by Super Admin" : null,
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["sa-admin-users"] }),
  });

  const revokeSessionsMutation = useMutation({
    mutationFn: (userId: string) => api.post(`/api/v1/super-admin/users/${userId}/revoke-sessions`, {}),
    onSuccess: () => setBanner("All active sessions revoked for user."),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-black tracking-tight">Users &amp; Role Governance</h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Manage accounts across the four official roles: Super Admin, Club Admin, Club Member, and Student.
          </p>
        </div>
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search by email..."
          className="w-full rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-2 text-sm outline-none focus:border-[#6b3df0] sm:w-72"
        />
      </div>

      {banner && <div className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-700 dark:text-emerald-400">{banner}</div>}

      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-5 shadow-sm">
        <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-[#6b3df0]">
          <UserPlus className="h-4 w-4" /> Assign Scoped Role
        </div>
        <div className="mt-3 grid gap-3 sm:grid-cols-4">
          <select
            value={selectedUserId}
            onChange={(e) => setSelectedUserId(e.target.value)}
            className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
          >
            <option value="">Select user...</option>
            {(usersPage?.items || []).map((u) => (
              <option key={u.id} value={u.id}>
                {u.profile?.full_name || u.username || u.email} ({u.email})
              </option>
            ))}
          </select>

          <select
            value={roleName}
            onChange={(e) => setRoleName(e.target.value)}
            className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm"
          >
            {OFFICIAL_ROLES.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>

          <select
            value={orgId}
            onChange={(e) => setOrgId(e.target.value)}
            disabled={roleName === "SUPER_ADMIN" || roleName === "STUDENT"}
            className="rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm disabled:opacity-50"
          >
            <option value="">Global / Select Club Scope...</option>
            {(orgs || []).map((o) => (
              <option key={o.id} value={o.id}>
                {o.name} ({o.institution})
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={!selectedUserId || assignMutation.isPending}
            onClick={() => assignMutation.mutate()}
            className="rounded-full bg-[#6b3df0] px-5 py-2 text-xs font-bold text-white disabled:opacity-50"
          >
            {assignMutation.isPending ? "Assigning..." : "Grant Role"}
          </button>
        </div>
      </div>

      <div className="overflow-x-auto rounded-3xl border border-[var(--border)] bg-[var(--surface)] shadow-sm">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-[var(--border)] bg-[var(--bg)] text-xs font-bold uppercase text-[var(--text-secondary)]">
            <tr>
              <th className="px-5 py-3.5">User</th>
              <th className="px-5 py-3.5">Institution</th>
              <th className="px-5 py-3.5">Role Assignments</th>
              <th className="px-5 py-3.5">Status</th>
              <th className="px-5 py-3.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {isLoading ? (
              <tr>
                <td colSpan={5} className="px-5 py-8 text-center text-[var(--text-secondary)]">
                  Loading users...
                </td>
              </tr>
            ) : (
              (usersPage?.items || []).map((u) => (
                <tr key={u.id}>
                  <td className="px-5 py-3.5">
                    <div className="font-bold">{u.profile?.full_name || u.username || "User"}</div>
                    <div className="text-xs text-[var(--text-secondary)]">
                      {u.username ? `${u.username} · ` : ""}
                      {u.email}
                    </div>
                  </td>
                  <td className="px-5 py-3.5 text-xs font-semibold">{u.profile?.institution || "—"}</td>
                  <td className="px-5 py-3.5">
                    <div className="flex flex-wrap gap-1.5">
                      {u.roles.map((r) => (
                        <span
                          key={r.id}
                          className="inline-flex items-center gap-1 rounded-full bg-[#f3effd] px-2.5 py-0.5 text-[11px] font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]"
                        >
                          {r.role_name}
                          <button
                            type="button"
                            onClick={() => revokeMutation.mutate(r.id)}
                            title="Revoke role"
                            className="ml-0.5 text-red-500 hover:text-red-700"
                          >
                            <Trash2 className="h-3 w-3" />
                          </button>
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="px-5 py-3.5">
                    {u.is_suspended ? (
                      <span className="rounded-full bg-red-500/15 px-2.5 py-0.5 text-[11px] font-bold text-red-500">
                        SUSPENDED
                      </span>
                    ) : (
                      <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-bold text-emerald-600 dark:text-emerald-400">
                        {u.is_active ? "ACTIVE" : "INACTIVE"}
                      </span>
                    )}
                  </td>
                  <td className="px-5 py-3.5 text-right">
                    <div className="inline-flex gap-2">
                      <button
                        type="button"
                        onClick={() => revokeSessionsMutation.mutate(u.id)}
                        className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] px-3 py-1 text-xs font-semibold hover:border-[#6b3df0]"
                      >
                        <LogOut className="h-3.5 w-3.5" /> Revoke Sessions
                      </button>
                      <button
                        type="button"
                        onClick={() => suspendMutation.mutate({ id: u.id, is_suspended: !u.is_suspended })}
                        className="inline-flex items-center gap-1 rounded-full border border-[var(--border)] px-3 py-1 text-xs font-semibold hover:border-[#6b3df0]"
                      >
                        {u.is_suspended ? (
                          <>
                            <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" /> Restore
                          </>
                        ) : (
                          <>
                            <ShieldBan className="h-3.5 w-3.5 text-red-500" /> Suspend
                          </>
                        )}
                      </button>
                    </div>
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
