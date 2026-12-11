"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  ArrowLeft,
  Building2,
  CalendarDays,
  CreditCard,
  FileSpreadsheet,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  QrCode,
  ScrollText,
  Settings,
  Shield,
  Sparkles,
  Sun,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { useAuth, useTheme } from "@/components/providers";

export type WorkspaceMode = "super-admin" | "admin" | "operations";

interface NavLinkItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

const SUPER_ADMIN_LINKS: NavLinkItem[] = [
  { href: "/super-admin", label: "Overview", icon: LayoutDashboard },
  { href: "/super-admin/payments", label: "Payment Verification", icon: CreditCard },
  { href: "/super-admin/reconciliation", label: "CSV & Refunds", icon: FileSpreadsheet },
  { href: "/super-admin/clubs", label: "Clubs & Accounts", icon: Building2 },
  { href: "/super-admin/users", label: "Users & Roles", icon: Users },
  { href: "/super-admin/events", label: "Platform Events", icon: CalendarDays },
  { href: "/super-admin/merchant", label: "Central Merchant", icon: Shield },
  { href: "/super-admin/festivals", label: "Festivals", icon: Sparkles },
  { href: "/super-admin/audit-logs", label: "Audit Logs", icon: ScrollText },
  { href: "/super-admin/settings", label: "Settings", icon: Settings },
];

const ADMIN_LINKS: NavLinkItem[] = [
  { href: "/admin", label: "Club Overview", icon: LayoutDashboard },
  { href: "/admin/club", label: "Club Profile", icon: Building2 },
  { href: "/admin/events", label: "Club Events", icon: CalendarDays },
  { href: "/admin/members", label: "Club Members", icon: UserPlus },
  { href: "/admin/reports", label: "Attendance & Reports", icon: Activity },
  { href: "/operations", label: "QR Operations", icon: QrCode },
];

const OPERATIONS_LINKS: NavLinkItem[] = [
  { href: "/operations", label: "Assigned Events", icon: Activity },
  { href: "/operations/activity", label: "My Scan Activity", icon: History },
];

