"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ApiClientError } from "@ssnsnuc/api-client";
import type { TokenPairResponse } from "@ssnsnuc/shared-types";
import { adminApi } from "@/lib/api";
import { useAdminAuth } from "@/components/providers";

export default function AdminLoginPage() {
  const router = useRouter();
  const { loginWithTokens } = useAdminAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const resp = await adminApi.post<TokenPairResponse>("/api/v1/auth/login", {
        email,
        password,
        device_info: "admin-web",
      });
      const hasAdminRole = resp.user.roles.some((r) => r.role_name !== "STUDENT");
      if (!hasAdminRole) {
        setError("This portal is restricted to Club, Festival, Finance, Tech, and Super Admin accounts.");
        setSubmitting(false);
        return;
      }
      loginWithTokens(resp.access_token, resp.refresh_token, resp.user);
      router.push("/");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Login failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <div className="w-full max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 shadow-xl">
        <div className="text-xs font-bold uppercase tracking-widest text-indigo-400">SSN Lakshya</div>
        <h1 className="mt-1 text-2xl font-bold">Admin &amp; Finance Sign In</h1>
        {error && <div className="mt-4 rounded-xl border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-400">{error}</div>}
        <form onSubmit={onSubmit} className="mt-6 space-y-4">
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="admin@ssn.edu.in"
            className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
          />
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password"
            className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
          />
          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-full bg-indigo-600 py-3 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
          >
            {submitting ? "Signing in..." : "Sign in"}
          </button>
        </form>
      </div>
    </div>
  );
}
