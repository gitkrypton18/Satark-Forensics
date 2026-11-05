/**
 * Satark API client.
 *
 * Requests go to a same-origin `/api/v1` path that Next.js proxies to the FastAPI backend (see
 * next.config.ts), so the browser needs no CORS and no baked-in backend URL.
 *
 * Authentication is an HTTP-only, same-site session cookie set by the server: this code never sees
 * or stores the token, so a script injected into the page cannot steal it. Because the browser sends
 * the cookie automatically, every state-changing request also carries a custom header that a
 * cross-site page cannot add.
 */

export type RiskLevel = "high" | "medium" | "low" | "insufficient_evidence";
export type TextKind = "message" | "url" | "email" | "transcript";
export type JobStatus = "queued" | "running" | "succeeded" | "failed";
export type Role = "admin" | "analyst";

export interface AuthUser {
  username: string;
  role: Role;
}

export interface Signal {
  code: string;
  source: string;
  text: string;
  strength: "strong" | "moderate" | "weak";
  family: string;
}

export interface RiskAssessment {
  risk_level: RiskLevel;
  reasons: string[];
  signals: Signal[];
  limitations: string[];
  calibrated: boolean;
  basis: string;
}

export interface Indicator {
  type: string;
  value: string;
  normalized?: string;
}

export interface Prediction {
  label: string;
  scores: Record<string, number>;
}

export interface ModelOutput {
  model_version?: string;
  predictions: Prediction[];
}

export interface QrCode {
  kind: string;
  payload: string;
  page?: number;
  parsed?: { payee?: string | null; name?: string | null; amount?: string | null; note?: string | null };
}

export interface HeaderFlag {
  code: string;
  detail: string;
}

export interface MailAddress {
  display_name: string;
  address: string;
  domain: string;
}

export interface EmailHeaders {
  from: MailAddress[];
  reply_to: MailAddress[];
  return_path: MailAddress[];
  message_id: string;
  date: string;
  received_hops_total: number;
  received: { from: string; by: string; ips: string[]; timestamp: string }[];
  authentication_results: { authserv: string; results: { method: string; result: string }[] }[];
  dkim_signatures: { domain: string; selector: string }[];
  flags: HeaderFlag[];
  verification: { status: string; note: string };
}

export interface NetworkCheck {
  url: string;
  status: "ok" | "blocked" | "unavailable";
  reason?: string;
  final_url: string | null;
  flags: string[];
  hops: { url: string; ip: string; status: number | null; tls: { valid: boolean; error?: string } | null }[];
}

export interface NetworkChecks {
  status: string;
  reason?: string;
  results: NetworkCheck[];
  skipped?: number;
}

export interface AnalysisResult {
  kind: string;
  assessment_status: string;
  verdict: string;
  safety_notice: string;
  review_required: boolean;
  risk_assessment: RiskAssessment;
  warnings: string[];
  observed_indicators?: Indicator[];
  network_checks?: NetworkChecks;
  media?: {
    text: string; method: string; file_name?: string; file_sha256?: string; pages?: number; text_source?: string;
    qr?: { status: string; reason?: string; codes: QrCode[]; truncated?: boolean };
    headers?: EmailHeaders;
  };
  language_identification?: { predictions?: { status: string; language?: string; candidates?: { language: string; score: number }[] }[] };
  reputation?: { sources?: Record<string, { status: string; reason?: string; freshness?: string }>; results?: { url: string; status: string }[] };
  components?: Record<string, unknown>;
}

export interface Job {
  id: string;
  status: JobStatus;
  attempts: number;
  error: string | null;
  owner?: string;
  created_at: string;
  updated_at: string;
  started_at: string | null;
  finished_at: string | null;
  result: AnalysisResult | null;
  /** Present for file jobs: the original upload, served only to its owner and administrators. */
  evidence?: { kind: string; url: string };
  /** Present when an authenticated Android notification event created this job. */
  device_event?: {
    source_app?: string;
    event_id?: string;
    device_event_at_ms?: number;
    detection_latency_ms?: number;
  };
}

export interface AuditEntry {
  id: number;
  at: string;
  actor: string | null;
  action: string;
  detail: Record<string, unknown>;
  ip: string | null;
}

export interface JobSummary {
  id: string;
  status: JobStatus;
  owner: string | null;
  created_at: string;
  finished_at: string | null;
  kind: string | null;
  risk_level: RiskLevel | null;
  scam_type?: string | null;
  source?: string;
  indicator_count?: number;
  decision?: DecisionValue | null;
}

