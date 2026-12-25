import type { components } from "@/api/schema";

/**
 * Thin fetch wrapper for the local API. Requests go through Vite's `/api`
 * proxy in dev and to the same origin in production.
 */
const BASE = "/api";

export type Account = components["schemas"]["AccountOut"];
export type BudgetPlan = {
  month: string; country: string; base_days: number; trip_days: number;
  rows: { id: number; name: string; slug: string; color_token: string; prediction: number; base: number; recurring: number; trips: number; source: string }[];
  trips: { id: number; name: string; country: string; days: number; amount: number; lines: { category_id: number | null; amount: number }[] }[];
};
export type Category = components["schemas"]["CategoryOut"];
export type CategoryCreate = components["schemas"]["CategoryCreate"];
export type CategoryUpdate = components["schemas"]["CategoryUpdate"];
export type CategoryRule = components["schemas"]["CategoryRuleOut"];
export type CategoryRuleCreate = components["schemas"]["CategoryRuleCreate"];
export type CategoryRuleUpdate = components["schemas"]["CategoryRuleUpdate"];
export type Profile = components["schemas"]["ProfileOut"];
export type ProfileCreate = components["schemas"]["ProfileCreate"];
export type ProfileUpdate = components["schemas"]["ProfileUpdate"];
export type Transaction = components["schemas"]["TransactionOut"];
export type TransactionList = components["schemas"]["TransactionList"];
export type TransactionCreate = components["schemas"]["TransactionCreate"];
export type TransactionUpdate = components["schemas"]["TransactionUpdate"];
export type TransactionKind = components["schemas"]["TransactionKind"];
export type LocationPeriod = components["schemas"]["LocationPeriodOut"];
export type LocationPeriodCreate =
  components["schemas"]["LocationPeriodCreate"];
export type LocationPeriodUpdate =
  components["schemas"]["LocationPeriodUpdate"];
export type ImportResult = components["schemas"]["ImportResultOut"];
export type ImportFileRecord = components["schemas"]["ImportFileOut"];
export type ReviewResolve = components["schemas"]["ReviewResolve"];
export type AppSettings = components["schemas"]["SettingsOut"];
export type RecurringTemplate =
  components["schemas"]["RecurringTemplateWithOccurrences"];
export type RecurringTemplateCreate =
  components["schemas"]["RecurringTemplateCreate"];
export type RecurringOccurrence =
  components["schemas"]["RecurringOccurrenceOut"];
export type Dashboard = components["schemas"]["DashboardOut"];
export type SavingsGoal = components["schemas"]["SavingsGoalOut"];
export type Forecast = components["schemas"]["ForecastOut"];
export type Runway = components["schemas"]["RunwayOut"];
export type RunwayRequest = components["schemas"]["RunwayRequest"];
export type TripRecommendRequest =
  components["schemas"]["TripRecommendRequest"];
export type TripRecommendOut = components["schemas"]["TripRecommendOut"];
export type RecommendLine = components["schemas"]["RecommendLineOut"];
export type Destination = components["schemas"]["DestinationOut"];
export type ReportPreview = components["schemas"]["ReportPreviewOut"];
export type ReportRequest = components["schemas"]["ReportRequest"];
export type ReportScope = NonNullable<ReportRequest["scope"]>;
export type ReportTripCard = components["schemas"]["ReportTripCardOut"];

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body?.detail === "string" ? body.detail : detail;
    } catch {
      // response had no JSON body
    }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

/** Pull a filename out of a Content-Disposition header, if present. */
function filenameFromDisposition(
  header: string | null,
  fallback: string,
): string {
  if (!header) return fallback;
  const match = /filename="?([^"]+)"?/i.exec(header);
  return match?.[1] ?? fallback;
}

/**
 * POST JSON and download the binary response as a file. Mirrors the
 * raw-fetch pattern in `uploadImport` since the body is non-JSON (a blob),
 * and triggers a browser download via a temporary object-URL anchor.
 */
