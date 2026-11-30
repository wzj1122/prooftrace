import { getStoredSession, removeStoredSession } from "./authStorage";

const API_BASE_URL = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "/v1").replace(/\/$/, "");

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly traceId?: string;
  readonly details?: Record<string, unknown>;

  constructor(message: string, status: number, code = "NETWORK_ERROR", traceId?: string, details?: Record<string, unknown>) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.traceId = traceId;
    this.details = details;
  }
}

interface ErrorBody { code?: unknown; message?: unknown; trace_id?: unknown; details?: unknown }
const asRecord = (value: unknown): Record<string, unknown> | null => typeof value === "object" && value !== null ? value as Record<string, unknown> : null;

async function parseError(response: Response): Promise<ApiError> {
  let body: unknown;
  try { body = await response.json(); } catch { body = null; }
  const root = asRecord(body);
  const nested = asRecord(root?.error);
  const error = (nested ?? root) as ErrorBody | null;
  const fallback = `Request failed with status ${response.status}`;
  return new ApiError(
    typeof error?.message === "string" ? error.message : fallback,
    response.status,
    typeof error?.code === "string" ? error.code : response.status === 401 ? "UNAUTHORIZED" : "HTTP_ERROR",
    typeof error?.trace_id === "string" ? error.trace_id : undefined,
    asRecord(error?.details) ?? undefined,
  );
}

export function idempotencyKey(): string {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export function getIfMatch(version: number | string): string {
  const value = String(version);
  return value.startsWith('"') || value.startsWith("W/") ? value : `"${value}"`;
}

export function apiUrl(path: string): string {
  if (!path.startsWith("/") || path.startsWith("//") || path.includes("\\")) throw new Error("API paths must be relative to the configured API base");
  const origin = new URL(API_BASE_URL, window.location.origin).origin;
  return `${origin}${new URL(path, window.location.origin).pathname}`;
}

export interface ApiRequestInit extends Omit<RequestInit, "body"> { body?: unknown }

export async function apiRequest<T>(path: string, init: ApiRequestInit = {}): Promise<T> {
  if (/^https?:\/\//i.test(path)) throw new Error("API paths must be relative to the configured API base");
  const headers = new Headers(init.headers);
  if (!headers.has("Authorization")) {
    const session = getStoredSession();
    if (session?.access_token) headers.set("Authorization", `Bearer ${session.access_token}`);
  }
  if (init.body !== undefined && !(init.body instanceof FormData) && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers, body: init.body === undefined || init.body instanceof FormData ? init.body as BodyInit | undefined : JSON.stringify(init.body) });
  } catch {
    throw new ApiError("Unable to reach ProofTrace. Check your connection and try again.", 0);
  }
  if (response.status === 401) removeStoredSession(true);
  if (!response.ok) throw await parseError(response);
  if (response.status === 204) return undefined as T;
  const text = await response.text();
  return (text ? JSON.parse(text) : undefined) as T;
}

export async function downloadBlob(path: string, fallbackFilename = "download"): Promise<{ blob: Blob; filename: string }> {
  if (/^https?:\/\//i.test(path)) throw new Error("API paths must be relative to the configured API base");
  const token = getStoredSession()?.access_token;
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { headers: token ? { Authorization: `Bearer ${token}` } : undefined });
  } catch {
    throw new ApiError("Unable to reach ProofTrace. Check your connection and try again.", 0);
  }
  if (response.status === 401) removeStoredSession(true);
  if (!response.ok) throw await parseError(response);
  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const extended = disposition.match(/filename\*\s*=\s*(?:UTF-8'')?([^;]+)/i)?.[1]?.trim().replace(/^"|"$/g, "");
  const regular = disposition.match(/filename\s*=\s*(?:"([^"]+)"|([^;]+))/i);
  const rawName = extended ?? regular?.[1] ?? regular?.[2]?.trim();
  let filename = fallbackFilename;
  if (rawName) {
    try { filename = decodeURIComponent(rawName).split(/[\\/]/).pop() || fallbackFilename; } catch { /* Keep the safe fallback for malformed header values. */ }
  }
  return { blob, filename };
}