export type DecisionValue = "confirmed_fraud" | "suspicious" | "not_fraud" | "needs_more_information";

export interface Decision {
  id: string;
  actor: string;
  decision: DecisionValue;
  note: string;
  created_at: string;
}

export interface RelatedJob {
  id: string;
  status: JobStatus;
  owner: string | null;
  created_at: string;
  kind: string | null;
  risk_level: RiskLevel | null;
  decision: DecisionValue | null;
  shared: { type: string; value: string }[];
}

export interface Related {
  related: RelatedJob[];
  cases: { id: string; title: string; status: string }[];
  meaning: string;
}

export interface CaseSummary {
  id: string;
  owner: string;
  title: string;
  status: "open" | "closed";
  created_at: string;
  updated_at: string;
  job_count: number;
}

export interface CaseDetail extends Omit<CaseSummary, "job_count"> {
  jobs: { id: string; status: JobStatus; owner: string | null; created_at: string; kind: string | null; risk_level: RiskLevel | null; decision: DecisionValue | null }[];
}

export interface PublicCheck {
  level: RiskLevel;
  reasons: string[];
  score?: number | null;
  recommended_action?: string | null;
  checks?: { label: string; status: "ok" | "note" | "warn"; detail: string }[];
  trusted_owner?: string | null;
  scam_type: string | null;
  kind: string | null;
  indicators: { type: string; value: string }[];
  qr_codes: { kind: string; payload: string }[];
  header_flags: string[];
  limitations: string[];
  review_required: boolean;
  stored: false;
}

export interface GraphNode {
  id: string;
  kind: "job" | "case" | "report" | "url" | "email" | "phone" | "upi" | "file" | string;
  label: string;
  degree: number;
  risk?: RiskLevel;
  decision?: DecisionValue | null;
  scam_type?: string | null;
  status?: string;
  jobs?: number;
  hop?: number;
  role?: string;
  suspicion?: string;
}
export interface GraphEdge { source: string; target: string; weight: number }
export interface GraphData { nodes: GraphNode[]; edges: GraphEdge[]; truncated?: boolean }
export interface CampaignCandidate {
  id: string;
  status: "proposed";
  size: number;
  items: string[];
  shared_indicators: GraphNode[];
  risk_levels: Record<string, number>;
  decisions: Record<string, number>;
  scam_types: Record<string, number>;
  reasons: string[];
  needs: string;
}
export interface GraphOverview {
  summary: { nodes: number; edges: number; by_kind: Record<string, number>; indicators_reused: number };
  hubs: (GraphNode & { analyses: number })[];
  campaigns: CampaignCandidate[];
  graph: GraphData;
  scope: "mine" | "all";
  meaning: string;
}
export interface InsightOverview {
  generated_at: string;
  period_days: number;
  scope: "mine" | "all";
  kpis: {
    analyses: number; by_level: Record<RiskLevel, number>; in_progress: number; open_cases: number; decided: number;
    confirmed_fraud: number; reused_indicators: number; reports_new: number | null;
  };
  trend: ({ day: string } & Record<RiskLevel, number>)[];
  heatmap: { cells: number[][]; max: number; timezone: string };
  scam_types: { label: string; count: number; high: number }[];
  sources: { source: string; count: number }[];
  decisions: Record<string, number>;
  reports: { by_status: Record<string, number>; by_channel: { channel: string; count: number }[]; reporting_a_loss: number; total: number } | null;
  hubs: (GraphNode & { analyses: number })[];
  campaigns: {
    id: string; status: "proposed"; analyses: number; reports: number; first_seen: string | null; last_seen: string | null;
    dominant_type: string | null; risk_levels: Record<string, number>; decisions: Record<string, number>;
    indicators: { kind: string; label: string; analyses: number }[]; needs: string;
  }[];
  meaning: string;
}
export interface GraphTree extends GraphData {
  found: boolean;
  root: string;
  depth?: number;
  narrative: string | null;
  annotated: boolean;
  llm?: { provider: string; model: string };
}
export interface CopilotAnswer {
  question: string;
  language: "en" | "hi" | "gu";
  intent: string;
  answer: string;
  records: Record<string, unknown>[];
  citations: { type: string; id: string; label?: string }[];
  unknown: string[];
  tree_entity: string | null;
  /** Present when the answer is about one item: what is stored, what is only inferred, and what is missing. */
  briefing?: { verified: string[]; inferred: string[]; missing: string[] };
  mode: "rules" | "llm";
  llm?: { provider: string; model: string; error: string; latency_ms: number };
  suggestions: string[];
}
export interface BulkResult { case_id: string; title: string; accepted: number; skipped: { row: number; reason: string }[]; skipped_count: number; job_ids: string[] }
export interface HelpAnswer { matched: boolean; score: number; answer: string; matched_question?: string; source: string | null }

