import { act, renderHook } from "@testing-library/react";
import { createElement, type ReactNode } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, beforeEach, describe, expect, expectTypeOf, it, vi } from "vitest";
import { createRealtimeClient, invalidateRealtimeEvent, usePollingFallback, type RealtimeStatus } from "./realtimeClient";
import type { components } from "./api.generated";
import type { RealtimeEvent } from "./types";

class FakeSocket {
  static instances: FakeSocket[] = [];
  readonly url: string;
  onopen: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  readyState = 0;
  constructor(url: string) { this.url = url; FakeSocket.instances.push(this); }
  send() {}
  close() { this.readyState = 3; this.onclose?.(); }
  open() { this.readyState = 1; this.onopen?.(); }
  receive(event: RealtimeEvent) { this.onmessage?.({ data: JSON.stringify(event) }); }
}

const event = (id = "event-1"): RealtimeEvent => ({ event_id: id, type: "issue.comment_added", session_id: "s1", sequence: 1, occurred_at: new Date().toISOString(), actor_id: "u1", payload: { issue_id: "i1" } });
let client: ReturnType<typeof createRealtimeClient> | undefined;

beforeEach(() => { FakeSocket.instances = []; vi.useFakeTimers(); });
afterEach(() => { client?.stop(); vi.useRealTimers(); });

