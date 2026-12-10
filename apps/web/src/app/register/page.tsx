"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeft, CheckCircle2, Eye, EyeOff, Mail } from "lucide-react";
import { ApiClientError } from "@ssnsnuc/api-client";
import type { AuthProvidersConfig, RegistrationAuthorizationResponse, TokenPairResponse } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";

const profileSchema = z
  .object({
    full_name: z.string().min(2, "Full name is required"),
    password: z.string().min(8, "Password must be at least 8 characters"),
    confirm_password: z.string().min(8, "Confirm your password"),
    institution: z.enum(["SSN", "SNUC", "EXTERNAL"]),
    department: z.string().optional(),
    year_of_study: z.string().optional(),
    roll_number: z.string().optional(),
    phone: z.string().optional(),
  })
  .refine((v) => v.password === v.confirm_password, {
    message: "Passwords do not match",
    path: ["confirm_password"],
  });

type ProfileForm = z.infer<typeof profileSchema>;

function maskEmail(raw: string): string {
  const [local, domain] = raw.split("@");
  if (!local || !domain) return raw;
  const visible = local.slice(0, Math.min(2, local.length));
  return `${visible}${"*".repeat(Math.max(2, local.length - visible.length))}@${domain}`;
}

function RegisterInner() {
  const router = useRouter();
  const params = useSearchParams();
  const { setAuthenticatedUser } = useAuth();

  const inviteToken = params.get("invite") || "";
  const prefillEmail = params.get("email") || "";

  const [step, setStep] = useState<"EMAIL" | "OTP" | "PROFILE">("EMAIL");
  const [email, setEmail] = useState(prefillEmail);
  const [otpDigits, setOtpDigits] = useState<string[]>(["", "", "", "", "", ""]);
  const [registrationToken, setRegistrationToken] = useState("");
  const [cooldown, setCooldown] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const { data: providers } = useQuery<AuthProvidersConfig>({
    queryKey: ["auth-providers"],
    queryFn: () => api.get<AuthProvidersConfig>("/api/v1/auth/providers"),
    staleTime: 300_000,
  });
  const googleEnabled = Boolean(providers?.google_oauth_enabled);

  const otpInputRefs = useRef<Array<HTMLInputElement | null>>([]);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [cooldown]);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ProfileForm>({
    resolver: zodResolver(profileSchema),
    defaultValues: { institution: "SSN" },
  });

  const handleRequestOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfo(null);
    const trimmed = email.trim().toLowerCase();
    if (!trimmed || !trimmed.includes("@")) {
      setError("Please enter a valid Gmail address.");
      return;
    }
    setSubmitting(true);
    try {
      await api.post("/api/v1/auth/register/request-otp", { email: trimmed });
      setEmail(trimmed);
      setOtpDigits(["", "", "", "", "", ""]);
      setStep("OTP");
      setCooldown(60);
      setInfo("We sent a 6-digit verification code to your email.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not send verification code.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleOtpDigitChange = (idx: number, raw: string) => {
    const clean = raw.replace(/\D/g, "");
    if (!clean) {
      const next = [...otpDigits];
      next[idx] = "";
      setOtpDigits(next);
      return;
    }
    if (clean.length > 1) {
      const chars = clean.slice(0, 6).split("");
      const next = ["", "", "", "", "", ""];
      chars.forEach((ch, i) => {
        next[i] = ch;
      });
      setOtpDigits(next);
      const focusIdx = Math.min(5, chars.length);
      otpInputRefs.current[focusIdx]?.focus();
      return;
    }
    const next = [...otpDigits];
    next[idx] = clean;
    setOtpDigits(next);
    if (idx < 5) {
      otpInputRefs.current[idx + 1]?.focus();
    }
  };

  const handleOtpKeyDown = (idx: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Backspace" && !otpDigits[idx] && idx > 0) {
      otpInputRefs.current[idx - 1]?.focus();
    }
  };

  const handleOtpPaste = (e: React.ClipboardEvent<HTMLInputElement>) => {
    const pasted = e.clipboardData.getData("text").replace(/\D/g, "").slice(0, 6);
    if (!pasted) return;
    e.preventDefault();
    const next = ["", "", "", "", "", ""];
    pasted.split("").forEach((ch, i) => {
      next[i] = ch;
    });
    setOtpDigits(next);
    otpInputRefs.current[Math.min(5, pasted.length - 1)]?.focus();
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    const otp = otpDigits.join("");
    if (otp.length !== 6) {
      setError("Enter all 6 digits of your verification code.");
      return;
    }
    setError(null);
    setInfo(null);
    setSubmitting(true);
    try {
      const res = await api.post<RegistrationAuthorizationResponse>("/api/v1/auth/register/verify-otp", {
        email,
        otp,
      });
      setRegistrationToken(res.registration_token);
      setStep("PROFILE");
      setInfo("Email verified! Complete your student profile to activate your account.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Verification failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleResendOtp = async () => {
    if (cooldown > 0) return;
    setError(null);
    setInfo(null);
    try {
      await api.post("/api/v1/auth/register/resend-otp", { email });
      setCooldown(60);
      setInfo("A fresh 6-digit verification code has been sent.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not resend verification code right now.");
    }
  };

  const handleCompleteProfile = async (values: ProfileForm) => {
    setError(null);
    try {
      const pair = await api.post<TokenPairResponse>("/api/v1/auth/register/complete", {
        registration_token: registrationToken,
        full_name: values.full_name,
        password: values.password,
        confirm_password: values.confirm_password,
        institution: values.institution,
        department: values.department || undefined,
        year_of_study: values.year_of_study || undefined,
        roll_number: values.roll_number || undefined,
        phone: values.phone || undefined,
        invite_token: inviteToken || undefined,
      });
      setAuthenticatedUser(pair.user);
      router.push(inviteToken ? "/operations" : "/");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not complete registration.");
    }
  };

  const handleGoogleSignIn = async () => {
    setError(null);
    setGoogleLoading(true);
    try {
      const data = await api.get<{ authorization_url: string }>("/api/v1/auth/google");
      window.location.href = data.authorization_url;
    } catch (err) {
      setGoogleLoading(false);
      setError(err instanceof ApiClientError ? err.message : "Google Sign-In is not configured.");
    }
  };

  return (
    <div className="mx-auto max-w-lg py-8">
      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm sm:p-8">
        <div className="flex items-center justify-between gap-2">
          <div className="inline-flex rounded-full bg-[#f3effd] px-3 py-1 text-[11px] font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
            SSN SNUC Tickets · Student Registration
          </div>
          <span className="text-[11px] font-bold text-[var(--text-secondary)]">
            Step {step === "EMAIL" ? 1 : step === "OTP" ? 2 : 3} of 3
          </span>
        </div>

        <h1 className="mt-3 text-2xl font-black tracking-tight">
          {step === "EMAIL"
            ? "Create your account"
            : step === "OTP"
              ? "Verify your Gmail"
              : "Complete your student profile"}
        </h1>
        <p className="mt-1 text-sm text-[var(--text-secondary)]">
          {step === "EMAIL"
            ? "Enter your Gmail address. We will send a 6-digit OTP before creating your account."
            : step === "OTP"
              ? `Enter the 6-digit verification code sent to ${maskEmail(email)}`
              : `Email verified (${email}). Set your password and campus details.`}
        </p>

        {error && (
          <div className="mt-4 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-600 dark:text-red-400">
            {error}
          </div>
        )}
        {info && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-400">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{info}</span>
          </div>
        )}

        {step === "EMAIL" && (
          <div className="mt-6 space-y-5">
            <form onSubmit={handleRequestOtp} className="space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase text-[var(--text-secondary)]">
                  Gmail Address
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-[var(--text-secondary)]" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="yourname@gmail.com"
                    className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] py-2.5 pl-10 pr-3.5 text-sm outline-none focus:border-[#6b3df0]"
                  />
                </div>
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded-full bg-[#6b3df0] py-3 text-sm font-bold text-white transition hover:bg-[#5a2ee0] disabled:opacity-60"
              >
                {submitting ? "Sending Verification Code..." : "Send Verification Code"}
              </button>
            </form>

            {googleEnabled && (
              <>
                <div className="flex items-center gap-3">
                  <div className="h-px flex-1 bg-[var(--border)]" />
                  <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                    or
                  </span>
                  <div className="h-px flex-1 bg-[var(--border)]" />
                </div>

                <button
                  type="button"
                  onClick={handleGoogleSignIn}
                  disabled={googleLoading}
                  className="ui-btn flex min-h-[44px] w-full items-center justify-center gap-2.5 rounded-full border border-[var(--border)] bg-[var(--bg)] py-2.5 text-sm font-bold text-[var(--text-primary)] hover:border-[var(--accent)] disabled:opacity-60"
                >
                  {googleLoading ? "Connecting to Google..." : "Continue with Google"}
                </button>
              </>
            )}
          </div>
        )}

        {step === "OTP" && (
          <form onSubmit={handleVerifyOtp} className="mt-6 space-y-5">
            <div>
              <label className="mb-2 block text-xs font-semibold uppercase text-[var(--text-secondary)]">
                6-Digit Verification Code
              </label>
              <div className="grid grid-cols-6 gap-2 sm:gap-3">
                {otpDigits.map((digit, idx) => (
                  <input
                    key={idx}
                    ref={(el) => {
                      otpInputRefs.current[idx] = el;
                    }}
                    type="text"
                    inputMode="numeric"
                    autoComplete={idx === 0 ? "one-time-code" : "off"}
                    maxLength={6}
                    value={digit}
                    aria-label={`Verification code digit ${idx + 1} of 6`}
                    onChange={(e) => handleOtpDigitChange(idx, e.target.value)}
                    onKeyDown={(e) => handleOtpKeyDown(idx, e)}
                    onPaste={handleOtpPaste}
                    className="h-12 w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] text-center text-xl font-black outline-none focus:border-[#6b3df0] focus:ring-2 focus:ring-[#6b3df0]/20"
                  />
                ))}
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-full bg-[#6b3df0] py-3 text-sm font-bold text-white transition hover:bg-[#5a2ee0] disabled:opacity-60"
            >
              {submitting ? "Verifying Code..." : "Verify Email & Continue"}
            </button>

            <div className="flex items-center justify-between text-xs">
              <button
                type="button"
                onClick={() => {
                  setStep("EMAIL");
                  setError(null);
                  setInfo(null);
                }}
                className="inline-flex items-center gap-1 font-semibold text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              >
                <ArrowLeft className="h-3.5 w-3.5" /> Change email
              </button>

              <button
                type="button"
                onClick={handleResendOtp}
                disabled={cooldown > 0}
                className="font-semibold text-[#6b3df0] disabled:text-[var(--text-secondary)]"
              >
                {cooldown > 0 ? `Resend OTP in ${cooldown}s` : "Resend OTP"}
              </button>
            </div>
          </form>
        )}

        {step === "PROFILE" && (
          <form onSubmit={handleSubmit(handleCompleteProfile)} className="mt-6 space-y-4">
            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">
                Verified Gmail
              </label>
              <input
                type="email"
                readOnly
                value={email}
                className="w-full rounded-xl border border-[var(--border)] bg-[var(--surface-elevated)] px-3.5 py-2.5 text-sm font-semibold text-[var(--text-secondary)]"
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">
                  Full Name
                </label>
                <input
                  {...register("full_name")}
                  placeholder="Aarav Krishnan"
                  className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[#6b3df0]"
                />
                {errors.full_name && <p className="mt-1 text-xs text-red-500">{errors.full_name.message}</p>}
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">
                  Institution
                </label>
                <select
                  {...register("institution")}
                  className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[#6b3df0]"
                >
                  <option value="SSN">SSN College of Engineering</option>
                  <option value="SNUC">Shiv Nadar University Chennai</option>
                  <option value="EXTERNAL">External Attendee</option>
                </select>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">
                  Password
                </label>
                <div className="relative">
                  <input
                    type={showPassword ? "text" : "password"}
                    {...register("password")}
                    className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] py-2.5 pl-3.5 pr-10 text-sm outline-none focus:border-[var(--accent)]"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute right-2 top-1/2 -translate-y-1/2 rounded p-1 text-[var(--text-secondary)]"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                {errors.password && <p className="mt-1 text-xs text-red-500">{errors.password.message}</p>}
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">
                  Confirm Password
                </label>
                <input
                  type={showPassword ? "text" : "password"}
                  {...register("confirm_password")}
                  className="min-h-[42px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[var(--accent)]"
                />
                {errors.confirm_password && (
                  <p className="mt-1 text-xs text-red-500">{errors.confirm_password.message}</p>
                )}
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">
                  Department
                </label>
                <input
                  {...register("department")}
                  placeholder="CSE"
                  className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[#6b3df0]"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">
                  Year
                </label>
                <input
                  {...register("year_of_study")}
                  placeholder="3"
                  className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[#6b3df0]"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">
                  Reg / Roll No.
                </label>
                <input
                  {...register("roll_number")}
                  className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[#6b3df0]"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full rounded-full bg-[#6b3df0] py-3 text-sm font-bold text-white transition hover:bg-[#5a2ee0] disabled:opacity-60"
            >
              {isSubmitting ? "Creating Student Account..." : "Complete Registration"}
            </button>
          </form>
        )}

        <p className="mt-6 text-center text-sm text-[var(--text-secondary)]">
          Already registered?{" "}
          <Link href="/login" className="font-bold text-[#6b3df0] hover:underline">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}

export default function RegisterPage() {
  return (
    <Suspense fallback={<div className="mx-auto max-w-lg py-12 text-center text-sm">Loading...</div>}>
      <RegisterInner />
    </Suspense>
  );
}