export type ReportStatus = "new" | "reviewing" | "forwarded" | "closed";

export interface ReportInput {
  consent: true;
  kind: string | null;
  risk_level: string | null;
  scam_type: string | null;
  incident_when: string;
  channel: string;
  amount_lost: string;
  details: string;
  indicators: string[];
  contact: string;
  reporter_type?: string;
}

export interface CitizenReport extends Omit<ReportInput, "consent"> {
  id: number;
  reference: string;
  created_at: string;
  status: ReportStatus;
  admin_note: string;
  updated_at: string;
}

export interface TrackedReport {
  reference: string;
  status: ReportStatus;
  received_at: string;
  updated_at: string;
}

export type AdvisorySeverity = "info" | "warning" | "urgent";
export interface Advisory {
  id: number;
  created_at: string;
  severity: AdvisorySeverity;
  title: string;
  body: string;
  translations: Partial<Record<"hi" | "gu", { title: string; body: string }>>;
  created_by?: string;
  active?: boolean;
}
export interface AdvisoryInput {
  severity: AdvisorySeverity;
  title: string;
  body: string;
  hi?: { title: string; body: string };
  gu?: { title: string; body: string };
}

export interface ReportTrends {
  weeks: number;
  total: number;
  reports_with_a_loss_stated: number;
  by_scam_type: { label: string; count: number }[];
  by_channel: { label: string; count: number }[];
  by_reporter_type: { label: string; count: number }[];
  by_status: Partial<Record<ReportStatus, number>>;
  weekly: { week: string; count: number }[];
  average_hours_to_first_update: number | null;
  updated_reports: number;
  note: string;
}

export interface PublicUsage {
  reports_by_status?: Partial<Record<ReportStatus, number>>;
  days: number;
  checks: number;
  reports_opened: number;
  reports_copied: number;
  by_level: Partial<Record<RiskLevel, number>>;
  by_kind: Record<string, number>;
  top_scam_types: { type: string; count: number }[];
  daily_checks: { day: string; count: number }[];
  note: string;
}

