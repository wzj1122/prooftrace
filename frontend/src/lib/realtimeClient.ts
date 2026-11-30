"use client";

import { useQuery } from "@tanstack/react-query";
import type { QueryClient, QueryKey } from "@tanstack/react-query";
import { queryKeys } from "./queryKeys";
import type { RealtimeEvent, RealtimeStatus } from "./types";

const WS_BASE_URL = (process.env.NEXT_PUBLIC_WS_BASE_URL ?? "/v1/ws").replace(/\/$/, "");

export interface RealtimeClientOptions {
  sessionId: string;
  getTicket: () => Promise<string>;
  getSnapshot: () => Promise<unknown>;
  onEvent: (event: RealtimeEvent) => void;
  onStatus?: (status: RealtimeStatus, error?: unknown) => void;
  socketFactory?: (url: string) => WebSocket;
  initialReconnectMs?: number;
  maxReconnectMs?: number;
  heartbeatTimeoutMs?: number;
}

export interface RealtimeClient {
  connect: () => Promise<void>;
  stop: () => void;
  readonly status: RealtimeStatus;
}

export function createRealtimeClient(options: RealtimeClientOptions): RealtimeClient {
  const initialDelay = options.initialReconnectMs ?? 1000;
  const maxDelay = options.maxReconnectMs ?? 30_000;
  const heartbeatTimeout = options.heartbeatTimeoutMs ?? 20_000;
  const seen = new Set<string>();
  const seenOrder: string[] = [];
  let socket: WebSocket | null = null;
  let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  let heartbeatTimer: ReturnType<typeof setTimeout> | null = null;
  let attempt = 0;
  let stopped = false;
  let connecting = false;
  let currentStatus: RealtimeStatus = "offline";
  const setStatus = (status: RealtimeStatus, error?: unknown) => { currentStatus = status; if (error === undefined) options.onStatus?.(status); else options.onStatus?.(status, error); };
  const clearHeartbeat = () => {
    if (heartbeatTimer) clearTimeout(heartbeatTimer);
    heartbeatTimer = null;
  };
  const watchHeartbeat = (active: WebSocket) => {
    clearHeartbeat();
    heartbeatTimer = setTimeout(() => {
      if (socket !== active || stopped) return;
      active.close();
    }, heartbeatTimeout);
  };
  const scheduleReconnect = () => {
    if (stopped || reconnectTimer) return;
    setStatus("polling");
    const delay = Math.min(initialDelay * 2 ** attempt, maxDelay);
    attempt++;
    reconnectTimer = setTimeout(() => { reconnectTimer = null; void connect(); }, delay);
  };
  const handleEvent = (raw: unknown) => {
    if (typeof raw !== "object" || raw === null) return;
    const event = raw as Partial<RealtimeEvent>;
    if (typeof event.event_id !== "string" || typeof event.type !== "string" || event.session_id !== options.sessionId) return;
    if (typeof event.sequence !== "number" || !Number.isInteger(event.sequence) || event.sequence < 0) return;
    if (typeof event.occurred_at !== "string" || !("actor_id" in event) || (event.actor_id !== null && typeof event.actor_id !== "string")) return;
    if (typeof event.payload !== "object" || event.payload === null || Array.isArray(event.payload)) return;
    if (seen.has(event.event_id)) return;
    seen.add(event.event_id);
    seenOrder.push(event.event_id);
    if (seenOrder.length > 10_000) {
      const oldest = seenOrder.shift();
      if (oldest) seen.delete(oldest);
    }
    options.onEvent(event as RealtimeEvent);
  };
  const connect = async (): Promise<void> => {
    if (stopped || connecting) return;
    connecting = true;
    setStatus("connecting");
    try {
      const ticket = await options.getTicket();
      if (stopped) return;
      // Snapshot first closes the gap between the last event and this connection.
      try { await options.getSnapshot(); } catch { /* The socket can still recover newer events. */ }
      if (stopped) return;
      const url = `${WS_BASE_URL}/review/${encodeURIComponent(options.sessionId)}?ticket=${encodeURIComponent(ticket)}`;
      const factory = options.socketFactory ?? ((value: string) => new WebSocket(value));
      const nextSocket = factory(url);
      socket = nextSocket;
      nextSocket.onopen = () => {
        if (stopped || socket !== nextSocket) return;
        watchHeartbeat(nextSocket);
        void options.getSnapshot().then(() => {
          if (stopped || socket !== nextSocket) return;
          attempt = 0;
          setStatus("online");
        }).catch(() => {
          if (socket !== nextSocket) return;
          nextSocket.close();
        });
      };
      nextSocket.onmessage = (message) => {
        if (socket !== nextSocket) return;
        watchHeartbeat(nextSocket);
        try { handleEvent(JSON.parse(String(message.data))); } catch { /* Ignore malformed frames; polling remains the safety net. */ }
      };
      nextSocket.onerror = () => { if (socket === nextSocket) nextSocket.close(); };
      nextSocket.onclose = () => {
        if (socket !== nextSocket) return;
        clearHeartbeat();
        socket = null;
        scheduleReconnect();
      };
    } catch (error) {
      scheduleReconnect();
      setStatus("polling", error);
    } finally { connecting = false; }
  };
  return {
    connect,
    stop() {
      stopped = true;
      clearHeartbeat();
      if (reconnectTimer) clearTimeout(reconnectTimer);
      reconnectTimer = null;
      const active = socket;
      socket = null;
      if (active) { active.onopen = null; active.onmessage = null; active.onerror = null; active.onclose = null; active.close(); }
      setStatus("offline");
    },
    get status() { return currentStatus; },
  };
}

const stringPayload = (event: RealtimeEvent, key: string): string | undefined => typeof event.payload[key] === "string" ? event.payload[key] as string : undefined;

/** Realtime events invalidate exact resource keys; they never trigger a page reload. */
export async function invalidateRealtimeEvent(queryClient: QueryClient, event: RealtimeEvent): Promise<void> {
  const issueId = stringPayload(event, "issue_id");
  const keys: QueryKey[] = [];
  if (event.type === "issue.created") keys.push(queryKeys.reviews.issues(event.session_id));
  if (event.type === "issue.updated" && issueId) keys.push(queryKeys.reviews.issue(issueId), queryKeys.reviews.issues(event.session_id));
  if (event.type === "issue.comment_added" && issueId) keys.push(queryKeys.reviews.comments(issueId), queryKeys.reviews.issue(issueId));
  if (event.type === "evidence.added" && issueId) keys.push(queryKeys.reviews.issue(issueId));
  if (event.type === "task.updated") {
    const projectId = stringPayload(event, "project_id");
    if (projectId) keys.push(queryKeys.tasks.project(projectId));
  }
  await Promise.all(keys.map((queryKey) => queryClient.invalidateQueries({ queryKey })));
}

/** Pass status="polling" to refetch the authoritative snapshot every five seconds. */
export function usePollingFallback<T>({ queryKey, queryFn, enabled }: { queryKey: QueryKey; queryFn: () => Promise<T>; enabled: boolean }) {
  return useQuery({ queryKey, queryFn, enabled, refetchInterval: enabled ? 5000 : false, refetchIntervalInBackground: false, staleTime: 0 });
}

export type { RealtimeStatus };
