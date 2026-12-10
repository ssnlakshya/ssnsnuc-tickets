"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { ShieldAlert } from "lucide-react";
import { ApiClientError } from "@ssnsnuc/api-client";
import type { TokenPairResponse } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";

interface GoogleCallbackResponse {
  status: "LOGGED_IN" | "LINK_VERIFICATION_REQUIRED";
  tokens?: TokenPairResponse;
  link_token?: string;
  email?: string;
  message?: string;
}

function CallbackInner() {
  const router = useRouter();
  const params = useSearchParams();
  const { setAuthenticatedUser } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [linkRequired, setLinkRequired] = useState<{ link_token: string; email: string; message: string } | null>(null);
  const [password, setPassword] = useState("");
  const [linking, setLinking] = useState(false);

  const code = params.get("code");
  const state = params.get("state");
  const missingParamsError = !code || !state ? "Missing OAuth code or state parameters." : null;
  const displayError = error || missingParamsError;

  useEffect(() => {
    if (!code || !state) {
      return;
    }
    let active = true;
    (async () => {
      try {
        const res = await api.get<GoogleCallbackResponse>(
          `/api/v1/auth/google/callback?code=${encodeURIComponent(code)}&state=${encodeURIComponent(state)}&device_info=web`
        );
        if (!active) return;
        if (res.status === "LOGGED_IN" && res.tokens?.user) {
          setAuthenticatedUser(res.tokens.user);
          router.replace(res.tokens.user.workspaces?.default_route || "/");
        } else if (res.status === "LINK_VERIFICATION_REQUIRED" && res.link_token) {
          setLinkRequired({
            link_token: res.link_token,
            email: res.email || "",
            message: res.message || "Confirm your existing password to link Google Sign-In.",
          });
        }
      } catch (err) {
        if (!active) return;
        setError(err instanceof ApiClientError ? err.message : "Google authentication failed.");
      }
    })();
    return () => {
      active = false;
    };
  }, [code, state, setAuthenticatedUser, router]);

  const handleLinkConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!linkRequired) return;
    setLinking(true);
    setError(null);
    try {
      const res = await api.post<GoogleCallbackResponse>("/api/v1/auth/google/link", {
        link_token: linkRequired.link_token,
        password,
        device_info: "web",
      });
      if (res.tokens?.user) {
        setAuthenticatedUser(res.tokens.user);
        router.replace(res.tokens.user.workspaces?.default_route || "/");
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Password confirmation failed.");
    } finally {
      setLinking(false);
    }
  };

  if (linkRequired) {
    return (
      <div className="mx-auto max-w-md py-12">
        <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-7 shadow-sm">
          <ShieldAlert className="h-8 w-8 text-[#6b3df0]" />
          <h1 className="mt-3 text-xl font-black">Confirm password to link Google Sign-In</h1>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            {linkRequired.message} ({linkRequired.email})
          </p>
          {error && <div className="mt-3 rounded-xl bg-red-500/10 p-3 text-xs text-red-500">{error}</div>}
          <form onSubmit={handleLinkConfirm} className="mt-5 space-y-4">
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Existing account password"
              className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
            />
            <button
              type="submit"
              disabled={linking}
              className="w-full rounded-full bg-[#6b3df0] py-2.5 text-sm font-bold text-white"
            >
              {linking ? "Verifying..." : "Link & Continue"}
            </button>
          </form>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-md py-16 text-center">
      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-8 shadow-sm">
        {displayError ? (
          <>
            <h1 className="text-lg font-black text-red-500">Google Sign-In Error</h1>
            <p className="mt-2 text-sm text-[var(--text-secondary)]">{displayError}</p>
            <Link href="/login" className="mt-5 inline-block rounded-full bg-[#6b3df0] px-6 py-2.5 text-xs font-bold text-white">
              Back to Login
            </Link>
          </>
        ) : (
          <div className="text-sm font-semibold text-[var(--text-secondary)]">
            Completing Google Sign-In securely...
          </div>
        )}
      </div>
    </div>
  );
}

export default function GoogleCallbackPage() {
  return (
    <Suspense fallback={<div className="py-16 text-center text-sm">Loading...</div>}>
      <CallbackInner />
    </Suspense>
  );
}