export interface ManagedUser extends AuthUser {
  disabled: boolean;
  created_at: string;
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

function base(): string {
  return (process.env.NEXT_PUBLIC_API_BASE_URL || "/api/v1").replace(/\/+$/, "");
}

/** Calls whose 401 is an expected answer (not signed in / wrong password), not a lost session. */
const EXPECTED_401 = new Set(["/auth/login", "/auth/register", "/auth/me", "/auth/logout"]);
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

const STATUS_TEXT: Record<number, string> = {
  401: "Your session has ended. Please sign in again.",
  403: "You are not allowed to do that.",
  404: "Not found.",
  413: "That input is too large.",
  415: "That file type is not supported.",
  429: "Too many requests. Wait a moment and try again.",
  502: "An analysis component failed.",
  503: "The service is not ready. Try again shortly.",
};

async function request<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, headers, ...rest } = init;
  const merged = new Headers(headers);
  merged.set("Accept", "application/json");
  if (json !== undefined) merged.set("Content-Type", "application/json");
  if (!SAFE_METHODS.has((rest.method ?? "GET").toUpperCase())) merged.set("X-Satark-CSRF", "1");

  let response: Response;
  try {
    response = await fetch(`${base()}${path}`, {
      ...rest,
      credentials: "same-origin",
      headers: merged,
      body: json !== undefined ? JSON.stringify(json) : rest.body,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "Cannot reach the server. Is the backend running?");
  }

  if (!response.ok) {
    let detail = "";
    try {
      const data = await response.json();
      if (typeof data.detail === "string") detail = data.detail;
    } catch {
      /* non-JSON error body */
    }
    // A 401 on an ordinary call means the session ended (expired, signed out elsewhere, or revoked).
    if (response.status === 401 && !EXPECTED_401.has(path) && typeof window !== "undefined") {
      window.dispatchEvent(new Event("api:401"));
    }
    throw new ApiError(response.status, detail || STATUS_TEXT[response.status] || `Request failed (${response.status}).`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

interface SessionResponse {
  user: AuthUser;
}

export const api = {
  // --- authentication
  login: (username: string, password: string) =>
    request<SessionResponse>("/auth/login", { method: "POST", json: { username, password } }),
  register: (username: string, password: string) =>
    request<SessionResponse>("/auth/register", { method: "POST", json: { username, password } }),
  me: async () => ({ user: await request<AuthUser>("/auth/me") }),
  logout: () => request<void>("/auth/logout", { method: "POST" }),
  changePassword: (current_password: string, new_password: string) =>
    request<SessionResponse>("/auth/change-password", { method: "POST", json: { current_password, new_password } }),

  // --- administrator
  listUsers: () => request<ManagedUser[]>("/auth/users"),
  createUser: (username: string, password: string, role: Role) =>
    request<AuthUser>("/auth/users", { method: "POST", json: { username, password, role } }),
  setUserDisabled: (username: string, disabled: boolean) =>
    request<{ username: string; disabled: boolean }>(
      `/auth/users/${encodeURIComponent(username)}/${disabled ? "disable" : "enable"}`, { method: "POST" }),

  // --- analysis (always a background job; the idempotency key makes a retried click safe)
  // networkChecks opts in to header-only link checks (redirects, certificate); the server may still have them off.
  submitText: (kind: TextKind, text: string, idempotencyKey: string, networkChecks = false) =>
    request<{ id: string; status: JobStatus }>("/jobs", {
      method: "POST", json: { kind, text, ...(networkChecks ? { network_checks: true } : {}) },
      headers: { "Idempotency-Key": idempotencyKey } }),
  submitFile: (file: File, idempotencyKey: string, networkChecks = false) => {
    const form = new FormData();
    form.append("file", file);
    if (networkChecks) form.append("network_checks", "true");
    return request<{ id: string; status: JobStatus }>("/jobs", {
      method: "POST", body: form, headers: { "Idempotency-Key": idempotencyKey } });
  },
  job: (id: string, signal?: AbortSignal) => request<Job>(`/jobs/${id}`, { signal }),
  jobs: (limit = 50) => request<JobSummary[]>(`/jobs?limit=${limit}`),
  deleteJob: (id: string) => request<void>(`/jobs/${id}`, { method: "DELETE" }),

  // --- analyst workflow: decisions, related evidence, cases
  decisions: (jobId: string) => request<Decision[]>(`/jobs/${jobId}/decisions`),
  addDecision: (jobId: string, decision: DecisionValue, note: string) =>
    request<Decision>(`/jobs/${jobId}/decisions`, { method: "POST", json: { decision, note } }),
  related: (jobId: string) => request<Related>(`/jobs/${jobId}/related`),
  cases: () => request<CaseSummary[]>("/cases"),
  createCase: (title: string) => request<CaseSummary>("/cases", { method: "POST", json: { title } }),
  getCase: (id: string) => request<CaseDetail>(`/cases/${id}`),
  updateCase: (id: string, change: { title?: string; status?: "open" | "closed" }) =>
    request<CaseDetail>(`/cases/${id}`, { method: "PATCH", json: change }),
  deleteCase: (id: string) => request<void>(`/cases/${id}`, { method: "DELETE" }),
  addToCase: (caseId: string, jobId: string) =>
    request<CaseDetail>(`/cases/${caseId}/jobs`, { method: "POST", json: { job_id: jobId } }),
  removeFromCase: (caseId: string, jobId: string) => request<void>(`/cases/${caseId}/jobs/${jobId}`, { method: "DELETE" }),

  // --- public Check page (no sign-in, nothing stored)
  publicCheck: (kind: TextKind, text: string, signal?: AbortSignal) => request<PublicCheck>("/public/check", { method: "POST", json: { kind, text }, signal }),
  publicCheckFile: (file: File, signal?: AbortSignal) => {
    const form = new FormData();
    form.append("file", file);
    return request<PublicCheck>("/public/check", { method: "POST", body: form, signal });
  },
  publicLookup: (kind: "phone" | "sender" | "upi", value: string, claim: string) =>
    request<PublicCheck & { shown_as: string }>("/public/lookup", { method: "POST", json: { kind, value, claim } }),
  publicEvent: (event: "report_opened" | "report_copied", check: Pick<PublicCheck, "kind" | "level" | "scam_type">) =>
    request<void>("/public/event", { method: "POST", json: { event, kind: check.kind, risk_level: check.level, scam_type: check.scam_type } }).catch(() => undefined),
  sendReport: (report: ReportInput) => request<{ reference: string; notice: string }>("/public/report", { method: "POST", json: report }),
  reports: (status?: string) => request<CitizenReport[]>(`/reports${status ? `?status=${status}` : ""}`),
  updateReport: (id: number, change: { status?: ReportStatus; admin_note?: string }) =>
    request<{ id: number; status: ReportStatus | null }>(`/reports/${id}`, { method: "PATCH", json: change }),
  publicHelp: (question: string, language: "en" | "hi" | "gu") => request<HelpAnswer>("/public/help", { method: "POST", json: { question, language } }),
  publicHelpSuggestions: (language: "en" | "hi" | "gu") => request<string[]>(`/public/help/suggestions?language=${language}`),
  graphOverview: (scope: "mine" | "all" = "mine") => request<GraphOverview>(`/graph/overview?scope=${scope}`),
  insightOverview: (scope: "mine" | "all" = "mine") => request<InsightOverview>(`/insight/overview?scope=${scope}`),
  graphEgo: (entity: string, depth = 2, scope: "mine" | "all" = "mine") =>
    request<GraphData & { found: boolean; root: string }>(`/graph/ego?entity=${encodeURIComponent(entity)}&depth=${depth}&scope=${scope}`),
  graphTree: (entity: string, depth = 2) => request<GraphTree>("/graph/tree", { method: "POST", json: { entity, depth } }),
  copilotQuery: (question: string, language: "en" | "hi" | "gu" = "en", context?: string) =>
    request<CopilotAnswer>("/copilot/query", { method: "POST", json: { question, language, ...(context ? { context } : {}) } }),
  copilotStatus: () => request<{ llm_enabled: boolean; providers: string[]; usage: Record<string, unknown>; note: string }>("/copilot/status"),
  copilotForget: () => request<void>("/copilot/memory", { method: "DELETE" }),
  bulkIngest: (file: File, title?: string) => {
    const form = new FormData();
    form.append("file", file);
    if (title) form.append("title", title);
    return request<BulkResult>("/ingest/bulk", { method: "POST", body: form });
  },
  publicUsage: (days = 30) => request<PublicUsage>(`/stats/public-usage?days=${days}`),
  trackReport: (reference: string) => request<TrackedReport>(`/public/report/${encodeURIComponent(reference.trim())}`),
  publicAdvisories: () => request<Advisory[]>("/public/advisories"),
  advisories: () => request<Advisory[]>("/advisories"),
  createAdvisory: (input: AdvisoryInput) => request<{ id: number }>("/advisories", { method: "POST", json: input }),
  setAdvisoryActive: (id: number, active: boolean) => request<{ id: number; active: boolean }>(`/advisories/${id}`, { method: "PATCH", json: { active } }),
  deleteAdvisory: (id: number) => request<void>(`/advisories/${id}`, { method: "DELETE" }),
  reportTrends: (weeks = 12) => request<ReportTrends>(`/stats/report-trends?weeks=${weeks}`),

  // --- administrator: audit trail
  audit: (limit = 100, actor?: string, action?: string) => {
    const query = new URLSearchParams({ limit: String(limit) });
    if (actor) query.set("actor", actor);
    if (action) query.set("action", action);
    return request<AuditEntry[]>(`/audit?${query}`);
  },
};

export interface Health {
  status: string;
  checks?: Record<string, { ok: boolean; detail: string }>;
}

/** Unauthenticated readiness probe. A 503 still carries a useful body. */
export async function fetchHealth(): Promise<Health | null> {
  try {
    const response = await fetch(`${base()}/health/ready`, { headers: { Accept: "application/json" }, cache: "no-store" });
    return (await response.json()) as Health;
  } catch {
    return null;
  }
}

/** True when this deployment runs on synthetic demonstration data (the interface then says so on every page). */
export async function fetchDemoMode(): Promise<boolean> {
  try {
    const response = await fetch(`${base()}/health/live`, { headers: { Accept: "application/json" }, cache: "no-store" });
    return Boolean(((await response.json()) as { demo_mode?: boolean }).demo_mode);
  } catch {
    return false;
  }
}

export function isUnauthorized(err: unknown): boolean {
  return err instanceof ApiError && err.status === 401;
}

export const ACCEPTED_FILES = ".png,.jpg,.jpeg,.pdf,.eml,.wav,.mp3";
