"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRightLeft, Bell, CheckCheck, KeyRound, LogOut, ShieldCheck } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";

interface NotificationItem {
  id: string;
  title: string;
  body: string;
  notification_type: string;
  is_read: boolean;
  created_at: string;
}

export default function ProfilePage() {
  const { user, isLoading, logout } = useAuth();
  const qc = useQueryClient();

  const { data: notifications } = useQuery<NotificationItem[]>({
    queryKey: ["my-notifications"],
    queryFn: () => api.get<NotificationItem[]>("/api/v1/notifications/my"),
    enabled: Boolean(user),
  });

  const markReadMutation = useMutation({
    mutationFn: (id: string) => api.post(`/api/v1/notifications/${id}/read`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["my-notifications"] }),
  });

  if (isLoading) {
    return <div className="h-40 animate-pulse rounded-2xl bg-[var(--surface)]" />;
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center shadow-sm">
        <h1 className="text-xl font-black">Sign in to view your profile</h1>
        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          Access your SSN/SNUC profile, digital tickets, notifications, and authorized club workspaces.
        </p>
        <Link
          href="/login?redirect=/profile"
          className="mt-5 inline-block rounded-full bg-[#6b3df0] px-6 py-2.5 text-sm font-bold text-white"
        >
          Sign in
        </Link>
      </div>
    );
  }

  const hasSuperAdmin = Boolean(user.workspaces?.super_admin);
  const hasAdmin = Boolean(user.workspaces?.admin);
  const hasOperations = Boolean(user.workspaces?.operations);

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-black tracking-tight">{user.profile?.full_name || user.username || "Student"}</h1>
            <p className="text-sm text-[var(--text-secondary)]">{user.email}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-3 py-1 text-xs font-bold text-emerald-700 dark:text-emerald-400">
              <ShieldCheck className="h-3.5 w-3.5" />
              {user.profile?.institution || "SSN"}
            </span>
            {user.is_institutionally_verified && (
              <span className="rounded-full bg-[#f3effd] px-3 py-1 text-xs font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
                Institutional Domain Verified
              </span>
            )}
          </div>
        </div>

        <dl className="mt-6 grid gap-4 border-t border-[var(--border)] pt-6 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-xs font-semibold uppercase text-[var(--text-secondary)]">Department</dt>
            <dd className="mt-1 font-semibold">{user.profile?.department || "—"}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase text-[var(--text-secondary)]">Year of Study</dt>
            <dd className="mt-1 font-semibold">{user.profile?.year_of_study || "—"}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase text-[var(--text-secondary)]">Roll Number</dt>
            <dd className="mt-1 font-semibold">{user.profile?.roll_number || "—"}</dd>
          </div>
          <div>
            <dt className="text-xs font-semibold uppercase text-[var(--text-secondary)]">Active Roles</dt>
            <dd className="mt-1 flex flex-wrap gap-1.5">
              {Array.from(new Set(user.roles.map((r) => r.role_name))).map((roleName) => (
                <span
                  key={roleName}
                  className="rounded-full bg-[#f3effd] px-2.5 py-0.5 text-[11px] font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]"
                >
                  {roleName}
                </span>
              ))}
            </dd>
          </div>
        </dl>

        {/* Role-aware Workspace Switcher (Unified Same-Origin Navigation) */}
        {(hasSuperAdmin || hasAdmin || hasOperations) && (
          <div className="mt-6 rounded-2xl border border-[#6b3df0]/25 bg-[#f3effd] p-4 dark:bg-[#20193a]">
            <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-[#6b3df0] dark:text-[#b49eff]">
              <ArrowRightLeft className="h-3.5 w-3.5" />
              Switch Workspace
            </div>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Your single account holds authorized operational roles. Switch workspaces seamlessly without re-logging in.
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {hasSuperAdmin && (
                <Link
                  href="/super-admin"
                  className="rounded-full bg-[#6b3df0] px-4 py-1.5 text-xs font-bold text-white"
                >
                  Super Admin &amp; Finance
                </Link>
              )}
              {hasAdmin && (
                <Link
                  href="/admin"
                  className="rounded-full bg-[#6b3df0] px-4 py-1.5 text-xs font-bold text-white"
                >
                  Club Admin Dashboard
                </Link>
              )}
              {hasOperations && (
                <Link
                  href="/operations"
                  className="rounded-full border border-[#6b3df0] bg-[var(--surface)] px-4 py-1.5 text-xs font-bold text-[#6b3df0]"
                >
                  Club Operations &amp; QR Scanner
                </Link>
              )}
            </div>
          </div>
        )}

        <div className="mt-6 flex flex-wrap gap-3">
          <Link
            href="/change-password"
            className="inline-flex items-center gap-2 rounded-full border border-[var(--border)] px-4 py-2 text-xs font-bold hover:border-[#6b3df0]"
          >
            <KeyRound className="h-4 w-4 text-[#6b3df0]" />
            Change Password
          </Link>
          <button
            type="button"
            onClick={() => void logout()}
            className="inline-flex items-center gap-2 rounded-full border border-red-500/40 px-4 py-2 text-xs font-bold text-red-500 transition hover:bg-red-500/10"
          >
            <LogOut className="h-4 w-4" />
            Logout
          </button>
        </div>
      </div>

      {/* Notifications Center */}
      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm sm:p-8">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bell className="h-5 w-5 text-[#6b3df0]" />
            <h2 className="text-lg font-black">Notifications</h2>
          </div>
        </div>
        <div className="mt-4 space-y-2.5">
          {!notifications?.length ? (
            <div className="py-6 text-center text-xs text-[var(--text-secondary)]">
              You are all caught up. Updates on bookings, UPI approvals, and club assignments appear here.
            </div>
          ) : (
            notifications.map((n) => (
              <div
                key={n.id}
                className={`flex items-start justify-between gap-3 rounded-2xl border border-[var(--border)] p-4 ${
                  n.is_read ? "bg-[var(--bg)]" : "bg-[#f3effd]/70 dark:bg-[#20193a]"
                }`}
              >
                <div>
                  <div className="text-xs font-bold text-[var(--text-primary)]">{n.title}</div>
                  <p className="mt-0.5 text-xs text-[var(--text-secondary)]">{n.body}</p>
                  <div className="mt-1 text-[10px] text-[var(--text-secondary)]">
                    {new Date(n.created_at).toLocaleString("en-IN")}
                  </div>
                </div>
                {!n.is_read && (
                  <button
                    type="button"
                    onClick={() => markReadMutation.mutate(n.id)}
                    className="inline-flex shrink-0 items-center gap-1 rounded-full bg-[var(--surface)] px-3 py-1 text-[11px] font-bold text-[#6b3df0] shadow-sm"
                  >
                    <CheckCheck className="h-3.5 w-3.5" /> Read
                  </button>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
