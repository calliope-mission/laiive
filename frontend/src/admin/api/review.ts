/**
 * The discovery pipeline's review queue, all of it through the gateway's
 * admin-only `/api/admin/search/*` prefix (see admin.ts for why nothing
 * here touches Supabase directly). The search service runs only on the
 * owner's machine, so this works against the local gateway alone.
 */
import type {
  DiscoveryRun,
  DiscoverySource,
  FieldDecision,
  ProviderMonth,
  ReviewItem,
} from "@shared/protocol";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/api/client";

const BASE = "/api/admin/search/discovery";

export const reviewKeys = {
  cities: ["review", "cities"] as const,
  items: (city: string, status: string) => ["review", "items", city, status] as const,
  reasons: ["review", "reasons"] as const,
  runs: (city: string) => ["review", "runs", city] as const,
  sources: (city: string) => ["review", "sources", city] as const,
};

async function getJson<T>(path: string): Promise<T> {
  const response = await apiFetch(path);
  return (await response.json()) as T;
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const response = await apiFetch(path, { method: "POST", body: JSON.stringify(body) });
  return (await response.json()) as T;
}

export function useCities() {
  return useQuery({
    queryKey: reviewKeys.cities,
    staleTime: 600_000,
    queryFn: async () => (await getJson<{ cities: string[] }>(`${BASE}/cities`)).cities,
  });
}

export function useReviewItems(city: string, status: string) {
  return useQuery({
    queryKey: reviewKeys.items(city, status),
    enabled: Boolean(city),
    queryFn: async () => {
      const query = `?city=${encodeURIComponent(city)}&status=${encodeURIComponent(status)}&limit=500`;
      return (await getJson<{ items: ReviewItem[] }>(`${BASE}/review${query}`)).items;
    },
  });
}

export function useReasons() {
  return useQuery({
    queryKey: reviewKeys.reasons,
    staleTime: 600_000,
    queryFn: async () => (await getJson<{ reasons: string[] }>(`${BASE}/review/reasons`)).reasons,
  });
}

export interface Decision {
  id: string;
  status: "approved" | "rejected";
  decisions: Record<string, FieldDecision>;
  reject_reason?: string;
}

export interface DecisionResult {
  id: string;
  status: string;
  uid?: string | null;
  name?: string | null;
  message?: string;
  warnings?: string[];
}

export function useDecide() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: Decision) =>
      postJson<DecisionResult>(`${BASE}/review/${id}`, body),
    // Whatever list it was in, it is in another one now.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["review", "items"] }),
  });
}

export interface Missed {
  city: string;
  name: string;
  date: string;
  venue?: string;
  town?: string;
  url?: string;
  note?: string;
}

export function useAddMissed() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: Missed) => postJson<ReviewItem>(`${BASE}/review/missed`, body),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["review", "items"] }),
  });
}

export function useRuns(city: string) {
  return useQuery({
    queryKey: reviewKeys.runs(city),
    enabled: Boolean(city),
    queryFn: () =>
      getJson<{ runs: DiscoveryRun[]; month: ProviderMonth[] }>(
        `${BASE}/runs?city=${encodeURIComponent(city)}&limit=100`,
      ),
  });
}

export function useSources(city: string) {
  return useQuery({
    queryKey: reviewKeys.sources(city),
    enabled: Boolean(city),
    queryFn: async () =>
      (
        await getJson<{ sources: DiscoverySource[] }>(
          `${BASE}/review/sources?city=${encodeURIComponent(city)}`,
        )
      ).sources,
  });
}

export interface SourceEdit {
  domain: string;
  registry_status?: DiscoverySource["registry_status"];
  trusted?: boolean;
  notes?: string;
  /** Stamps the row's `last_reviewed_at`; sent alone it is "keep as is". */
  reviewed?: boolean;
}

export function useUpdateSource(city: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ domain, ...body }: SourceEdit) =>
      postJson<Record<string, unknown>>(`${BASE}/review/sources/${domain}`, body),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: reviewKeys.sources(city) }),
  });
}
