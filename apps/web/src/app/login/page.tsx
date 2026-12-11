"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Eye, EyeOff } from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { ApiClientError } from "@ssnsnuc/api-client";
import type { AuthProvidersConfig, TokenPairResponse, User } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";
import { useAuth } from "@/components/providers";

const loginSchema = z.object({
  identifier: z.string().min(1, "Enter your email or username"),
  password: z.string().min(1, "Password is required"),
});

type LoginForm = z.infer<typeof loginSchema>;

function resolveSafeDestination(user: User, rawRedirect: string | null): string {
  if (user.must_change_password) {
    return "/change-password";
  }
  if (rawRedirect && rawRedirect.startsWith("/") && !rawRedirect.startsWith("//") && !rawRedirect.includes("\\")) {
    if (rawRedirect.startsWith("/super-admin") && !user.workspaces?.super_admin) {
      return user.workspaces?.default_route || "/";
    }
    if (rawRedirect.startsWith("/admin") && !user.workspaces?.admin) {
      return user.workspaces?.default_route || "/";
    }
    if (rawRedirect.startsWith("/operations") && !user.workspaces?.operations) {
      return user.workspaces?.default_route || "/";
    }
    return rawRedirect;
  }
  return user.workspaces?.default_route || "/";
}

const PORTAL_META: Record<
  string,
  { badge: string; title: string; subtitle: string; placeholder: string }
> = {
  student: {
    badge: "Student Login",
    title: "Student Login",
    subtitle: "Sign in to discover campus events, book passes, and view your digital QR tickets.",
    placeholder: "student@gmail.com or username",
  },
  admin: {
    badge: "Admin Login",
    title: "Admin Login",
    subtitle: "Sign in with your Club Admin or Club Member credentials to manage events and check-ins.",
    placeholder: "club-admin-username or email",
  },
  "super-admin": {
    badge: "Super Admin Login",
    title: "Super Admin Login",
    subtitle: "Sign in with your Super Admin credentials for platform governance and UPI verification.",
    placeholder: "super-admin-username or email",
  },
};

function LoginInner() {
  const router = useRouter();
  const params = useSearchParams();
  const { setAuthenticatedUser } = useAuth();
  const [serverError, setServerError] = useState<string | null>(null);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [showPassword, setShowPassword] = useState(false);

  const { data: providers } = useQuery<AuthProvidersConfig>({
    queryKey: ["auth-providers"],
    queryFn: () => api.get<AuthProvidersConfig>("/api/v1/auth/providers"),
    staleTime: 300_000,
  });
  const googleEnabled = Boolean(providers?.google_oauth_enabled);

  const redirectParam = params.get("redirect");
  const portalKey = params.get("portal") || "";
  const portalMeta = PORTAL_META[portalKey] ?? {
    badge: "SSN SNUC Tickets",
    title: "Sign in to your account",
    subtitle: "One unified login for Students, Club Members, Club Heads, and Super Admins.",
    placeholder: "student@gmail.com or club-username",
  };

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({ resolver: zodResolver(loginSchema) });

  const onSubmit = async (values: LoginForm) => {
    setServerError(null);
    try {
      const resp = await api.post<TokenPairResponse>("/api/v1/auth/login", {
        identifier: values.identifier.trim(),
        password: values.password,
        device_info: "web",
      });
      setAuthenticatedUser(resp.user);
      router.push(resolveSafeDestination(resp.user, redirectParam));
    } catch (err) {
      if (err instanceof ApiClientError) {
        setServerError(err.message);
      } else {
        setServerError("Unable to reach server. Please try again.");
      }
    }
  };

  const handleGoogleSignIn = async () => {
    setServerError(null);
    setGoogleLoading(true);
    try {
      const data = await api.get<{ authorization_url: string }>("/api/v1/auth/google");
      window.location.href = data.authorization_url;
    } catch (err) {
      setGoogleLoading(false);
      setServerError(
        err instanceof ApiClientError ? err.message : "Google Sign-In is not configured on this server."
      );
    }
  };

  return (
    <div className="mx-auto max-w-md py-10">
      <div className="rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 shadow-sm sm:p-8">
        <div className="inline-flex rounded-full bg-[#f3effd] px-3 py-1 text-[11px] font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]">
          {portalMeta.badge}
        </div>
        <h1 className="mt-3 text-2xl font-black tracking-tight">{portalMeta.title}</h1>
        <p className="mt-1 text-sm text-[var(--text-secondary)]">
          {portalMeta.subtitle}
        </p>

        {serverError && (
          <div className="mt-4 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-600 dark:text-red-400">
            {serverError}
          </div>
        )}

        {googleEnabled && (
          <>
            <button
              type="button"
              onClick={handleGoogleSignIn}
              disabled={googleLoading}
              className="ui-btn mt-5 flex min-h-[44px] w-full items-center justify-center gap-2.5 rounded-full border border-[var(--border)] bg-[var(--bg)] py-2.5 text-sm font-bold text-[var(--text-primary)] hover:border-[var(--accent)] disabled:opacity-60"
            >
              <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
                <path
                  fill="#4285F4"
                  d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"
                />
                <path
                  fill="#34A853"
                  d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24Z"
                />
                <path
                  fill="#FBBC05"
                  d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14Z"
                />
                <path
                  fill="#EA4335"
                  d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96Z"
                />
              </svg>
              {googleLoading ? "Connecting to Google..." : "Continue with Google"}
            </button>

            <div className="my-5 flex items-center gap-3">
              <div className="h-px flex-1 bg-[var(--border)]" />
              <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                or with credentials
              </span>
              <div className="h-px flex-1 bg-[var(--border)]" />
            </div>
          </>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="mt-5 space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              Email or Username
            </label>
            <input
              type="text"
              autoComplete="username"
              {...register("identifier")}
              placeholder={portalMeta.placeholder}
              className="min-h-[44px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3.5 py-2.5 text-sm outline-none focus:border-[var(--accent)]"
            />
            {errors.identifier && <p className="mt-1 text-xs text-red-500">{errors.identifier.message}</p>}
          </div>

          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label className="block text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                Password
              </label>
              <Link href="/forgot-password" className="text-xs font-semibold text-[var(--accent)] hover:underline">
                Forgot password?
              </Link>
            </div>
            <div className="relative">
              <input
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                {...register("password")}
                placeholder="••••••••"
                className="min-h-[44px] w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] py-2.5 pl-3.5 pr-11 text-sm outline-none focus:border-[var(--accent)]"
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                className="absolute right-2 top-1/2 flex h-8 w-8 -translate-y-1/2 items-center justify-center rounded-lg text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            {errors.password && <p className="mt-1 text-xs text-red-500">{errors.password.message}</p>}
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="ui-btn min-h-[46px] w-full rounded-full bg-[var(--accent)] py-3 text-sm font-bold text-white shadow-sm hover:bg-[var(--accent-hover)] disabled:opacity-60"
          >
            {isSubmitting ? "Signing in..." : "Sign in"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-[var(--text-secondary)]">
          New student?{" "}
          <Link href="/register" className="font-bold text-[#6b3df0] hover:underline">
            Register with Gmail OTP
          </Link>
        </p>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="mx-auto max-w-md py-12 text-center text-sm">Loading...</div>}>
      <LoginInner />
    </Suspense>
  );
}