describe("createRealtimeClient", () => {
  it("uses the generated realtime envelope with nullable actor and required sequence", () => {
    expectTypeOf<RealtimeEvent>().toEqualTypeOf<components["schemas"]["RealtimeEvent"]>();
  });
  it("fetches a fresh ticket and snapshot, then connects to the ticket URL", async () => {
    const getTicket = vi.fn().mockResolvedValue("ticket-1");
    const getSnapshot = vi.fn().mockResolvedValue({ sequence: 1 });
    const onStatus = vi.fn();
    client = createRealtimeClient({ sessionId: "s1", getTicket, getSnapshot, onEvent: vi.fn(), onStatus, socketFactory: (url) => new FakeSocket(url) as unknown as WebSocket });
    await client.connect();
    expect(getTicket).toHaveBeenCalledOnce();
    expect(getSnapshot).toHaveBeenCalledOnce();
    expect(FakeSocket.instances[0].url).toBe("ws://ws.test/v1/ws/review/s1?ticket=ticket-1");
    FakeSocket.instances[0].open();
    await Promise.resolve();
    expect(onStatus).toHaveBeenLastCalledWith("online");
  });

  it("reconciles the authoritative snapshot after subscribing before going online", async () => {
    let resolveSnapshot!: () => void;
    const getSnapshot = vi.fn().mockResolvedValueOnce({ sequence: 0 }).mockImplementationOnce(() => new Promise<void>((resolve) => { resolveSnapshot = resolve; }));
    const onStatus = vi.fn();
    client = createRealtimeClient({ sessionId: "s1", getTicket: async () => "t", getSnapshot, onEvent: vi.fn(), onStatus, socketFactory: (url) => new FakeSocket(url) as unknown as WebSocket });
    await client.connect();
    const active = FakeSocket.instances[0];
    active.open();
    expect(getSnapshot).toHaveBeenCalledTimes(2);
    expect(onStatus).not.toHaveBeenLastCalledWith("online");
    active.receive(event("during-reconcile"));
    resolveSnapshot();
    await Promise.resolve();
    expect(onStatus).toHaveBeenLastCalledWith("online");
  });

  it("deduplicates events by event_id and ignores other sessions", async () => {
    const onEvent = vi.fn();
    client = createRealtimeClient({ sessionId: "s1", getTicket: async () => "t", getSnapshot: async () => ({}), onEvent, socketFactory: (url) => new FakeSocket(url) as unknown as WebSocket });
    await client.connect();
    const active = FakeSocket.instances[0];
    active.open();
    active.receive(event());
    active.receive(event());
    active.receive({ ...event("other"), session_id: "s2" });
    expect(onEvent).toHaveBeenCalledOnce();
  });

  it("accepts server heartbeats with a null actor and ignores incomplete envelopes", async () => {
    const onEvent = vi.fn();
    client = createRealtimeClient({ sessionId: "s1", getTicket: async () => "t", getSnapshot: async () => ({}), onEvent, socketFactory: (url) => new FakeSocket(url) as unknown as WebSocket });
    await client.connect();
    const active = FakeSocket.instances[0];
    active.open();
    active.receive({ ...event("heartbeat"), type: "heartbeat", sequence: 0, actor_id: null, payload: { status: "alive" } });
    active.onmessage?.({ data: JSON.stringify({ event_id: "incomplete", type: "issue.updated", session_id: "s1", occurred_at: new Date().toISOString(), actor_id: "u1", payload: {} }) });
    expect(onEvent).toHaveBeenCalledOnce();
    expect(onEvent).toHaveBeenCalledWith(expect.objectContaining({ type: "heartbeat", actor_id: null, sequence: 0 }));
  });

  it("uses exponential reconnect delays and fetches another ticket", async () => {
    const getTicket = vi.fn().mockResolvedValue("ticket");
    const onStatus = vi.fn<(status: RealtimeStatus) => void>();
    client = createRealtimeClient({ sessionId: "s1", getTicket, getSnapshot: async () => ({}), onEvent: vi.fn(), onStatus, socketFactory: (url) => new FakeSocket(url) as unknown as WebSocket });
    await client.connect();
    FakeSocket.instances[0].open();
    FakeSocket.instances[0].close();
    expect(onStatus).toHaveBeenLastCalledWith("polling");
    await vi.advanceTimersByTimeAsync(999);
    expect(FakeSocket.instances).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(1);
    expect(FakeSocket.instances).toHaveLength(2);
    expect(getTicket).toHaveBeenCalledTimes(2);
    FakeSocket.instances[1].close();
    await vi.advanceTimersByTimeAsync(1999);
    expect(FakeSocket.instances).toHaveLength(2);
    await vi.advanceTimersByTimeAsync(1);
    expect(FakeSocket.instances).toHaveLength(3);
    client.stop();
    await vi.advanceTimersByTimeAsync(60_000);
    expect(FakeSocket.instances).toHaveLength(3);
  });

  it("detects a half-open socket through heartbeat timeout", async () => {
    const onStatus = vi.fn();
    client = createRealtimeClient({ sessionId: "s1", getTicket: async () => "t", getSnapshot: async () => ({}), onEvent: vi.fn(), onStatus, heartbeatTimeoutMs: 1000, socketFactory: (url) => new FakeSocket(url) as unknown as WebSocket });
    await client.connect();
    const active = FakeSocket.instances[0];
    active.open();
    await vi.advanceTimersByTimeAsync(1000);
    expect(active.readyState).toBe(3);
    expect(onStatus).toHaveBeenLastCalledWith("polling");
  });

  it("falls back to polling when ticket acquisition fails", async () => {
    const onStatus = vi.fn();
    client = createRealtimeClient({ sessionId: "s1", getTicket: async () => { throw new Error("offline"); }, getSnapshot: async () => ({}), onEvent: vi.fn(), onStatus, socketFactory: (url) => new FakeSocket(url) as unknown as WebSocket });
    await client.connect();
    expect(onStatus).toHaveBeenLastCalledWith("polling", expect.any(Error));
  });
});

describe("realtime query integration", () => {
  it("invalidates only the affected issue and list after a comment", async () => {
    const queryClient = new QueryClient();
    const invalidate = vi.spyOn(queryClient, "invalidateQueries");
    await invalidateRealtimeEvent(queryClient, event());
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ["reviews", "comments", "i1"] });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ["reviews", "issue", "i1"] });
    expect(invalidate).toHaveBeenCalledTimes(2);
  });

  it("polls the authoritative snapshot every five seconds only while enabled", async () => {
    const queryClient = new QueryClient();
    const queryFn = vi.fn().mockResolvedValue({ sequence: 1 });
    const wrapper = ({ children }: { children: ReactNode }) => createElement(QueryClientProvider, { client: queryClient }, children);
    const { rerender } = renderHook(({ enabled }) => usePollingFallback({ queryKey: ["snapshot"], queryFn, enabled }), { wrapper, initialProps: { enabled: true } });
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(queryFn).toHaveBeenCalledOnce();
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expect(queryFn).toHaveBeenCalledTimes(2);
    rerender({ enabled: false });
    await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
    expect(queryFn).toHaveBeenCalledTimes(2);
  });
});
