"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Building2,
  CalendarDays,
  CreditCard,
  ExternalLink,
  FileSpreadsheet,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  QrCode,
  Shield,
  Sparkles,
  Sun,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { useAdminAuth, useAdminTheme } from "@/components/providers";

const STUDENT_WEB_URL = process.env.NEXT_PUBLIC_STUDENT_WEB_URL || "http://localhost:3000";

const LINKS = [
  { href: "/", label: "Overview", icon: LayoutDashboard, perm: null },
  { href: "/organizations", label: "Clubs & Orgs", icon: Building2, perm: "org:manage" },
  { href: "/events", label: "Events & Approvals", icon: CalendarDays, perm: "event:create" },
  { href: "/members", label: "Club Members", icon: UserPlus, perm: "member:manage" },
  { href: "/operations", label: "Event Operations", icon: Activity, perm: "checkin:stats" },
  { href: "/scanner", label: "QR Scanner", icon: QrCode, perm: "ticket:checkin" },
  { href: "/festivals", label: "Instincts & Festivals", icon: Sparkles, perm: "festival:manage" },
  { href: "/finance", label: "Finance & CSV", icon: FileSpreadsheet, perm: "payment:view_queue" },
  { href: "/merchant", label: "Central Merchant", icon: CreditCard, perm: "merchant:configure" },
  { href: "/users", label: "Users & Roles", icon: Users, perm: "user:manage" },
];

export function AdminShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, isLoading, logout } = useAdminAuth();
  const { theme, toggleTheme } = useAdminTheme();
  const [mobileOpen, setMobileOpen] = useState(false);

  if (pathname === "/login") {
    return <>{children}</>;
  }

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-[var(--text-secondary)]">
        Loading portal...
      </div>
    );
  }

  if (!user) {
    return (
      <div className="flex min-h-screen items-center justify-center p-4 sm:p-6">
        <div className="w-full max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 text-center shadow-sm sm:p-8">
          <Shield className="mx-auto h-10 w-10 text-[#6b3df0]" />
          <h1 className="mt-4 text-xl font-black">SSN Lakshya Operations Portal</h1>
          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            Sign in with your Club Member, Club Admin, or Super Admin account.
          </p>
          <Link
            href="/login"
            className="mt-5 inline-block rounded-full bg-[#6b3df0] px-6 py-2.5 text-sm font-bold text-white"
          >
            Sign in to Portal
          </Link>
        </div>
      </div>
    );
  }

  const perms = new Set(user.permissions);
  const visibleLinks = LINKS.filter((l) => !l.perm || perms.has(l.perm));

  return (
    <div className="flex min-h-screen bg-[var(--bg)]">
      {/* Desktop & Large Laptop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-[var(--border)] bg-[var(--surface)] lg:flex">
        <div className="flex items-center justify-between border-b border-[var(--border)] p-5">
          <div>
            <div className="text-[11px] font-black tracking-widest text-[#6b3df0]">SSN LAKSHYA</div>
            <div className="text-base font-black tracking-tight">Operations Portal</div>
          </div>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle theme"
            className="flex h-8 w-8 items-center justify-center rounded-full border border-[var(--border)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>
        <nav className="flex-1 space-y-1 p-3">
          {visibleLinks.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || (item.href !== "/" && pathname.startsWith(item.href));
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
                <Icon className="h-4 w-4" />
                {item.label}
              </Link>
            );
          })}
        </nav>
        <div className="border-t border-[var(--border)] p-4">
          <div className="truncate text-xs font-bold">{user.profile?.full_name || user.email}</div>
          <div className="truncate text-[11px] font-medium text-[var(--text-secondary)]">
            {user.roles.map((r) => r.role_name).join(", ")}
          </div>
          <a
            href={STUDENT_WEB_URL}
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-full border border-[#6b3df0]/30 bg-[#f3effd] py-2 text-xs font-bold text-[#6b3df0] hover:bg-[#e8e0fc] dark:bg-[#20193a] dark:text-[#b49eff]"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            Student Experience
          </a>
          <button
            type="button"
            onClick={logout}
            className="mt-2 flex w-full items-center justify-center gap-2 rounded-full border border-[var(--border)] py-2 text-xs font-bold text-red-500 hover:bg-red-500/10"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-[var(--border)] bg-[var(--surface)]/95 px-4 backdrop-blur-md lg:hidden">
          <div className="min-w-0">
            <div className="text-[10px] font-black tracking-wider text-[#6b3df0]">SSN LAKSHYA</div>
            <div className="truncate text-sm font-black">Operations Portal</div>
          </div>
          <div className="flex items-center gap-2">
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
            {visibleLinks.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href || (item.href !== "/" && pathname.startsWith(item.href));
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
              <div className="truncate text-xs font-bold">{user.profile?.full_name || user.email}</div>
              <div className="truncate text-[11px] text-[var(--text-secondary)]">
                {user.roles.map((r) => r.role_name).join(", ")}
              </div>
              <a
                href={STUDENT_WEB_URL}
                className="mt-2.5 flex min-h-[40px] w-full items-center justify-center gap-2 rounded-full border border-[#6b3df0]/30 bg-[#f3effd] py-2 text-xs font-bold text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]"
              >
                <ExternalLink className="h-3.5 w-3.5" />
                Student Experience
              </a>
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
