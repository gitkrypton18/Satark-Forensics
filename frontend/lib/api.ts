/**
 * Satark API client.
 *
 * Requests go to a same-origin `/api/v1` path that Next.js proxies to the FastAPI
 * backend (see next.config.ts), so the browser never needs CORS or a baked-in
 * backend URL. Set NEXT_PUBLIC_API_BASE_URL only to call a backend directly.
 * The bearer token is attached to every call; a 401 clears the session.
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

export interface AnalysisResult {
  kind: string;
  assessment_status: string;
  verdict: string;
  safety_notice: string;
  review_required: boolean;
  risk_assessment: RiskAssessment;
  warnings: string[];
  observed_indicators?: Indicator[];
  media?: { text: string; method: string; file_name?: string; file_sha256?: string; pages?: number };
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
}

export interface JobSummary {
  id: string;
  status: JobStatus;
  owner: string | null;
  created_at: string;
  finished_at: string | null;
  kind: string | null;
  risk_level: RiskLevel | null;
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

const TOKEN_KEY = "backend_token";

function base(): string {
  return (process.env.NEXT_PUBLIC_API_BASE_URL || "/api/v1").replace(/\/+$/, "");
}

function token(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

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

async function request<T>(path: string, init: RequestInit & { json?: unknown; auth?: boolean } = {}): Promise<T> {
  const { json, auth = true, headers, ...rest } = init;
  const merged = new Headers(headers);
  merged.set("Accept", "application/json");
  if (json !== undefined) merged.set("Content-Type", "application/json");
  const bearer = auth ? token() : null;
  if (bearer) merged.set("Authorization", `Bearer ${bearer}`);

  let response: Response;
  try {
    response = await fetch(`${base()}${path}`, {
      ...rest,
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
    // A 401 on a signed-in call means the token ended; the login call itself reports bad credentials.
    if (response.status === 401 && auth && bearer && typeof window !== "undefined") {
      window.dispatchEvent(new Event("api:401"));
    }
    throw new ApiError(response.status, detail || STATUS_TEXT[response.status] || `Request failed (${response.status}).`);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

interface TokenResponse {
  access_token: string;
  user: AuthUser;
}

export const api = {
  // --- authentication
  login: (username: string, password: string) =>
    request<TokenResponse>("/auth/login", { method: "POST", json: { username, password }, auth: false }),
  register: (username: string, password: string) =>
    request<TokenResponse>("/auth/register", { method: "POST", json: { username, password }, auth: false }),
  me: async () => ({ user: await request<AuthUser>("/auth/me") }),
  logout: () => request<void>("/auth/logout", { method: "POST" }),
  changePassword: (current_password: string, new_password: string) =>
    request<TokenResponse>("/auth/change-password", { method: "POST", json: { current_password, new_password } }),

  // --- administrator
  listUsers: () => request<ManagedUser[]>("/auth/users"),
  createUser: (username: string, password: string, role: Role) =>
    request<AuthUser>("/auth/users", { method: "POST", json: { username, password, role } }),
  setUserDisabled: (username: string, disabled: boolean) =>
    request<{ username: string; disabled: boolean }>(
      `/auth/users/${encodeURIComponent(username)}/${disabled ? "disable" : "enable"}`, { method: "POST" }),

  // --- analysis (always a background job; the idempotency key makes a retried click safe)
  submitText: (kind: TextKind, text: string, idempotencyKey: string) =>
    request<{ id: string; status: JobStatus }>("/jobs", {
      method: "POST", json: { kind, text }, headers: { "Idempotency-Key": idempotencyKey } }),
  submitFile: (file: File, idempotencyKey: string) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ id: string; status: JobStatus }>("/jobs", {
      method: "POST", body: form, headers: { "Idempotency-Key": idempotencyKey } });
  },
  job: (id: string, signal?: AbortSignal) => request<Job>(`/jobs/${id}`, { signal }),
  jobs: (limit = 50) => request<JobSummary[]>(`/jobs?limit=${limit}`),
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

export function isUnauthorized(err: unknown): boolean {
  return err instanceof ApiError && err.status === 401;
}

export const ACCEPTED_FILES = ".png,.jpg,.jpeg,.pdf,.eml,.wav,.mp3";
