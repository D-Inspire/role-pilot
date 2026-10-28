import { create } from "zustand";

type AuthState = {
  /** Kept in memory only — never in localStorage. The refresh token lives in an httpOnly cookie. */
  accessToken: string | null;
  status: "unknown" | "authenticated" | "anonymous";
  setToken: (token: string | null) => void;
};

export const useAuth = create<AuthState>((set) => ({
  accessToken: null,
  status: "unknown",
  setToken: (token) => set({ accessToken: token, status: token ? "authenticated" : "anonymous" }),
}));
