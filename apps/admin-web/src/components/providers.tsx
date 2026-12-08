"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { QueryClient, QueryClientProvider, useQuery, useQueryClient } from "@tanstack/react-query";
import type { User } from "@ssnsnuc/shared-types";
import { adminApi, clearAdminTokens, getAdminTokens, setAdminTokens } from "@/lib/api";

interface AdminAuthContextValue {
  user: User | null;
  isLoading: boolean;
  loginWithTokens: (access: string, refresh: string, user: User) => void;
  logout: () => Promise<void>;
}

const AdminAuthContext = createContext<AdminAuthContextValue>({
  user: null,
  isLoading: true,
  loginWithTokens: () => {},
  logout: async () => {},
});

function AdminAuthInner({ children }: { children: React.ReactNode }) {
  const qc = useQueryClient();
  const [hasToken, setHasToken] = useState(false);

  useEffect(() => {
    setHasToken(Boolean(getAdminTokens().access));
  }, []);

  const { data: user, isLoading } = useQuery<User | null>({
    queryKey: ["admin", "me"],
    queryFn: async () => {
      if (!getAdminTokens().access) return null;
      try {
        return await adminApi.get<User>("/api/v1/auth/me");
      } catch {
        return null;
      }
    },
    enabled: hasToken,
  });

  const loginWithTokens = (access: string, refresh: string, nextUser: User) => {
    setAdminTokens(access, refresh);
    setHasToken(true);
    qc.setQueryData(["admin", "me"], nextUser);
  };

  const logout = async () => {
    const { refresh } = getAdminTokens();
    try {
      if (refresh) await adminApi.post("/api/v1/auth/logout", { refresh_token: refresh });
    } catch {
      // ignore
    } finally {
      clearAdminTokens();
      setHasToken(false);
      qc.setQueryData(["admin", "me"], null);
    }
  };

  return (
    <AdminAuthContext.Provider value={{ user: user ?? null, isLoading: hasToken && isLoading, loginWithTokens, logout }}>
      {children}
    </AdminAuthContext.Provider>
  );
}

export function AdminProviders({ children }: { children: React.ReactNode }) {
  const [qc] = useState(() => new QueryClient({ defaultOptions: { queries: { retry: 1 } } }));
  return (
    <QueryClientProvider client={qc}>
      <AdminAuthInner>{children}</AdminAuthInner>
    </QueryClientProvider>
  );
}

export const useAdminAuth = () => useContext(AdminAuthContext);
