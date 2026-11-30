import type { AuthSession } from "./types";

export const AUTH_STORAGE_KEY = "prooftrace.auth";
export const AUTH_EXPIRED_EVENT = "prooftrace:unauthorized";

function readStoredSession(): AuthSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem(AUTH_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as AuthSession) : null;
  } catch {
    return null;
  }
}

function jwtExpiry(token: string): number | null {
  try {
    const part = token.split(".")[1];
    if (!part) return null;
    const normalized = part.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(part.length / 4) * 4, "=");
    const payload = JSON.parse(atob(normalized)) as { exp?: unknown };
    return typeof payload.exp === "number" ? payload.exp * 1000 : null;
  } catch {
    return null;
  }
}

export function getStoredSession(): AuthSession | null {
  const session = readStoredSession();
  if (!session) return null;
  const expiry = Math.min(Date.parse(session.expires_at) || Infinity, jwtExpiry(session.access_token) ?? Infinity);
  if (!session.access_token || !Number.isFinite(expiry) || expiry <= Date.now()) {
    removeStoredSession(true);
    return null;
  }
  return session;
}

export function getStoredToken(): string | null {
  const token = readStoredSession()?.access_token;
  return typeof token === "string" && token ? token : null;
}

export function storeSession(session: AuthSession): void {
  if (typeof window !== "undefined") window.sessionStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session));
}

export function removeStoredSession(notify = false): void {
  if (typeof window === "undefined") return;
  window.sessionStorage.removeItem(AUTH_STORAGE_KEY);
  if (notify) window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
}
