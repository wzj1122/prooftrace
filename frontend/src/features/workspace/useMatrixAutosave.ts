"use client";

import { useEffect, useRef, useState } from "react";
import { ApiError, apiRequest, getIfMatch, idempotencyKey } from "@/lib/api";
import type { MatrixCell } from "@/lib/types";

export type SaveState = "editing" | "saving" | "saved" | "error" | "conflict";
export interface CellConflict { local: MatrixCell; server?: MatrixCell }
interface Options { matrixId: string; onSaved: (cell: MatrixCell) => void; onError?: (message: string) => void }

export function useMatrixAutosave({ matrixId, onSaved, onError }: Options) {
  const [states, setStates] = useState<Record<string, SaveState>>({});
  const [conflict, setConflict] = useState<CellConflict | null>(null);
  const pending = useRef(new Map<string, MatrixCell>());
  const versions = useRef(new Map<string, number>());
  const timers = useRef(new Map<string, ReturnType<typeof setTimeout>>());
  const active = useRef(new Set<string>());
  const callbacks = useRef({ onSaved, onError });
  const mounted = useRef(true);
  useEffect(() => { callbacks.current = { onSaved, onError }; }, [onSaved, onError]);
  useEffect(() => { mounted.current = true; const activeTimers = timers.current; return () => { mounted.current = false; activeTimers.forEach(clearTimeout); }; }, []);

  async function pump(cellId: string) {
    if (active.current.has(cellId)) return;
    const next = pending.current.get(cellId);
    if (!next) return;
    pending.current.delete(cellId);
    active.current.add(cellId);
    if (mounted.current) setStates((current) => ({ ...current, [cellId]: "saving" }));
    const version = versions.current.get(cellId) ?? next.version;
    try {
      const saved = await apiRequest<MatrixCell>(`/matrices/${matrixId}/cells/${cellId}`, {
        method: "PATCH",
        headers: { "If-Match": getIfMatch(version), "Idempotency-Key": idempotencyKey() },
        body: { value: next.value, status: next.status },
      });
      versions.current.set(cellId, saved.version);
      if (mounted.current) {
        setStates((current) => ({ ...current, [cellId]: "saved" }));
        setConflict((current) => current?.local.id === cellId ? null : current);
        callbacks.current.onSaved(saved);
      }
    } catch (cause) {
      if (!mounted.current) return;
      const isConflict = cause instanceof ApiError && cause.status === 409;
      setStates((current) => ({ ...current, [cellId]: isConflict ? "conflict" : "error" }));
      if (isConflict) setConflict({ local: next });
      else callbacks.current.onError?.(cause instanceof Error ? cause.message : "自动保存失败，请重试。");
    } finally {
      active.current.delete(cellId);
      if (pending.current.has(cellId)) void pump(cellId);
    }
  }

  function edit(cell: MatrixCell) {
    versions.current.set(cell.id, versions.current.get(cell.id) ?? cell.version);
    pending.current.set(cell.id, cell);
    setStates((current) => ({ ...current, [cell.id]: "editing" }));
    const timer = timers.current.get(cell.id);
    if (timer) clearTimeout(timer);
    timers.current.set(cell.id, setTimeout(() => { timers.current.delete(cell.id); void pump(cell.id); }, 800));
  }

  function retry(server?: MatrixCell, baseVersion?: number) {
    if (!conflict) return;
    const local = conflict.local;
    versions.current.set(local.id, baseVersion ?? server?.version ?? local.version);
    if (server) setStates((current) => ({ ...current, [local.id]: "editing" }));
    else pending.current.set(local.id, local);
    setConflict(null);
    if (server) callbacks.current.onSaved(server);
    else void pump(local.id);
  }

  function discard() { setConflict(null); }
  return { states, conflict, edit, retry, discard };
}
