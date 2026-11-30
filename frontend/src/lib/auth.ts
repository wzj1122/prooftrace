import { apiRequest } from "./api";
import { getStoredSession, getStoredToken, removeStoredSession, storeSession } from "./authStorage";
import type { AuthSession } from "./types";

export const DEMO_MEMBERS = [
  { member_id: "user_lin", name: "林岚", role: "Owner", color: "#355CFF" },
  { member_id: "user_zhou", name: "周予", role: "Editor", color: "#16865C" },
  { member_id: "user_chen", name: "陈老师", role: "Viewer", color: "#8A5700" },
] as const;
export type DemoMemberId = typeof DEMO_MEMBERS[number]["member_id"];
export const AUTH_STORAGE_KEY = "prooftrace.auth";

export function isDemoMember(value: string): value is DemoMemberId {
  return DEMO_MEMBERS.some((member) => member.member_id === value);
}

export function getSession(): AuthSession | null {
  return getStoredSession();
}

export const getToken = (): string | null => getSession()?.access_token ?? null;
export function saveSession(session: AuthSession): AuthSession {
  // Demo sessions never exceed one hour, even if a server response requests more.
  const serverExpiry = Date.parse(session.expires_at) || Date.now() + 60 * 60_000;
  const expiresAt = new Date(Math.min(serverExpiry, Date.now() + 60 * 60_000)).toISOString();
  const bounded = { ...session, expires_at: expiresAt };
  storeSession(bounded);
  return bounded;
}

export async function loginDemo(memberId: string): Promise<AuthSession> {
  if (!isDemoMember(memberId)) throw new Error("Unknown demo member");
  const session = await apiRequest<AuthSession>("/auth/demo-login", { method: "POST", body: { member_id: memberId } });
  return saveSession(session);
}

export async function logout(): Promise<void> {
  const token = getStoredToken();
  try {
    if (token) await apiRequest("/auth/logout", { method: "POST", headers: { Authorization: `Bearer ${token}` } });
  } catch {
    // Logout is best-effort on the server; local credentials must always be removed.
  } finally {
    removeStoredSession();
    if (typeof window !== "undefined") window.dispatchEvent(new Event("prooftrace:auth-changed"));
  }
}

export function clearSession(): void {
  removeStoredSession();
}
