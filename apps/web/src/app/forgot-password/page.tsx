"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ApiClientError } from "@ssnsnuc/api-client";
import { api } from "@/lib/api";

export default function ForgotPasswordPage() {
  const router = useRouter();
  const [step, setStep] = useState<"REQUEST" | "RESET">("REQUEST");
  const [email, setEmail] = useState("");
  const [otp, setOtp] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [cooldown, setCooldown] = useState(0);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [cooldown]);

  const requestReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const resp = await api.post<{ message: string }>("/api/v1/auth/forgot-password", { email });
      setMsg(resp.message);
      setStep("RESET");
      setCooldown(60);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not send password reset code.");
    }
  };

  const confirmReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.post("/api/v1/auth/reset-password", {
        email,
        otp,
        new_password: newPassword,
      });
      router.push("/login");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Password reset failed.");
    }
  };

  return (
    <div className="mx-auto max-w-md py-10">
      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm sm:p-8">
        <h1 className="text-2xl font-black tracking-tight">Reset your password</h1>
        <p className="mt-1 text-sm text-[var(--text-secondary)]">
          We will send a 6-digit security OTP to your registered email.
        </p>

        {error && (
          <div className="mt-4 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-600 dark:text-red-400">
            {error}
          </div>
        )}
        {msg && (
          <div className="mt-4 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-400">
            {msg}
          </div>
        )}

        {step === "REQUEST" ? (
          <form onSubmit={requestReset} className="mt-6 space-y-4">
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@ssn.edu.in"
              className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[#6b3df0]"
            />
            <button
              type="submit"
              className="w-full rounded-full bg-[#6b3df0] py-3 text-sm font-bold text-white hover:bg-[#5a2ee0]"
            >
              Send Reset OTP
            </button>
          </form>
        ) : (
          <form onSubmit={confirmReset} className="mt-6 space-y-4">
            <input
              required
              maxLength={6}
              value={otp}
              onChange={(e) => setOtp(e.target.value)}
              placeholder="6-digit OTP"
              className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-center text-lg font-bold tracking-[0.35em]"
            />
            <input
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              placeholder="New password (min 8 characters)"
              className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm"
            />
            <button
              type="submit"
              className="w-full rounded-full bg-[#6b3df0] py-3 text-sm font-bold text-white hover:bg-[#5a2ee0]"
            >
              Update Password
            </button>
            <button
              type="button"
              disabled={cooldown > 0}
              onClick={requestReset}
              className="w-full text-center text-xs font-semibold text-[#6b3df0] disabled:text-[var(--text-secondary)]"
            >
              {cooldown > 0 ? `Resend code in ${cooldown}s` : "Resend OTP"}
            </button>
          </form>
        )}

        <p className="mt-6 text-center text-sm text-[var(--text-secondary)]">
          Remembered your password?{" "}
          <Link href="/login" className="font-bold text-[#6b3df0] hover:underline">
            Back to login
          </Link>
        </p>
      </div>
    </div>
  );
}
