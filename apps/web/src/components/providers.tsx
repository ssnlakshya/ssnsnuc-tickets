"use client";

import React, { createContext, useCallback, useContext, useEffect, useState, useSyncExternalStore } from "react";
import { usePathname, useRouter } from "next/navigation";
import { QueryClient, QueryClientProvider, useQuery, useQueryClient } from "@tanstack/react-query";
import type { User } from "@ssnsnuc/shared-types";
import { api } from "@/lib/api";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  setAuthenticatedUser: (user: User) => void;
  logout: () => Promise<void>;
  refreshUser: () => void;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  isLoading: true,
  setAuthenticatedUser: () => {},
  logout: async () => {},
  refreshUser: () => {},
});

interface ThemeContextValue {
  theme: "dark" | "light";
  toggleTheme: () => void;
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: "light",
  toggleTheme: () => {},
});

function AuthProviderInner({ children }: { children: React.ReactNode }) {
  const qc = useQueryClient();
  const pathname = usePathname();
  const router = useRouter();

  const { data: user, isLoading } = useQuery<User | null>({
    queryKey: ["auth", "me"],
    queryFn: async () => {
      try {
        return await api.get<User>("/api/v1/auth/me");
      } catch {
        return null;
      }
    },
    staleTime: 60_000,
    retry: false,
  });

  useEffect(() => {
    if (
      user?.must_change_password &&
      pathname !== "/change-password" &&
      pathname !== "/login"
    ) {
      router.replace("/change-password");
    }
  }, [user?.must_change_password, pathname, router]);

  const setAuthenticatedUser = useCallback(
    (nextUser: User) => {
      qc.setQueryData(["auth", "me"], nextUser);
    },
    [qc]
  );

  const logout = useCallback(async () => {
    try {
      await api.post("/api/v1/auth/logout", {});
    } catch {
      // ignore network error on logout
    } finally {
      qc.setQueryData(["auth", "me"], null);
      qc.invalidateQueries();
      router.push("/login");
    }
  }, [qc, router]);

  const refreshUser = useCallback(() => {
    qc.invalidateQueries({ queryKey: ["auth", "me"] });
  }, [qc]);

  return (
    <AuthContext.Provider
      value={{
        user: user ?? null,
        isLoading,
        setAuthenticatedUser,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

const THEME_EVENT = "ssnsnuc-theme-change";

function subscribeTheme(cb: () => void) {
  window.addEventListener("storage", cb);
  window.addEventListener(THEME_EVENT, cb);
  return () => {
    window.removeEventListener("storage", cb);
    window.removeEventListener(THEME_EVENT, cb);
  };
}

function getThemeSnapshot(): "dark" | "light" {
  return window.localStorage.getItem("ssnsnuc_theme") === "dark" ? "dark" : "light";
}

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
      })
  );
  const theme = useSyncExternalStore(subscribeTheme, getThemeSnapshot, () => "light" as const);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
  }, [theme]);

  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    window.localStorage.setItem("ssnsnuc_theme", next);
    window.dispatchEvent(new Event(THEME_EVENT));
  };

  return (
    <QueryClientProvider client={queryClient}>
      <ThemeContext.Provider value={{ theme, toggleTheme }}>
        <AuthProviderInner>{children}</AuthProviderInner>
      </ThemeContext.Provider>
    </QueryClientProvider>
  );
}

export const useAuth = () => useContext(AuthContext);
export const useTheme = () => useContext(ThemeContext);
