"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { KeyRound } from "lucide-react";
import { ApiClientError } from "@ssnsnuc/api-client";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";

export default function ChangePasswordPage() {
  const router = useRouter();
  const { user, logout } = useAuth();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (newPassword.length < 8) {
      setError("New password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New password and confirmation do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await api.post("/api/v1/auth/change-password", {
        current_password: currentPassword,
        new_password: newPassword,
      });
      await logout();
      router.push("/login");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not change password.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-md py-10">
      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm sm:p-8">
        <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#f3effd] text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
          <KeyRound className="h-5 w-5" />
        </div>
        <h1 className="mt-4 text-2xl font-black tracking-tight">
          {user?.must_change_password ? "Update your temporary password" : "Change password"}
        </h1>
        <p className="mt-1 text-sm text-[var(--text-secondary)]">
          {user?.must_change_password
            ? "First-time or reset provisioned accounts must set a private password before continuing."
            : "Update your account password. All active sessions will be rotated."}
        </p>

        {error && (
          <div className="mt-4 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-600 dark:text-red-400">
            {error}
          </div>
        )}

        <form onSubmit={onSubmit} className="mt-6 space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase text-[var(--text-secondary)]">
              Current / Temporary Password
            </label>
            <input
              type="password"
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[#6b3df0]"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase text-[var(--text-secondary)]">
              New Password
            </label>
            <input
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[#6b3df0]"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase text-[var(--text-secondary)]">
              Confirm New Password
            </label>
            <input
              type="password"
              required
              minLength={8}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[#6b3df0]"
            />
          </div>
          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-full bg-[#6b3df0] py-3 text-sm font-bold text-white transition hover:bg-[#5a2ee0] disabled:opacity-60"
          >
            {submitting ? "Updating password..." : "Update Password"}
          </button>
        </form>
      </div>
    </div>
  );
}
