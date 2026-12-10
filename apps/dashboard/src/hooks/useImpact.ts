import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/apiClient";
import type {
  ImpactAnalysisCreate,
  ImpactAnalysisDetail,
  ImpactAnalysisSummary,
  ImpactRepository,
} from "@/lib/impact";
import { ACTIVE_STATUSES } from "@/lib/utils";

/** GET /impact/analyses -- polls while any analysis is pending/running. */
export function useImpactAnalyses() {
  return useQuery({
    queryKey: ["impact", "analyses"],
    queryFn: () => apiFetch<ImpactAnalysisSummary[]>("/impact/analyses?limit=100"),
    refetchInterval: (query) =>
      query.state.data?.some((a) => ACTIVE_STATUSES.has(a.status)) ? 2500 : false,
  });
}

export function useImpactAnalysis(id: string | undefined) {
  return useQuery({
    queryKey: ["impact", "analysis", id],
    queryFn: () => apiFetch<ImpactAnalysisDetail>(`/impact/analyses/${id}`),
    enabled: id !== undefined,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status && ACTIVE_STATUSES.has(status) ? 2000 : false;
    },
  });
}

export function useImpactRepositories() {
  return useQuery({
    queryKey: ["impact", "repositories"],
    queryFn: () => apiFetch<ImpactRepository[]>("/impact/repositories"),
  });
}

export function useCreateImpactAnalysis() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ImpactAnalysisCreate) =>
      apiFetch<ImpactAnalysisSummary>("/impact/analyses", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["impact"] }),
  });
}

export function useRerunImpactAnalysis() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      apiFetch<ImpactAnalysisSummary>(`/impact/analyses/${id}/rerun`, { method: "POST" }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["impact"] }),
  });
}

export function fetchImpactMarkdown(id: string) {
  return apiFetch<{ markdown: string }>(`/impact/analyses/${id}/markdown`);
}
