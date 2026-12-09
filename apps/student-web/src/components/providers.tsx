"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { QueryClient, QueryClientProvider, useQuery, useQueryClient } from "@tanstack/react-query";
import type { User } from "@ssnsnuc/shared-types";
import { api, clearStoredTokens, getStoredTokens, setStoredTokens } from "@/lib/api";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  loginWithTokens: (access: string, refresh: string, user: User) => void;
  logout: () => Promise<void>;
  refreshUser: () => void;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  isLoading: true,
  loginWithTokens: () => {},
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
  const [hasToken, setHasToken] = useState(false);

  useEffect(() => {
    setHasToken(Boolean(getStoredTokens().access));
  }, []);

  const { data: user, isLoading } = useQuery<User | null>({
    queryKey: ["auth", "me"],
    queryFn: async () => {
      if (!getStoredTokens().access) return null;
      try {
        return await api.get<User>("/api/v1/auth/me");
      } catch {
        return null;
      }
    },
    enabled: hasToken,
    staleTime: 60_000,
  });

  const loginWithTokens = (access: string, refresh: string, nextUser: User) => {
    setStoredTokens(access, refresh);
    setHasToken(true);
    qc.setQueryData(["auth", "me"], nextUser);
  };

  const logout = async () => {
    const { refresh } = getStoredTokens();
    try {
      if (refresh) {
        await api.post("/api/v1/auth/logout", { refresh_token: refresh });
      }
    } catch {
      // ignore logout network error
    } finally {
      clearStoredTokens();
      setHasToken(false);
      qc.setQueryData(["auth", "me"], null);
      qc.invalidateQueries();
    }
  };

  const refreshUser = () => {
    qc.invalidateQueries({ queryKey: ["auth", "me"] });
  };

  return (
    <AuthContext.Provider value={{ user: user ?? null, isLoading: hasToken && isLoading, loginWithTokens, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
      })
  );
  const [theme, setTheme] = useState<"dark" | "light">("light");

  useEffect(() => {
    const saved = window.localStorage.getItem("ssnsnuc_theme");
    const resolved = saved === "dark" ? "dark" : "light";
    setTheme(resolved);
    document.documentElement.classList.toggle("dark", resolved === "dark");
  }, []);

  const toggleTheme = () => {
    setTheme((prev) => {
      const next = prev === "dark" ? "light" : "dark";
      window.localStorage.setItem("ssnsnuc_theme", next);
      document.documentElement.classList.toggle("dark", next === "dark");
      return next;
    });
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
