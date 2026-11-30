"use client";

import { WifiOff } from "lucide-react";
import { Button } from "@/components/ui/Button";
import type { RealtimeStatus } from "@/lib/types";

export function ConnectionBanner({ status, error, onRetry }: { status: RealtimeStatus; error?: string | null; onRetry: () => void }) {
  if (status === "online") return null;
  return <div className={`connection-banner connection-${status}`} role="status" aria-live="polite"><WifiOff size={16} aria-hidden="true" /><span className="grow">{status === "connecting" ? "正在连接实时协作…" : status === "polling" ? "实时连接中断，正在重连；每 5 秒同步 authoritative snapshot。你的草稿已保留。" : "当前处于离线状态，草稿已保留。请检查连接后重试。"}{error ? ` ${error}` : ""}</span><Button size="sm" onClick={onRetry}>立即重连</Button></div>;
}
