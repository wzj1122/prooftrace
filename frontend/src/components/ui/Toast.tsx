"use client";

import { AlertCircle, CheckCircle2, Info, TriangleAlert, X } from "lucide-react";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { IconButton } from "./IconButton";

export type ToastVariant = "info" | "success" | "warning" | "error";
interface ToastItem { id: string; message: string; variant: ToastVariant; duration: number }
interface ToastOptions { variant?: ToastVariant; duration?: number }
interface ToastContextValue { toast: (message: string, options?: ToastOptions) => void; dismiss: (id: string) => void }
const ToastContext = createContext<ToastContextValue | null>(null);
const icons = { info: Info, success: CheckCircle2, warning: TriangleAlert, error: AlertCircle };

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const timers = useRef(new Map<string, ReturnType<typeof setTimeout>>());
  const dismiss = useCallback((id: string) => {
    setItems((current) => current.filter((item) => item.id !== id));
    const timer = timers.current.get(id);
    if (timer) clearTimeout(timer);
    timers.current.delete(id);
  }, []);
  const toast = useCallback((message: string, options: ToastOptions = {}) => {
    const id = globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random()}`;
    const item = { id, message, variant: options.variant ?? "info", duration: options.duration ?? 5000 };
    setItems((current) => [...current, item]);
    timers.current.set(id, setTimeout(() => dismiss(id), item.duration));
  }, [dismiss]);
  useEffect(() => () => { timers.current.forEach(clearTimeout); timers.current.clear(); }, []);
  const value = useMemo(() => ({ toast, dismiss }), [toast, dismiss]);
  return <ToastContext.Provider value={value}>{children}<div className="toast-root" role="status" aria-live="polite" aria-atomic="false">{items.map((item) => { const Icon = icons[item.variant]; return <div key={item.id} className={`toast toast-${item.variant}`} role={item.variant === "error" ? "alert" : undefined}><Icon className="ticon" size={16} aria-hidden="true" /><span>{item.message}</span><IconButton label="Dismiss notification" size="sm" onClick={() => dismiss(item.id)}><X size={14} aria-hidden="true" /></IconButton></div>; })}</div></ToastContext.Provider>;
}

export function useToast(): ToastContextValue {
  const context = useContext(ToastContext);
  if (!context) throw new Error("useToast must be used within ToastProvider");
  return context;
}