export function WorkspaceShell({
  mode,
  children,
}: {
  mode: WorkspaceMode;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const { user, isLoading, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [mobileOpen, setMobileOpen] = useState(false);

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-[var(--text-secondary)]">
        Loading workspace...
      </div>
    );
  }

  if (!user) {
    return (
      <div className="flex min-h-screen items-center justify-center p-4 sm:p-6">
        <div className="w-full max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 text-center shadow-sm sm:p-8">
          <Shield className="mx-auto h-10 w-10 text-[#6b3df0]" />
          <h1 className="mt-4 text-xl font-black">Sign in required</h1>
          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            Authenticate through the unified SSN SNUC Tickets login to access this workspace.
          </p>
          <Link
            href={`/login?redirect=${encodeURIComponent(pathname)}`}
            className="mt-5 inline-block rounded-full bg-[#6b3df0] px-6 py-2.5 text-sm font-bold text-white"
          >
            Sign in
          </Link>
        </div>
      </div>
    );
  }

  const authorized =
    mode === "super-admin"
      ? Boolean(user.workspaces?.super_admin)
      : mode === "admin"
        ? Boolean(user.workspaces?.admin)
        : Boolean(user.workspaces?.operations);

  if (!authorized) {
    return (
      <div className="flex min-h-screen items-center justify-center p-4 sm:p-6">
        <div className="w-full max-w-md rounded-3xl border border-red-500/30 bg-[var(--surface)] p-6 text-center shadow-sm sm:p-8">
          <Shield className="mx-auto h-10 w-10 text-red-500" />
          <h1 className="mt-4 text-xl font-black">Access Restricted</h1>
          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            Your account does not hold the required permissions for this workspace.
          </p>
          <Link
            href="/"
            className="mt-5 inline-block rounded-full bg-[#6b3df0] px-6 py-2.5 text-sm font-bold text-white"
          >
            Return to Student Experience
          </Link>
        </div>
      </div>
    );
  }

  const links =
    mode === "super-admin"
      ? SUPER_ADMIN_LINKS
      : mode === "admin"
        ? ADMIN_LINKS
        : OPERATIONS_LINKS;

  const badgeTitle =
    mode === "super-admin"
      ? "SUPER ADMIN"
      : mode === "admin"
        ? "CLUB ADMIN"
        : "CLUB OPERATIONS";

  const rootHref =
    mode === "super-admin"
      ? "/super-admin"
      : mode === "admin"
        ? "/admin"
        : "/operations";

  return (
    <div className="flex min-h-screen bg-[var(--bg)]">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 self-start flex-col border-r border-[var(--border)] bg-[var(--surface)] lg:flex">
        <div className="flex shrink-0 items-center justify-between border-b border-[var(--border)] p-5">
          <Link href={rootHref} className="min-w-0">
            <div className="text-[11px] font-black tracking-widest text-[#6b3df0]">{badgeTitle}</div>
            <div className="truncate text-base font-black tracking-tight">SSN SNUC Tickets</div>
          </Link>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle theme"
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto p-3">
          {links.map((item) => {
            const Icon = item.icon;
            const active =
              pathname === item.href ||
              (item.href !== rootHref && pathname.startsWith(`${item.href}/`));
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-semibold transition ${
                  active
                    ? "bg-[#6b3df0] text-white shadow-sm"
                    : "text-[var(--text-secondary)] hover:bg-[var(--surface-elevated)] hover:text-[var(--text-primary)]"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="shrink-0 border-t border-[var(--border)] p-4">
          <div className="truncate text-xs font-bold">{user.profile?.full_name || user.username || user.email}</div>
          <div className="truncate text-[11px] font-medium text-[var(--text-secondary)]">
            {Array.from(new Set(user.roles.map((r) => r.role_name))).join(", ")}
          </div>
          <Link
            href="/"
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-full border border-[#6b3df0]/30 bg-[#f3effd] py-2 text-xs font-bold text-[#6b3df0] hover:bg-[#e8e0fc] dark:bg-[#20193a] dark:text-[#b49eff]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Return to Student Experience
          </Link>
          <button
            type="button"
            onClick={() => void logout()}
            className="mt-2 flex w-full items-center justify-center gap-2 rounded-full border border-[var(--border)] py-2 text-xs font-bold text-red-500 hover:bg-red-500/10"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign out
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-[var(--border)] bg-[var(--surface)]/95 px-4 backdrop-blur-md lg:hidden">
          <div className="min-w-0">
            <div className="text-[10px] font-black tracking-wider text-[#6b3df0]">{badgeTitle}</div>
            <div className="truncate text-sm font-black">SSN SNUC Tickets</div>
          </div>
          <div className="flex items-center gap-2">
            <Link
              href="/"
              className="rounded-full border border-[var(--border)] px-3 py-1.5 text-[11px] font-bold text-[#6b3df0]"
            >
              Student View
            </Link>
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle theme"
              className="flex h-9 w-9 items-center justify-center rounded-full border border-[var(--border)]"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <button
              type="button"
              onClick={() => setMobileOpen(!mobileOpen)}
              aria-label="Toggle menu"
              className="flex h-10 w-10 items-center justify-center rounded-xl border border-[var(--border)]"
            >
              {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </header>

        {mobileOpen && (
          <nav className="space-y-1 border-b border-[var(--border)] bg-[var(--surface)] p-4 lg:hidden">
            {links.map((item) => {
              const Icon = item.icon;
              const active =
                pathname === item.href ||
                (item.href !== rootHref && pathname.startsWith(`${item.href}/`));
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className={`flex min-h-[44px] items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-semibold ${
                    active ? "bg-[#6b3df0] text-white" : "hover:bg-[var(--surface-elevated)]"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </Link>
              );
            })}
            <div className="mt-3 border-t border-[var(--border)] pt-3">
              <div className="truncate text-xs font-bold">{user.profile?.full_name || user.username || user.email}</div>
              <div className="truncate text-[11px] text-[var(--text-secondary)]">
                {Array.from(new Set(user.roles.map((r) => r.role_name))).join(", ")}
              </div>
              <Link
                href="/"
                onClick={() => setMobileOpen(false)}
                className="mt-2.5 flex min-h-[40px] w-full items-center justify-center gap-2 rounded-full border border-[#6b3df0]/30 bg-[#f3effd] py-2 text-xs font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Return to Student Experience
              </Link>
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false);
                  void logout();
                }}
                className="mt-2 flex min-h-[40px] w-full items-center justify-center gap-2 rounded-full border border-red-500/30 py-2 text-xs font-bold text-red-500 hover:bg-red-500/10"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign out
              </button>
            </div>
          </nav>
        )}

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
