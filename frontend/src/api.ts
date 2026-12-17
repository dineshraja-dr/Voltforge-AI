import { DesignDetail, DesignSummaryItem, SystemSettingsStatus } from "./types";

const BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers || {})
    },
    ...options
  });
  if (!res.ok) {
    let errMsg = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") errMsg = body.detail;
      else if (body?.detail?.message) errMsg = body.detail.message;
      else errMsg = JSON.stringify(body);
    } catch {
      errMsg = await res.text();
    }
    throw new Error(errMsg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<any>("/api/v1/health"),
  settingsStatus: () => request<SystemSettingsStatus>("/api/v1/settings/status"),
  testGeminiConnection: () =>
    request<{ status: "connected"; model: string; checked_at: string }>("/api/v1/settings/test-gemini", {
      method: "POST"
    }),

  listDesigns: () => request<{ total: number; designs: DesignSummaryItem[] }>("/api/v1/designs"),
  getDesign: (id: string) => request<DesignDetail>(`/api/v1/designs/${id}`),
  createDesign: (payload: { title: string; brief_text: string; standards_track: string }) =>
    request<DesignDetail>("/api/v1/designs", { method: "POST", body: JSON.stringify(payload) }),

  parseBrief: (id: string, payload: { brief_text?: string; standards_track?: string; prefer_ai?: boolean }) =>
    request<{ design: DesignDetail; parser_meta: any; audit: any }>(`/api/v1/designs/${id}/parse-brief`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),

  validateSpec: (
    id: string,
    payload: { updates: Record<string, any>; engineer_confirmed?: boolean; confirmed_by?: string; change_summary?: string }
  ) =>
    request<{ design: DesignDetail; audit: any }>(`/api/v1/designs/${id}/validate-specification`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),

  calculate: (id: string) =>
    request<{ design_id: string; calculations: any }>(`/api/v1/designs/${id}/calculate`, { method: "POST" }),

  selectComponents: (id: string) =>
    request<{ design_id: string; selection: any; compatibility: any }>(
      `/api/v1/designs/${id}/select-components`,
      { method: "POST" }
    ),

  evaluateRules: (id: string) =>
    request<{ design_id: string; rules: any }>(`/api/v1/designs/${id}/evaluate-rules`, { method: "POST" }),

  generateLayout: (id: string) =>
    request<{ design_id: string; layout: any }>(`/api/v1/designs/${id}/generate-layout`, { method: "POST" }),

  updateSchematicPlacement: (
    designId: string,
    componentId: string,
    placement: { x: number; y: number; rotation_degrees: number }
  ) =>
    request<DesignDetail>(
      `/api/v1/designs/${designId}/schematic/components/${encodeURIComponent(componentId)}/placement`,
      { method: "PUT", body: JSON.stringify(placement) }
    ),
  addSchematicComponent: (designId: string, catalogComponentId: string, pageId: string) =>
    request<DesignDetail>(`/api/v1/designs/${designId}/schematic/components`, {
      method: "POST",
      body: JSON.stringify({ catalog_component_id: catalogComponentId, page_id: pageId })
    }),
  removeSchematicComponent: (designId: string, componentId: string) =>
    request<DesignDetail>(
      `/api/v1/designs/${designId}/schematic/components/${encodeURIComponent(componentId)}`,
      { method: "DELETE" }
    ),

  verify: (id: string) =>
    request<{ design_id: string; verification: any; status: string }>(`/api/v1/designs/${id}/verify`, {
      method: "POST"
    }),

  generateReport: (id: string) =>
    request<{ design_id: string; report: any }>(`/api/v1/designs/${id}/generate-report`, { method: "POST" }),

  explain: (id: string, useAi = true) =>
    request<any>(`/api/v1/designs/${id}/explain?use_ai=${useAi}`, { method: "POST" }),

  approve: (id: string, payload: { decision: "Approved" | "Rejected" | "Archived"; reviewer_name: string; comments: string }) =>
    request<DesignDetail>(`/api/v1/designs/${id}/approve`, {
      method: "POST",
      body: JSON.stringify(payload)
    }),

  getHistory: (id: string) => request<any>(`/api/v1/designs/${id}/history`),
  getEvidencePassport: (id: string) => request<any>(`/api/v1/designs/${id}/evidence-passport`),

  getCatalog: (params?: { category?: string; manufacturer?: string; search?: string; track?: string }) => {
    const qs = new URLSearchParams();
    if (params?.category) qs.set("category", params.category);
    if (params?.manufacturer) qs.set("manufacturer", params.manufacturer);
    if (params?.search) qs.set("search", params.search);
    if (params?.track) qs.set("track", params.track);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<any>(`/api/v1/catalog${suffix}`);
  },

  getStandards: (track?: string) => request<any>(`/api/v1/standards${track ? `?track=${track}` : ""}`),
  getRules: (track?: string) => request<any>(`/api/v1/rules${track ? `?track=${track}` : ""}`),
  getCalculations: () => request<any>("/api/v1/calculations"),

  getLatestEvaluation: () => request<any>("/api/v1/evaluation/latest"),
  runEvaluation: (useAi = false) => request<any>(`/api/v1/evaluation/run?use_ai=${useAi}`, { method: "POST" }),
  runRule2DiffDemo: () => request<any>("/api/v1/rule2diff/demo"),

  reportHtmlUrl: (id: string) => `${BASE}/api/v1/designs/${id}/report/html`,
  reportPdfUrl: (id: string) => `${BASE}/api/v1/designs/${id}/report/pdf`
};