async function downloadBlob(
  path: string,
  body: unknown,
  fallbackName: string,
): Promise<void> {
  const res = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const err = await res.json();
      detail = typeof err?.detail === "string" ? err.detail : detail;
    } catch {
      // response had no JSON body
    }
    throw new ApiError(res.status, detail);
  }
  const filename = filenameFromDisposition(
    res.headers.get("Content-Disposition"),
    fallbackName,
  );
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export const api = {
  createBankAccount: (body: { name: string; bank: string; currency: string }) =>
    request<Account>("/accounts", { method: "POST", body: JSON.stringify(body) }),
  listAccounts: () => request<Account[]>("/accounts"),
  listCategories: () => request<Category[]>("/categories"),
  createCategory: (body: CategoryCreate) =>
    request<Category>("/categories", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateCategory: (id: number, body: CategoryUpdate) =>
    request<Category>(`/categories/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  deleteCategory: (id: number) =>
    request<void>(`/categories/${id}`, { method: "DELETE" }),
  listCategoryRules: () => request<CategoryRule[]>("/categories/rules"),
  createCategoryRule: (body: CategoryRuleCreate) =>
    request<CategoryRule>("/categories/rules", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateCategoryRule: (id: number, body: CategoryRuleUpdate) =>
    request<CategoryRule>(`/categories/rules/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  deleteCategoryRule: (id: number) =>
    request<void>(`/categories/rules/${id}`, { method: "DELETE" }),
  listProfiles: () => request<Profile[]>("/profiles"),
  getActiveProfile: () => request<Profile>("/profiles/active"),
  createProfile: (body: ProfileCreate) =>
    request<Profile>("/profiles", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateProfile: (id: number, body: ProfileUpdate) =>
    request<Profile>(`/profiles/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  activateProfile: (id: number) =>
    request<Profile>(`/profiles/${id}/activate`, { method: "POST" }),
  listTransactions: (params?: {
    account_id?: number;
    category_id?: number;
    kind?: TransactionKind;
    needs_review?: boolean;
    search?: string;
    limit?: number;
    offset?: number;
  }) => {
    const qs = new URLSearchParams();
    for (const [k, v] of Object.entries(params ?? {})) {
      if (v !== undefined && v !== null) qs.set(k, String(v));
    }
    const suffix = qs.toString() ? `?${qs}` : "";
    return request<TransactionList>(`/transactions${suffix}`);
  },
  createTransaction: (body: TransactionCreate) =>
    request<Transaction>("/transactions", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateTransaction: (id: number, body: TransactionUpdate) =>
    request<Transaction>(`/transactions/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  deleteTransaction: (id: number) =>
    request<void>(`/transactions/${id}`, { method: "DELETE" }),

  listLocations: () => request<LocationPeriod[]>("/locations"),
  createTrip: (body: LocationPeriodCreate) =>
    request<LocationPeriod>("/locations", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateLocation: (id: number, body: LocationPeriodUpdate) =>
    request<LocationPeriod>(`/locations/${id}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  deleteLocation: (id: number) =>
    request<void>(`/locations/${id}`, { method: "DELETE" }),

  getSettings: () => request<AppSettings>("/settings"),
  fxBackfill: () => request<{ updated: number }>("/fx/backfill", { method: "POST" }),

  getDashboard: (month?: string) =>
    request<Dashboard>(`/dashboard${month === "pre-trip" ? "?pre_trip=true" : month ? `?month=${month}` : ""}`),
  getForecast: (month?: string) =>
    request<Forecast>(`/forecast${month ? `?month=${month}` : ""}`),
  getRunway: (body: RunwayRequest) =>
    request<Runway>("/runway", { method: "POST", body: JSON.stringify(body) }),
  recommendDestinations: () =>
    request<Destination[]>("/recommend/destinations"),
  recommendTrip: (body: TripRecommendRequest) =>
    request<TripRecommendOut>("/recommend/trip", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getBudgetPlan: (month: string) => request<BudgetPlan>(`/budgets/plan?month=${month}`),
  setBudget: (body: { category_id: number; month: string; amount_eur_minor: number }) =>
    request("/budgets", { method: "POST", body: JSON.stringify(body) }),
  copyLastMonthBudgets: (month: string) =>
    request<{ copied: number }>(`/budgets/copy-last-month?month=${month}`, {
      method: "POST",
    }),
  getEmergencyGoal: () => request<SavingsGoal>("/goals/emergency"),
  contributeEmergency: (amount_eur_minor: number) =>
    request<SavingsGoal>("/goals/emergency/contribute", {
      method: "POST",
      body: JSON.stringify({ amount_eur_minor }),
    }),
  setEmergencyTarget: (target_eur_minor: number) =>
    request<SavingsGoal>("/goals/emergency/target", {
      method: "POST",
      body: JSON.stringify({ target_eur_minor }),
    }),

  listRecurring: () => request<RecurringTemplate[]>("/recurring"),
  createRecurring: (body: RecurringTemplateCreate) =>
    request<RecurringTemplate>("/recurring", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateRecurring: (id: number, body: RecurringTemplateCreate) =>
    request<RecurringTemplate>(`/recurring/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteRecurring: (id: number) =>
    request<void>(`/recurring/${id}`, { method: "DELETE" }),
  occurrencePaid: (id: number) =>
    request<RecurringOccurrence>(`/recurring/occurrences/${id}/paid`, {
      method: "POST",
    }),
  occurrenceMissed: (id: number) =>
    request<RecurringOccurrence>(`/recurring/occurrences/${id}/missed`, {
      method: "POST",
    }),

  listReview: () => request<TransactionList>("/review"),
  reviewCount: () => request<{ count: number }>("/review/count"),
  resolveReview: (id: number, body: ReviewResolve) =>
    request<Transaction>(`/review/${id}/resolve`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  dismissReview: (id: number) =>
    request<Transaction>(`/review/${id}/dismiss`, { method: "POST" }),

  getReportPreview: (params: {
    scope?: ReportScope;
    start?: string | null;
    end?: string | null;
    trip_id?: number | null;
  }) => {
    const qs = new URLSearchParams();
    for (const [k, v] of Object.entries(params ?? {})) {
      if (v !== undefined && v !== null) qs.set(k, String(v));
    }
    const suffix = qs.toString() ? `?${qs}` : "";
    return request<ReportPreview>(`/report/preview${suffix}`);
  },
  downloadReportZip: (body: ReportRequest) =>
    downloadBlob("/report/zip", body, "journey-report.zip"),
  downloadReportPdf: (body: ReportRequest) =>
    downloadBlob("/report/pdf", body, "journey-report.pdf"),

  listImports: () => request<ImportFileRecord[]>("/imports"),
  uploadImport: async (file: File): Promise<ImportResult> => {
    const form = new FormData();
    form.append("file", file);
    // No Content-Type header: the browser sets the multipart boundary.
    const res = await fetch(`${BASE}/imports`, { method: "POST", body: form });
    if (!res.ok) {
      let detail = res.statusText;
      try {
        const body = await res.json();
        detail = typeof body?.detail === "string" ? body.detail : detail;
      } catch {
        // no JSON body
      }
      throw new ApiError(res.status, detail);
    }
    return (await res.json()) as ImportResult;
  },
};
