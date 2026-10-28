import useSWR, { type SWRConfiguration } from "swr";

import { api } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";

export const fetcher = async <T>(url: string): Promise<T> => (await api.get<T>(url)).data;

/** Data hook. Requests wait until the session is known so pages never flash 401s. */
export function useApi<T>(path: string | null, config?: SWRConfiguration<T>) {
  const status = useAuth((s) => s.status);
  return useSWR<T>(status === "authenticated" ? path : null, fetcher, { revalidateOnFocus: true, ...config });
}
