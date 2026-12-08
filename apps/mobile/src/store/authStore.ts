import { create } from "zustand";
import type { User } from "@ssnsnuc/shared-types";
import { clearMobileTokens, getMobileTokens, mobileApi, setMobileTokens } from "@/lib/api";

interface AuthState {
  user: User | null;
  hydrated: boolean;
  hydrate: () => Promise<void>;
  setSession: (access: string, refresh: string, user: User) => Promise<void>;
  logout: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  hydrated: false,
  hydrate: async () => {
    const { access } = await getMobileTokens();
    if (!access) {
      set({ user: null, hydrated: true });
      return;
    }
    try {
      const me = await mobileApi.get<User>("/api/v1/auth/me");
      set({ user: me, hydrated: true });
    } catch {
      await clearMobileTokens();
      set({ user: null, hydrated: true });
    }
  },
  setSession: async (access, refresh, user) => {
    await setMobileTokens(access, refresh);
    set({ user, hydrated: true });
  },
  logout: async () => {
    const { refresh } = await getMobileTokens();
    try {
      if (refresh) {
        await mobileApi.post("/api/v1/auth/logout", { refresh_token: refresh });
      }
    } catch {
      // ignore
    } finally {
      await clearMobileTokens();
      set({ user: null });
    }
  },
}));
