"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { ApiClientError } from "@ssnsnuc/api-client";
import { api } from "@/lib/api";

const registerSchema = z.object({
  full_name: z.string().min(2, "Full name is required"),
  email: z.string().email("Valid email required"),
  password: z.string().min(8, "Password must be at least 8 characters"),
  institution: z.enum(["SSN", "SNUC", "EXTERNAL"]),
  phone: z.string().optional(),
  department: z.string().optional(),
  year_of_study: z.string().optional(),
  roll_number: z.string().optional(),
});

type RegisterForm = z.infer<typeof registerSchema>;

export default function RegisterPage() {
  const router = useRouter();
  const [step, setStep] = useState<"FORM" | "OTP">("FORM");
  const [registeredEmail, setRegisteredEmail] = useState("");
  const [otp, setOtp] = useState("");
  const [cooldown, setCooldown] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [cooldown]);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterForm>({
    resolver: zodResolver(registerSchema),
    defaultValues: { institution: "SSN" },
  });

  const onRegister = async (values: RegisterForm) => {
    setError(null);
    setInfo(null);
    try {
      await api.post("/api/v1/auth/register", values);
      setRegisteredEmail(values.email);
      setStep("OTP");
      setCooldown(60);
      setInfo("We sent a 6-digit verification code to your email.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Registration failed.");
    }
  };

  const onVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.post("/api/v1/auth/verify-otp", { email: registeredEmail, otp });
      router.push("/login");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Invalid OTP.");
    }
  };

  const onResendOtp = async () => {
    if (cooldown > 0) return;
    setError(null);
    try {
      await api.post("/api/v1/auth/resend-otp", { email: registeredEmail, purpose: "EMAIL_VERIFICATION" });
      setCooldown(60);
      setInfo("A fresh 6-digit OTP has been sent.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not resend OTP right now.");
    }
  };

  return (
    <div className="mx-auto max-w-lg py-8">
      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm sm:p-8">
        <div className="inline-flex rounded-full bg-[#f3effd] px-3 py-1 text-[11px] font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
          Student Onboarding
        </div>
        <h1 className="mt-3 text-2xl font-black tracking-tight">
          {step === "FORM" ? "Create your student pass account" : "Verify your email"}
        </h1>
        <p className="mt-1 text-sm text-[var(--text-secondary)]">
          {step === "FORM"
            ? "Use your @ssn.edu.in or @snuchennai.edu.in email for campus events."
            : `Enter the 6-digit OTP sent to ${registeredEmail}`}
        </p>

        {error && (
          <div className="mt-4 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-600 dark:text-red-400">
            {error}
          </div>
        )}
        {info && (
          <div className="mt-4 rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-400">
            {info}
          </div>
        )}

        {step === "FORM" ? (
          <form onSubmit={handleSubmit(onRegister)} className="mt-6 space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">Full Name</label>
                <input
                  {...register("full_name")}
                  className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[#6b3df0]"
                />
                {errors.full_name && <p className="mt-1 text-xs text-red-500">{errors.full_name.message}</p>}
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">Institution</label>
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

            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">Email</label>
              <input
                type="email"
                {...register("email")}
                className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[#6b3df0]"
              />
              {errors.email && <p className="mt-1 text-xs text-red-500">{errors.email.message}</p>}
            </div>

            <div>
              <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">Password</label>
              <input
                type="password"
                {...register("password")}
                className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[#6b3df0]"
              />
              {errors.password && <p className="mt-1 text-xs text-red-500">{errors.password.message}</p>}
            </div>

            <div className="grid gap-4 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">Department</label>
                <input
                  {...register("department")}
                  placeholder="CSE"
                  className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[#6b3df0]"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">Year</label>
                <input
                  {...register("year_of_study")}
                  placeholder="3"
                  className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[#6b3df0]"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase text-[var(--text-secondary)]">Roll No.</label>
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
              {isSubmitting ? "Creating account..." : "Create Account"}
            </button>
          </form>
        ) : (
          <form onSubmit={onVerifyOtp} className="mt-6 space-y-4">
            <input
              value={otp}
              onChange={(e) => setOtp(e.target.value)}
              maxLength={6}
              placeholder="6-digit OTP"
              className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-4 py-3 text-center text-xl font-bold tracking-[0.4em] outline-none focus:border-[#6b3df0]"
            />
            <button
              type="submit"
              className="w-full rounded-full bg-[#6b3df0] py-3 text-sm font-bold text-white transition hover:bg-[#5a2ee0]"
            >
              Verify &amp; Continue
            </button>
            <button
              type="button"
              onClick={onResendOtp}
              disabled={cooldown > 0}
              className="w-full text-center text-xs font-semibold text-[#6b3df0] disabled:text-[var(--text-secondary)]"
            >
              {cooldown > 0 ? `Resend OTP available in ${cooldown}s` : "Resend verification OTP"}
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
