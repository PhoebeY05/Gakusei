import {
    useMutation,
    useQuery,
    useQueryClient,
} from "@tanstack/react-query";

import {
    api,
    type ReportRequest,
    type TransactionCreate,
    type TransactionKind,
    type TransactionUpdate
} from "@/api/client";

export const queryKeys = {
  accounts: ["accounts"] as const,
  categories: ["categories"] as const,
  transactions: (filters?: Record<string, unknown>) =>
    ["transactions", filters ?? {}] as const,
};

export function useAccounts() {
  return useQuery({
    queryKey: queryKeys.accounts,
    queryFn: api.listAccounts,
    staleTime: 5 * 60_000,
  });
}

export function useCategories() {
  return useQuery({
    queryKey: queryKeys.categories,
    queryFn: api.listCategories,
    staleTime: 5 * 60_000,
  });
}

type TxFilters = {
  account_id?: number;
  category_id?: number;
  kind?: TransactionKind;
  needs_review?: boolean;
  limit?: number;
  offset?: number;
};

export function useTransactions(filters?: TxFilters) {
  return useQuery({
    queryKey: queryKeys.transactions(filters),
    queryFn: () => api.listTransactions(filters),
  });
}

function invalidateTx(qc: ReturnType<typeof useQueryClient>) {
  return qc.invalidateQueries({ queryKey: ["transactions"] });
}

export function useCreateTransaction() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: TransactionCreate) => api.createTransaction(body),
    onSuccess: () => invalidateTx(qc),
  });
}

export function useUpdateTransaction() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: number; body: TransactionUpdate }) =>
      api.updateTransaction(id, body),
    onSuccess: () => invalidateTx(qc),
  });
}

export function useDeleteTransaction() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.deleteTransaction(id),
    onSuccess: () => invalidateTx(qc),
  });
}

// --- Locations / trips ---

export function useLocations() {
  return useQuery({ queryKey: ["locations"], queryFn: api.listLocations });
}

function invalidateLocations(qc: ReturnType<typeof useQueryClient>) {
  // Trips change country tags, so transactions must refetch too.
  qc.invalidateQueries({ queryKey: ["locations"] });
  invalidateTx(qc);
}

export function useCreateTrip() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Parameters<typeof api.createTrip>[0]) =>
      api.createTrip(body),
    onSuccess: () => invalidateLocations(qc),
  });
}

export function useUpdateLocation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      body,
    }: {
      id: number;
      body: Parameters<typeof api.updateLocation>[1];
    }) => api.updateLocation(id, body),
    onSuccess: () => invalidateLocations(qc),
  });
}

export function useDeleteLocation() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.deleteLocation(id),
    onSuccess: () => invalidateLocations(qc),
  });
}

// --- Settings ---

export function useSettings() {
  return useQuery({
    queryKey: ["settings"],
    queryFn: api.getSettings,
    staleTime: Infinity,
  });
}

// --- Review ---

export function useReview() {
  return useQuery({ queryKey: ["review"], queryFn: api.listReview });
}

export function useReviewCount() {
  return useQuery({
    queryKey: ["review", "count"],
    queryFn: api.reviewCount,
    refetchInterval: 30_000,
  });
}

function invalidateReview(qc: ReturnType<typeof useQueryClient>) {
  qc.invalidateQueries({ queryKey: ["review"] });
  invalidateTx(qc);
  qc.invalidateQueries({ queryKey: ["categories"] });
}

export function useResolveReview() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      body,
    }: {
      id: number;
      body: Parameters<typeof api.resolveReview>[1];
    }) => api.resolveReview(id, body),
    onSuccess: () => invalidateReview(qc),
  });
}

export function useDismissReview() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.dismissReview(id),
    onSuccess: () => invalidateReview(qc),
  });
}

// --- Dashboard / budgets / goal ---

export function useDashboard(month?: string) {
  return useQuery({
    queryKey: ["dashboard", month ?? "current"],
    queryFn: () => api.getDashboard(month),
  });
}

function invalidateDashboard(qc: ReturnType<typeof useQueryClient>) {
  qc.invalidateQueries({ queryKey: ["dashboard"] });
}

export function useSetBudget() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Parameters<typeof api.setBudget>[0]) => api.setBudget(body),
    onSuccess: () => invalidateDashboard(qc),
  });
}

export function useCopyLastMonth() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (month: string) => api.copyLastMonthBudgets(month),
    onSuccess: () => invalidateDashboard(qc),
  });
}

export function useContributeEmergency() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (amount: number) => api.contributeEmergency(amount),
    onSuccess: () => invalidateDashboard(qc),
  });
}

export function useSetEmergencyTarget() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (target: number) => api.setEmergencyTarget(target),
    onSuccess: () => invalidateDashboard(qc),
  });
}

export function useForecast(month?: string) {
  return useQuery({
    queryKey: ["forecast", month ?? "current"],
    queryFn: () => api.getForecast(month),
  });
}

export function useRunway() {
  return useMutation({
    mutationFn: (body: Parameters<typeof api.getRunway>[0]) =>
      api.getRunway(body),
  });
}

// --- Trip planner ---

export function useRecommendDestinations() {
  return useQuery({
    queryKey: ["recommend", "destinations"],
    queryFn: api.recommendDestinations,
    staleTime: Infinity,
  });
}

export function useTripRecommendation() {
  return useMutation({
    mutationFn: (body: Parameters<typeof api.recommendTrip>[0]) =>
      api.recommendTrip(body),
  });
}

// --- Recurring ---

export function useRecurring() {
  return useQuery({ queryKey: ["recurring"], queryFn: api.listRecurring });
}

function invalidateRecurring(qc: ReturnType<typeof useQueryClient>) {
  qc.invalidateQueries({ queryKey: ["recurring"] });
  invalidateTx(qc);
}

export function useCreateRecurring() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: Parameters<typeof api.createRecurring>[0]) =>
      api.createRecurring(body),
    onSuccess: () => invalidateRecurring(qc),
  });
}

export function useDeleteRecurring() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api.deleteRecurring(id),
    onSuccess: () => invalidateRecurring(qc),
  });
}

export function useOccurrenceAction() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, action }: { id: number; action: "paid" | "missed" }) =>
      action === "paid" ? api.occurrencePaid(id) : api.occurrenceMissed(id),
    onSuccess: () => invalidateRecurring(qc),
  });
}

// --- Report ---

type ReportScopeParams = {
  scope?: ReportRequest["scope"];
  start?: string | null;
  end?: string | null;
  trip_id?: number | null;
};

export function useReportPreview(scope: ReportScopeParams) {
  return useQuery({
    queryKey: ["report", "preview", scope],
    queryFn: () => api.getReportPreview(scope),
  });
}

export function useDownloadReport() {
  return useMutation({
    mutationFn: ({ format, body }: { format: "zip" | "pdf"; body: ReportRequest }) =>
      format === "pdf" ? api.downloadReportPdf(body) : api.downloadReportZip(body),
  });
}

// --- Imports ---

export function useImports() {
  return useQuery({ queryKey: ["imports"], queryFn: api.listImports });
}

export function useUploadImport() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => api.uploadImport(file),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["imports"] });
      invalidateTx(qc);
      qc.invalidateQueries({ queryKey: ["accounts"] });
    },
  });
}
