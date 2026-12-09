"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { ShieldAlert } from "lucide-react";
import { ApiClientError } from "@ssnsnuc/api-client";
import type { User } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";

interface GoogleCallbackResponse {
  status: "AUTHENTICATED" | "LINK_REQUIRED";
  access_token?: string;
  refresh_token?: string;
  user?: User;
  link_token?: string;
  email?: string;
  message?: string;
}

function CallbackInner() {
  const router = useRouter();
  const params = useSearchParams();
  const { loginWithTokens } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [linkRequired, setLinkRequired] = useState<{ link_token: string; email: string; message: string } | null>(null);
  const [password, setPassword] = useState("");
  const [linking, setLinking] = useState(false);

  const code = params.get("code");
  const state = params.get("state");

  useEffect(() => {
    if (!code || !state) {
      setError("Missing OAuth code or state parameters.");
      return;
    }
    let active = true;
    (async () => {
      try {
        const res = await api.get<GoogleCallbackResponse>(
          `/api/v1/auth/google/callback?code=${encodeURIComponent(code)}&state=${encodeURIComponent(state)}&device_info=student-web`
        );
        if (!active) return;
        if (res.status === "AUTHENTICATED" && res.access_token && res.refresh_token && res.user) {
          loginWithTokens(res.access_token, res.refresh_token, res.user);
          router.replace("/");
        } else if (res.status === "LINK_REQUIRED" && res.link_token) {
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
  }, [code, state, loginWithTokens, router]);

  const handleLinkConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!linkRequired) return;
    setLinking(true);
    setError(null);
    try {
      const res = await api.post<GoogleCallbackResponse>("/api/v1/auth/google/link", {
        link_token: linkRequired.link_token,
        password,
        device_info: "student-web",
      });
      if (res.access_token && res.refresh_token && res.user) {
        loginWithTokens(res.access_token, res.refresh_token, res.user);
        router.replace("/");
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Password verification failed.");
    } finally {
      setLinking(false);
    }
  };

  return (
    <div className="mx-auto max-w-md py-12">
      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm sm:p-8">
        {linkRequired ? (
          <form onSubmit={handleLinkConfirm} className="space-y-4">
            <ShieldAlert className="h-9 w-9 text-[#6b3df0]" />
            <h1 className="text-xl font-black">Confirm existing account</h1>
            <p className="text-sm text-[var(--text-secondary)]">
              {linkRequired.message} ({linkRequired.email})
            </p>
            {error && (
              <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-500">
                {error}
              </div>
            )}
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter current account password"
              className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
            />
            <button
              type="submit"
              disabled={linking}
              className="w-full rounded-full bg-[#6b3df0] py-3 text-sm font-bold text-white"
            >
              {linking ? "Verifying..." : "Link Google & Sign In"}
            </button>
          </form>
        ) : error ? (
          <div className="space-y-4 text-center">
            <h1 className="text-lg font-bold text-red-500">Google Sign-In Issue</h1>
            <p className="text-sm text-[var(--text-secondary)]">{error}</p>
            <Link href="/login" className="inline-block rounded-full bg-[#6b3df0] px-6 py-2.5 text-sm font-bold text-white">
              Return to Login
            </Link>
          </div>
        ) : (
          <div className="py-6 text-center text-sm text-[var(--text-secondary)]">
            Completing Google Sign-In...
          </div>
        )}
      </div>
    </div>
  );
}

export default function GoogleCallbackPage() {
  return (
    <Suspense fallback={<div className="p-8 text-center text-sm">Loading...</div>}>
      <CallbackInner />
    </Suspense>
  );
}
