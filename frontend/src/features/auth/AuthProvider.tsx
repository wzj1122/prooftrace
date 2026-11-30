"use client";

import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useToast } from "../../components/ui/Toast";
import { getSession, loginDemo, logout, type DemoMemberId } from "../../lib/auth";
import { AUTH_EXPIRED_EVENT, removeStoredSession } from "../../lib/authStorage";
import type { AuthSession } from "../../lib/types";

interface AuthContextValue {
  session: AuthSession | null;
  status: "loading" | "authenticated" | "anonymous";
  login: (memberId: DemoMemberId) => Promise<AuthSession>;
  signOut: () => Promise<void>;
}
const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [session, setSession] = useState<AuthSession | null>(null);
  const [ready, setReady] = useState(false);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    const frame = requestAnimationFrame(() => {
      if (!mounted.current) return;
      setSession(getSession());
      setReady(true);
    });
    const expire = () => {
      removeStoredSession();
      setSession(null);
      void queryClient.clear();
      toast("登录已过期，请重新选择演示成员。", { variant: "warning" });
    };
    window.addEventListener(AUTH_EXPIRED_EVENT, expire);
    return () => { mounted.current = false; cancelAnimationFrame(frame); window.removeEventListener(AUTH_EXPIRED_EVENT, expire); };
  }, [queryClient, toast]);

  useEffect(() => {
    if (!session) return;
    const remaining = Date.parse(session.expires_at) - Date.now();
    const timer = setTimeout(() => {
      if (!mounted.current) return;
      removeStoredSession();
      setSession(null);
      void queryClient.clear();
      toast("登录已过期，请重新选择演示成员。", { variant: "warning" });
    }, Math.max(0, Math.min(remaining, 2_147_483_647)));
    return () => clearTimeout(timer);
  }, [session, queryClient, toast]);

  const login = useCallback(async (memberId: DemoMemberId) => {
    const next = await loginDemo(memberId);
    if (mounted.current) setSession(next);
    void queryClient.clear();
    return next;
  }, [queryClient]);
  const signOut = useCallback(async () => {
    await logout();
    if (mounted.current) setSession(null);
    void queryClient.clear();
  }, [queryClient]);
  const value = useMemo<AuthContextValue>(() => ({ session, status: ready ? session ? "authenticated" : "anonymous" : "loading", login, signOut }), [session, ready, login, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used within AuthProvider");
  return context;
}
