"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  Bell,
  Bookmark,
  ChevronDown,
  Compass,
  LayoutDashboard,
  LogOut,
  MapPin,
  Moon,
  Receipt,
  Search,
  ShieldCheck,
  Sun,
  Ticket,
  User,
} from "lucide-react";
import { api } from "@/lib/api";
import { useAuth, useTheme } from "@/components/providers";

const NAV_ITEMS = [
  { href: "/", label: "Explore", icon: Compass },
  { href: "/search", label: "Search", icon: Search },
  { href: "/tickets", label: "My Tickets", icon: Ticket },
  { href: "/saved", label: "Saved", icon: Bookmark },
  { href: "/profile", label: "Profile", icon: User },
];

interface NotificationItem {
  id: string;
  title: string;
  body: string;
  is_read: boolean;
  created_at: string;
}

export function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const qc = useQueryClient();
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [queryText, setQueryText] = useState("");
  const [notifOpen, setNotifOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [loginMenuOpen, setLoginMenuOpen] = useState(false);
  const loginMenuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!loginMenuOpen) return;
    const handlePointerDown = (e: MouseEvent) => {
      if (loginMenuRef.current && !loginMenuRef.current.contains(e.target as Node)) {
        setLoginMenuOpen(false);
      }
    };
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setLoginMenuOpen(false);
    };
    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [loginMenuOpen]);

  const { data: notifications } = useQuery<NotificationItem[]>({
    queryKey: ["my-notifications"],
    queryFn: () => api.get<NotificationItem[]>("/api/v1/notifications/my"),
    enabled: Boolean(user),
    refetchInterval: 60_000,
  });

  const markReadMutation = useMutation({
    mutationFn: (id: string) => api.post(`/api/v1/notifications/${id}/read`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["my-notifications"] }),
  });

  const unreadCount = (notifications || []).filter((n) => !n.is_read).length;

  const canSuperAdmin = Boolean(user?.workspaces?.super_admin);
  const canAdmin = Boolean(user?.workspaces?.admin);
  const canOperations = Boolean(user?.workspaces?.operations);

  const onSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = queryText.trim();
    router.push(q ? `/search?q=${encodeURIComponent(q)}` : "/search");
  };

  return (
    <>
      <header className="sticky top-0 z-40 border-b border-[var(--border)] bg-[var(--surface)]/95 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-2 px-4 sm:gap-3 sm:px-6 lg:px-8">
          <div className="flex min-w-0 flex-1 items-center gap-3 sm:gap-4 lg:flex-initial">
            <Link href="/" className="flex min-w-0 items-center gap-2 sm:gap-2.5">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#6b3df0] text-sm font-black text-white shadow-md shadow-[#6b3df0]/25">
                SL
              </div>
              <div className="min-w-0">
                <div className="truncate text-sm font-black tracking-tight text-[var(--text-primary)] sm:text-base">
                  SSN SNUC
                </div>
                <div className="hidden text-[10px] font-semibold tracking-wider text-[var(--text-secondary)] sm:block">
                  TICKETS · LAKSHYA
                </div>
              </div>
            </Link>

            <div className="hidden items-center gap-1.5 border-l border-[var(--border)] pl-4 text-xs lg:flex">
              <MapPin className="h-3.5 w-3.5 text-[#6b3df0]" />
              <div>
                <div className="font-bold text-[var(--text-primary)]">Kalavakkam Campus</div>
                <div className="text-[10px] text-[var(--text-secondary)]">SSN &amp; SNUC Chennai</div>
              </div>
            </div>
          </div>

          {/* District-style Pill Search Bar (Desktop & Tablet) */}
          <form
            onSubmit={onSearchSubmit}
            className="hidden max-w-md flex-1 items-center rounded-full border border-[var(--border)] bg-[var(--bg)] px-3.5 py-1.5 transition focus-within:border-[#6b3df0] focus-within:bg-[var(--surface)] md:flex"
          >
            <Search className="h-4 w-4 shrink-0 text-[#6b3df0]" />
            <input
              value={queryText}
              onChange={(e) => setQueryText(e.target.value)}
              placeholder="Search for events, hackathons, Instincts, clubs..."
              className="w-full bg-transparent px-2.5 py-1 text-xs font-medium text-[var(--text-primary)] outline-none placeholder:text-[var(--text-secondary)]"
            />
          </form>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            <nav className="hidden items-center gap-1 xl:flex" aria-label="Primary Navigation">
              {NAV_ITEMS.slice(0, 4).map((item) => {
                const active = pathname === item.href || (item.href !== "/" && pathname.startsWith(item.href));
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`rounded-full px-3 py-1.5 text-xs font-semibold transition ${
                      active
                        ? "bg-[#f3effd] text-[#6b3df0] dark:bg-[#20193a] dark:text-[#a890ff]"
                        : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                    }`}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </nav>

            {canSuperAdmin ? (
              <Link
                href="/super-admin"
                className="hidden items-center gap-1.5 rounded-full border border-[#6b3df0]/30 bg-[#f3effd] px-3 py-1.5 text-xs font-bold text-[#6b3df0] transition hover:bg-[#e8e0fc] dark:bg-[#20193a] dark:text-[#b49eff] sm:inline-flex"
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                Super Admin
              </Link>
            ) : canAdmin ? (
              <Link
                href="/admin"
                className="hidden items-center gap-1.5 rounded-full border border-[#6b3df0]/30 bg-[#f3effd] px-3 py-1.5 text-xs font-bold text-[#6b3df0] transition hover:bg-[#e8e0fc] dark:bg-[#20193a] dark:text-[#b49eff] sm:inline-flex"
              >
                <LayoutDashboard className="h-3.5 w-3.5" />
                Club Admin
              </Link>
            ) : canOperations ? (
              <Link
                href="/operations"
                className="hidden items-center gap-1.5 rounded-full border border-[#6b3df0]/30 bg-[#f3effd] px-3 py-1.5 text-xs font-bold text-[#6b3df0] transition hover:bg-[#e8e0fc] dark:bg-[#20193a] dark:text-[#b49eff] sm:inline-flex"
              >
                <Activity className="h-3.5 w-3.5" />
                Club Operations
              </Link>
            ) : null}

            {user && (
              <div className="relative">
                <button
                  type="button"
                  onClick={() => {
                    setNotifOpen(!notifOpen);
                    setMenuOpen(false);
                  }}
                  aria-label="Notifications"
                  className="relative flex h-9 w-9 items-center justify-center rounded-full border border-[var(--border)] bg-[var(--surface)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                >
                  <Bell className="h-4 w-4" />
                  {unreadCount > 0 && (
                    <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-[#6b3df0]" />
                  )}
                </button>
                {notifOpen && (
                  <div className="fixed left-4 right-4 top-[70px] rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-3 shadow-2xl sm:absolute sm:left-auto sm:right-0 sm:top-auto sm:mt-2 sm:w-80">
                    <div className="flex items-center justify-between border-b border-[var(--border)] pb-2">
                      <span className="text-xs font-bold">Notifications</span>
                      <Link
                        href="/profile"
                        onClick={() => setNotifOpen(false)}
                        className="text-[11px] font-semibold text-[#6b3df0]"
                      >
                        View all
                      </Link>
                    </div>
                    <div className="mt-2 max-h-64 space-y-2 overflow-y-auto">
                      {!notifications?.length ? (
                        <div className="py-4 text-center text-xs text-[var(--text-secondary)]">
                          No notifications yet.
                        </div>
                      ) : (
                        notifications.slice(0, 6).map((n) => (
                          <button
                            key={n.id}
                            type="button"
                            onClick={() => {
                              if (!n.is_read) markReadMutation.mutate(n.id);
                            }}
                            className={`w-full rounded-xl p-2.5 text-left text-xs transition ${
                              n.is_read
                                ? "bg-[var(--bg)] text-[var(--text-secondary)]"
                                : "bg-[#f3effd] text-[var(--text-primary)] dark:bg-[#20193a]"
                            }`}
                          >
                            <div className="font-bold">{n.title}</div>
                            <div className="mt-0.5 line-clamp-2 text-[11px] opacity-85">{n.body}</div>
                          </button>
                        ))
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}

            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="flex h-9 w-9 items-center justify-center rounded-full border border-[var(--border)] bg-[var(--surface)] text-[var(--text-secondary)] transition hover:text-[var(--text-primary)]"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {user ? (
              <div className="relative">
                <button
                  type="button"
                  onClick={() => {
                    setMenuOpen(!menuOpen);
                    setNotifOpen(false);
                  }}
                  aria-expanded={menuOpen}
                  aria-label="Account menu"
                  className="flex max-w-[108px] items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--surface)] px-2.5 py-1.5 text-xs font-semibold hover:border-[#6b3df0]/40 sm:max-w-[200px] sm:gap-2 sm:px-3"
                >
                  <span className="h-2 w-2 shrink-0 rounded-full bg-emerald-500" />
                  <span className="truncate">{user.profile?.full_name || user.username || user.email}</span>
                  <ChevronDown className="h-3.5 w-3.5 shrink-0 text-[var(--text-secondary)]" />
                </button>

                {menuOpen && (
                  <div className="absolute right-0 mt-2 w-60 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-2 shadow-2xl">
                    <div className="border-b border-[var(--border)] px-3 py-2">
                      <div className="truncate text-xs font-bold">{user.profile?.full_name || user.email}</div>
                      <div className="truncate text-[11px] text-[var(--text-secondary)]">{user.email}</div>
                    </div>
                    <div className="mt-1 space-y-0.5 text-xs font-semibold">
                      <Link
                        href="/profile"
                        onClick={() => setMenuOpen(false)}
                        className="flex items-center gap-2.5 rounded-xl px-3 py-2 hover:bg-[var(--bg)]"
                      >
                        <User className="h-3.5 w-3.5 text-[#6b3df0]" /> My Profile
                      </Link>
                      <Link
                        href="/tickets"
                        onClick={() => setMenuOpen(false)}
                        className="flex items-center gap-2.5 rounded-xl px-3 py-2 hover:bg-[var(--bg)]"
                      >
                        <Ticket className="h-3.5 w-3.5 text-[#6b3df0]" /> My Tickets
                      </Link>
                      <Link
                        href="/bookings"
                        onClick={() => setMenuOpen(false)}
                        className="flex items-center gap-2.5 rounded-xl px-3 py-2 hover:bg-[var(--bg)]"
                      >
                        <Receipt className="h-3.5 w-3.5 text-[#6b3df0]" /> My Bookings
                      </Link>
                      <Link
                        href="/saved"
                        onClick={() => setMenuOpen(false)}
                        className="flex items-center gap-2.5 rounded-xl px-3 py-2 hover:bg-[var(--bg)]"
                      >
                        <Bookmark className="h-3.5 w-3.5 text-[#6b3df0]" /> Saved Events
                      </Link>

                      {canOperations && (
                        <>
                          <div className="my-1 border-t border-[var(--border)]" />
                          <Link
                            href="/operations"
                            onClick={() => setMenuOpen(false)}
                            className="flex items-center gap-2.5 rounded-xl bg-[#f3effd] px-3 py-2 text-[#6b3df0] dark:bg-[#20193a] dark:text-[#b49eff]"
                          >
                            <Activity className="h-3.5 w-3.5" /> Club Operations
                          </Link>
                        </>
                      )}
                      {canAdmin && (
                        <Link
                          href="/admin"
                          onClick={() => setMenuOpen(false)}
                          className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-[#6b3df0] hover:bg-[var(--bg)]"
                        >
                          <LayoutDashboard className="h-3.5 w-3.5" /> Club Admin Dashboard
                        </Link>
                      )}
                      {canSuperAdmin && (
                        <Link
                          href="/super-admin"
                          onClick={() => setMenuOpen(false)}
                          className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-[#6b3df0] hover:bg-[var(--bg)]"
                        >
                          <ShieldCheck className="h-3.5 w-3.5" /> Super Admin Console
                        </Link>
                      )}

                      <div className="my-1 border-t border-[var(--border)]" />
                      <button
                        type="button"
                        onClick={() => {
                          setMenuOpen(false);
                          void logout();
                        }}
                        className="flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-left text-red-500 hover:bg-red-500/10"
                      >
                        <LogOut className="h-3.5 w-3.5" /> Logout
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div ref={loginMenuRef} className="relative">
                <button
                  type="button"
                  onClick={() => {
                    setLoginMenuOpen((prev) => !prev);
                    setNotifOpen(false);
                  }}
                  aria-expanded={loginMenuOpen}
                  aria-haspopup="menu"
                  className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--surface)] px-4 py-1.5 text-xs font-bold text-[var(--text-primary)] transition hover:border-[#6b3df0] hover:text-[#6b3df0]"
                >
                  <User className="h-3.5 w-3.5" />
                  Login
                  <ChevronDown className="h-3.5 w-3.5 text-[var(--text-secondary)]" />
                </button>

                {loginMenuOpen && (
                  <div
                    role="menu"
                    aria-label="Login options"
                    className="absolute right-0 mt-2 w-56 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-2 shadow-2xl"
                  >
                    <Link
                      href="/login?portal=student"
                      role="menuitem"
                      onClick={() => setLoginMenuOpen(false)}
                      className="flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-xs font-semibold text-[var(--text-primary)] transition hover:bg-[var(--bg)] hover:text-[#6b3df0]"
                    >
                      <User className="h-3.5 w-3.5 text-[#6b3df0]" />
                      Student Login
                    </Link>
                    <Link
                      href="/login?portal=admin"
                      role="menuitem"
                      onClick={() => setLoginMenuOpen(false)}
                      className="flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-xs font-semibold text-[var(--text-primary)] transition hover:bg-[var(--bg)] hover:text-[#6b3df0]"
                    >
                      <LayoutDashboard className="h-3.5 w-3.5 text-[#6b3df0]" />
                      Admin Login
                    </Link>
                    <Link
                      href="/login?portal=super-admin"
                      role="menuitem"
                      onClick={() => setLoginMenuOpen(false)}
                      className="flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-xs font-semibold text-[var(--text-primary)] transition hover:bg-[var(--bg)] hover:text-[#6b3df0]"
                    >
                      <ShieldCheck className="h-3.5 w-3.5 text-[#6b3df0]" />
                      Super Admin Login
                    </Link>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </header>

      {/* Mobile bottom 5-tab navigation */}
      <nav
        className="fixed bottom-0 left-0 right-0 z-40 grid grid-cols-5 border-t border-[var(--border)] bg-[var(--surface)]/95 pb-[max(0.5rem,env(safe-area-inset-bottom))] pt-2 backdrop-blur-xl md:hidden"
        aria-label="Mobile Bottom Navigation"
      >
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href || (item.href !== "/" && pathname.startsWith(item.href));
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex min-h-[44px] flex-col items-center justify-center gap-1 text-[11px] font-semibold ${
                active ? "text-[#6b3df0]" : "text-[var(--text-secondary)]"
              }`}
            >
              <Icon className="h-5 w-5" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </>
  );
}
