"use client";

import { Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { CheckCircle2, UserCheck } from "lucide-react";
import { ApiClientError } from "@ssnsnuc/api-client";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";

function AcceptInvitationInner() {
  const params = useSearchParams();
  const { user, refreshUser } = useAuth();
  const [token, setToken] = useState(params.get("token") || "");
  const [result, setResult] = useState<{ organization_name?: string; role_name?: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onAccept = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = await api.post<{ organization_name?: string; role_name?: string }>(
        "/api/v1/organizations/invitations/accept",
        { token: token.trim() }
      );
      setResult(res);
      refreshUser();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Unable to accept invitation.");
    } finally {
      setSubmitting(false);
    }
  };

  if (!user) {
    return (
      <div className="mx-auto max-w-md py-10 text-center">
        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8">
          <UserCheck className="mx-auto h-10 w-10 text-[#6b3df0]" />
          <h1 className="mt-3 text-xl font-black">Sign in to accept club invitation</h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Authenticate with your student account matching the invitation email.
          </p>
          <Link href="/login" className="mt-5 inline-block rounded-full bg-[#6b3df0] px-6 py-2.5 text-sm font-bold text-white">
            Sign in
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-md py-10">
      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm sm:p-8">
        {result ? (
          <div className="space-y-4 text-center">
            <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-500" />
            <h1 className="text-xl font-black">Club Membership Activated</h1>
            <p className="text-sm text-[var(--text-secondary)]">
              You now hold Club Member permissions for {result.organization_name || "your club"}.
            </p>
            <Link href="/" className="inline-block rounded-full bg-[#6b3df0] px-6 py-2.5 text-sm font-bold text-white">
              Continue
            </Link>
          </div>
        ) : (
          <form onSubmit={onAccept} className="space-y-4">
            <h1 className="text-xl font-black">Accept Club Invitation</h1>
            <p className="text-sm text-[var(--text-secondary)]">
              Paste or verify your single-use club invitation token below.
            </p>
            {error && (
              <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-500">
                {error}
              </div>
            )}
            <input
              required
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Invitation token"
              className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 font-mono text-xs"
            />
            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-full bg-[#6b3df0] py-3 text-sm font-bold text-white"
            >
              {submitting ? "Activating..." : "Accept Membership"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}

export default function AcceptInvitationPage() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-sm">Loading...</div>}>
      <AcceptInvitationInner />
    </Suspense>
  );
}
