import axios, { AxiosError, type AxiosRequestConfig } from "axios";

import { useAuth } from "@/lib/auth/store";

/** Same-origin base URL; nginx routes /api/v1 to the FastAPI backend. */
export const api = axios.create({ baseURL: "/api/v1", withCredentials: true, timeout: 30_000 });

/** For requests that run AI work synchronously (analysis, discovery, drafting): same budget as the mobile app. */
export const AI_TIMEOUT = { timeout: 5 * 60_000 };

export type ApiErrorBody = { error?: { code?: string; message?: string; details?: Record<string, unknown> } };

let refreshing: Promise<string | null> | null = null;

export async function refreshAccessToken(): Promise<string | null> {
  refreshing ??= axios
    .post<{ access_token: string }>("/api/v1/auth/refresh", undefined, { withCredentials: true })
    .then((r) => {
      useAuth.getState().setToken(r.data.access_token);
      return r.data.access_token;
    })
    .catch(() => {
      useAuth.getState().setToken(null);
      return null;
    })
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

api.interceptors.request.use((config) => {
  const token = useAuth.getState().accessToken;
  if (token) config.headers.set("Authorization", `Bearer ${token}`);
  config.headers.set("X-Correlation-ID", crypto.randomUUID().replace(/-/g, ""));
  return config;
});

api.interceptors.response.use(
  (r) => r,
  async (error: AxiosError<ApiErrorBody>) => {
    const original = error.config as (AxiosRequestConfig & { _retried?: boolean }) | undefined;
    if (error.response?.status === 401 && original && !original._retried && !original.url?.includes("/auth/")) {
      original._retried = true;
      const token = await refreshAccessToken();
      if (token) {
        original.headers = { ...original.headers, Authorization: `Bearer ${token}` };
        return api.request(original);
      }
    }
    return Promise.reject(error);
  },
);

/** POST with an Idempotency-Key so retried clicks can never trigger a second action. */
export async function postIdempotent<T>(url: string, body?: unknown, key?: string, timeout?: number): Promise<T> {
  const r = await api.post<T>(url, body, { headers: { "Idempotency-Key": key ?? crypto.randomUUID() }, ...(timeout && { timeout }) });
  return r.data;
}

export function errorMessage(err: unknown, fallback = "Something went wrong. Please try again."): string {
  if (axios.isAxiosError<ApiErrorBody>(err)) {
    const body = err.response?.data;
    if (body?.error?.message) return body.error.message;
    if (err.code === "ERR_NETWORK") return "You appear to be offline. Changes need a connection.";
  }
  return fallback;
}

export function errorCode(err: unknown): string | undefined {
  return axios.isAxiosError<ApiErrorBody>(err) ? err.response?.data?.error?.code : undefined;
}

export function errorDetails(err: unknown): Record<string, unknown> | undefined {
  return axios.isAxiosError<ApiErrorBody>(err) ? err.response?.data?.error?.details : undefined;
}
