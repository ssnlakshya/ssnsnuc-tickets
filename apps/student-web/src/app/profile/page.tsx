"use client";

import Link from "next/link";
import { LogOut, ShieldCheck } from "lucide-react";
import { useAuth } from "@/components/providers";

export default function ProfilePage() {
  const { user, isLoading, logout } = useAuth();

  if (isLoading) {
    return <div className="h-40 animate-pulse rounded-2xl bg-[var(--surface)]" />;
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 text-center">
        <h1 className="text-xl font-bold">Sign in to view your profile</h1>
        <p className="mt-2 text-sm text-[var(--text-secondary)]">
          Access your SSN/SNUC profile, digital tickets, and saved events.
        </p>
        <Link
          href="/login"
          className="mt-5 inline-block rounded-full bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white"
        >
          Sign in
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 sm:p-8">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">{user.profile?.full_name || "Student"}</h1>
            <p className="text-sm text-[var(--text-secondary)]">{user.email}</p>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-400">
            <ShieldCheck className="h-3.5 w-3.5" />
            {user.profile?.institution || "SSN"}
          </span>
        </div>

        <dl className="mt-6 grid gap-4 border-t border-[var(--border)] pt-6 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-xs uppercase text-[var(--text-secondary)]">Department</dt>
            <dd className="mt-1 font-medium">{user.profile?.department || "—"}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-[var(--text-secondary)]">Year of Study</dt>
            <dd className="mt-1 font-medium">{user.profile?.year_of_study || "—"}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-[var(--text-secondary)]">Roll Number</dt>
            <dd className="mt-1 font-medium">{user.profile?.roll_number || "—"}</dd>
          </div>
          <div>
            <dt className="text-xs uppercase text-[var(--text-secondary)]">Roles</dt>
            <dd className="mt-1 flex flex-wrap gap-1.5">
              {user.roles.map((r) => (
                <span key={r.id} className="rounded-md bg-[var(--surface-elevated)] px-2 py-0.5 text-xs font-medium">
                  {r.role_name}
                </span>
              ))}
            </dd>
          </div>
        </dl>

        <button
          type="button"
          onClick={logout}
          className="mt-6 inline-flex items-center gap-2 rounded-full border border-red-500/40 px-4 py-2 text-xs font-semibold text-red-400 transition hover:bg-red-500/10"
        >
          <LogOut className="h-4 w-4" />
          Sign out
        </button>
      </div>
    </div>
  );
}
