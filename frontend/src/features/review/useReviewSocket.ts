"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { apiRequest } from "@/lib/api";
import { createRealtimeClient, invalidateRealtimeEvent, usePollingFallback } from "@/lib/realtimeClient";
import type { RealtimeEvent, RealtimeStatus } from "@/lib/types";
import { mergeSnapshot, type ReviewSnapshotData } from "./snapshot";

export interface PresenceUser { user_id: string; name?: string; online?: boolean; issue_id?: string }
export function useReviewSocket(sessionId: string, enabled: boolean, currentIssueId?: string) {
  const queryClient = useQueryClient();
  const socket = useRef<WebSocket | null>(null);
  const typingTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const seen = useRef(new Set<string>());
  const [status, setStatus] = useState<RealtimeStatus>("offline");
  const [connectionError, setConnectionError] = useState<string | null>(null);
  const [presence, setPresence] = useState<PresenceUser[]>([]);
  const [typing, setTyping] = useState<PresenceUser[]>([]);
  const [connectionGeneration, setConnectionGeneration] = useState(0);
  const currentIssue = useRef(currentIssueId);
  useEffect(() => { currentIssue.current = currentIssueId; }, [currentIssueId]);
  const getSnapshot = useCallback(async () => {
    const snapshot = await apiRequest<ReviewSnapshotData>(`/review-sessions/${sessionId}/snapshot`);
    queryClient.setQueryData<ReviewSnapshotData>(["reviews", "snapshot", sessionId], (current) => mergeSnapshot(current, snapshot));
    setPresence(snapshot.presence.map((person) => ({ ...person, online: true })));
  }, [queryClient, sessionId]);
  const onEvent = useCallback((event: RealtimeEvent) => {
    if (seen.current.has(event.event_id)) return;
    seen.current.add(event.event_id);
    const userId = typeof event.payload.user_id === "string" ? event.payload.user_id : event.actor_id;
    const person = userId ? { user_id: userId, name: typeof event.payload.name === "string" ? event.payload.name : undefined, online: true, issue_id: typeof event.payload.issue_id === "string" ? event.payload.issue_id : undefined } : null;
    if (person && (event.type === "presence.joined" || event.type === "presence.updated")) setPresence((current) => [...current.filter((item) => item.user_id !== person.user_id), person]);
    if (person && event.type === "presence.left") { setPresence((current) => current.filter((item) => item.user_id !== person.user_id)); setTyping((current) => current.filter((item) => item.user_id !== person.user_id)); }
    if (person && event.type === "typing.started" && person.issue_id === currentIssue.current) setTyping((current) => [...current.filter((item) => item.user_id !== person.user_id), person]);
    if (person && event.type === "typing.stopped") setTyping((current) => current.filter((item) => item.user_id !== person.user_id));
    void invalidateRealtimeEvent(queryClient, event);
    void getSnapshot();
  }, [getSnapshot, queryClient]);
  useEffect(() => {
    if (!enabled || !sessionId) return;
    const realtime = createRealtimeClient({
      sessionId,
      getTicket: async () => { const result = await apiRequest<{ ticket: string }>(`/review-sessions/${sessionId}/ws-ticket`, { method: "POST" }); return result.ticket; },
      getSnapshot,
      onEvent,
      onStatus: (next, error) => { setStatus(next); setConnectionError(error instanceof Error ? error.message : null); },
      socketFactory: (url) => { const next = new WebSocket(url); socket.current = next; return next; },
      heartbeatTimeoutMs: 6_000,
    });
    const handleOffline = () => {
      setStatus("polling");
      setConnectionError("网络连接已中断，正在使用快照轮询。");
      socket.current?.close();
    };
    const handleOnline = () => setConnectionGeneration((value) => value + 1);
    window.addEventListener("offline", handleOffline);
    window.addEventListener("online", handleOnline);
    void realtime.connect();
    return () => {
      window.removeEventListener("offline", handleOffline);
      window.removeEventListener("online", handleOnline);
      realtime.stop();
      socket.current = null;
      if (typingTimer.current) clearTimeout(typingTimer.current);
    };
  }, [enabled, sessionId, getSnapshot, onEvent, connectionGeneration]);
  const snapshot = usePollingFallback({ queryKey: ["reviews", "snapshot", sessionId], queryFn: getSnapshot, enabled: enabled && !!sessionId && status !== "online" });
  const sendTyping = useCallback((issueId: string) => {
    if (socket.current?.readyState === WebSocket.OPEN) socket.current.send(JSON.stringify({ type: "typing.started", session_id: sessionId, issue_id: issueId, payload: {} }));
    if (typingTimer.current) clearTimeout(typingTimer.current);
    typingTimer.current = setTimeout(() => { if (socket.current?.readyState === WebSocket.OPEN) socket.current.send(JSON.stringify({ type: "typing.stopped", session_id: sessionId, issue_id: issueId, payload: {} })); }, 1600);
  }, [sessionId]);
  return { status: enabled && sessionId ? status : "offline", connectionError, snapshot, presence, typing, sendTyping, retry: () => setConnectionGeneration((value) => value + 1) };
}
