"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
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
