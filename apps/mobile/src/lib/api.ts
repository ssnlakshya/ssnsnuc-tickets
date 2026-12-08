import { ApiClient } from "@ssnsnuc/api-client";
import type { TokenPairResponse } from "@ssnsnuc/shared-types";
import * as SecureStore from "expo-secure-store";

export const API_BASE_URL = process.env.EXPO_PUBLIC_API_URL || "http://10.0.2.2:8000";

const ACCESS_KEY = "ssnsnuc_mobile_access";
const REFRESH_KEY = "ssnsnuc_mobile_refresh";

export async function getMobileTokens() {
  const [access, refresh] = await Promise.all([
    SecureStore.getItemAsync(ACCESS_KEY),
    SecureStore.getItemAsync(REFRESH_KEY),
  ]);
  return { access, refresh };
}

export async function setMobileTokens(access: string, refresh: string) {
  await Promise.all([
    SecureStore.setItemAsync(ACCESS_KEY, access),
    SecureStore.setItemAsync(REFRESH_KEY, refresh),
  ]);
}

export async function clearMobileTokens() {
  await Promise.all([
    SecureStore.deleteItemAsync(ACCESS_KEY),
    SecureStore.deleteItemAsync(REFRESH_KEY),
  ]);
}

async function refreshAccess(): Promise<string | null> {
  const { refresh } = await getMobileTokens();
  if (!refresh) return null;
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refresh, device_info: "mobile" }),
    });
    if (!res.ok) {
      await clearMobileTokens();
      return null;
    }
    const data = (await res.json()) as TokenPairResponse;
    await setMobileTokens(data.access_token, data.refresh_token);
    return data.access_token;
  } catch {
    return null;
  }
}

export const mobileApi = new ApiClient({
  baseUrl: API_BASE_URL,
  getAccessToken: async () => (await getMobileTokens()).access,
  onUnauthorized: refreshAccess,
});
