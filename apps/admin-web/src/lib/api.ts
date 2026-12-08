"use client";

import { ApiClient } from "@ssnsnuc/api-client";
import type { TokenPairResponse } from "@ssnsnuc/shared-types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

const ACCESS_KEY = "ssnsnuc_admin_access_token";
const REFRESH_KEY = "ssnsnuc_admin_refresh_token";

export function getAdminTokens() {
  if (typeof window === "undefined") return { access: null, refresh: null };
  return {
    access: window.localStorage.getItem(ACCESS_KEY),
    refresh: window.localStorage.getItem(REFRESH_KEY),
  };
}

export function setAdminTokens(access: string, refresh: string) {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(ACCESS_KEY, access);
  window.localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearAdminTokens() {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(ACCESS_KEY);
  window.localStorage.removeItem(REFRESH_KEY);
}

async function refreshAdminToken(): Promise<string | null> {
  const { refresh } = getAdminTokens();
  if (!refresh) return null;
  try {
    const res = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh }),
    });
    if (!res.ok) {
      clearAdminTokens();
      return null;
    }
    const data = (await res.json()) as TokenPairResponse;
    setAdminTokens(data.access_token, data.refresh_token);
    return data.access_token;
  } catch {
    return null;
  }
}

export const adminApi = new ApiClient({
  baseUrl: API_BASE,
  getAccessToken: () => getAdminTokens().access,
  onUnauthorized: refreshAdminToken,
});
