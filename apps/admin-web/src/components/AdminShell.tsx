"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Building2,
  CalendarDays,
  CreditCard,
  FileSpreadsheet,
  LayoutDashboard,
  LogOut,
  Menu,
  Shield,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { useAdminAuth } from "@/components/providers";

const LINKS = [
  { href: "/", label: "Overview", icon: LayoutDashboard, perm: null },
  { href: "/organizations", label: "Clubs & Orgs", icon: Building2, perm: "org:manage" },
  { href: "/events", label: "Events & Approvals", icon: CalendarDays, perm: "event:create" },
  { href: "/festivals", label: "Instincts & Festivals", icon: Sparkles, perm: "festival:manage" },
  { href: "/finance", label: "Finance & CSV", icon: FileSpreadsheet, perm: "payment:view_queue" },
  { href: "/merchant", label: "Central Merchant", icon: CreditCard, perm: "merchant:configure" },
  { href: "/users", label: "Users & RBAC", icon: Users, perm: "user:manage" },
];

export function AdminShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, isLoading, logout } = useAdminAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  if (pathname === "/login") {
    return <>{children}</>;
  }

  if (isLoading) {
    return <div className="flex min-h-screen items-center justify-center text-sm text-[var(--text-secondary)]">Loading portal...</div>;
  }

  if (!user) {
    return (
      <div className="flex min-h-screen items-center justify-center p-4 sm:p-6">
        <div className="w-full max-w-md rounded-3xl border border-[var(--border)] bg-[var(--surface)] p-6 text-center sm:p-8">
          <Shield className="mx-auto h-10 w-10 text-indigo-500" />
          <h1 className="mt-4 text-xl font-bold">SSN Lakshya Admin Portal</h1>
          <p className="mt-2 text-sm text-[var(--text-secondary)]">
            Sign in with an authorized Club, Finance, Festival, or Super Admin account.
          </p>
          <Link href="/login" className="mt-5 inline-block rounded-full bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white">
            Sign in to Admin
          </Link>
        </div>
      </div>
    );
  }

  const perms = new Set(user.permissions);
  const visibleLinks = LINKS.filter((l) => !l.perm || perms.has(l.perm) || perms.has("event:approve"));

  return (
    <div className="flex min-h-screen bg-[var(--bg)]">
      {/* Desktop & Large Laptop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-[var(--border)] bg-[var(--surface)] lg:flex">
        <div className="border-b border-[var(--border)] p-5">
          <div className="text-sm font-black tracking-tight text-indigo-400">SSN LAKSHYA</div>
          <div className="text-base font-bold">Admin &amp; Finance Portal</div>
        </div>
        <nav className="flex-1 space-y-1 p-3">
          {visibleLinks.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || (item.href !== "/" && pathname.startsWith(item.href));
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                  active
                    ? "bg-indigo-600 text-white"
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
          <div className="truncate text-xs font-semibold">{user.profile?.full_name || user.email}</div>
          <div className="truncate text-[11px] text-[var(--text-secondary)]">
            {user.roles.map((r) => r.role_name).join(", ")}
          </div>
          <button
            type="button"
            onClick={logout}
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl border border-[var(--border)] py-2 text-xs font-semibold text-red-400 hover:bg-red-500/10"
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
            <div className="text-[10px] font-black tracking-wider text-indigo-400">SSN LAKSHYA</div>
            <div className="truncate text-sm font-bold">Admin &amp; Finance</div>
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(!mobileOpen)}
            aria-label="Toggle menu"
            className="flex h-10 w-10 items-center justify-center rounded-xl border border-[var(--border)]"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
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
                  className={`flex min-h-[44px] items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium ${
                    active ? "bg-indigo-600 text-white" : "hover:bg-[var(--surface-elevated)]"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </Link>
              );
            })}
            <div className="mt-3 border-t border-[var(--border)] pt-3">
              <div className="truncate text-xs font-semibold">{user.profile?.full_name || user.email}</div>
              <div className="truncate text-[11px] text-[var(--text-secondary)]">
                {user.roles.map((r) => r.role_name).join(", ")}
              </div>
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false);
                  void logout();
                }}
                className="mt-2.5 flex min-h-[40px] w-full items-center justify-center gap-2 rounded-xl border border-red-500/30 py-2 text-xs font-semibold text-red-400 hover:bg-red-500/10"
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
