import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api";
import { useMatrixAutosave } from "./useMatrixAutosave";

vi.mock("@/lib/api", async (original) => ({ ...(await original<typeof import("@/lib/api")>()), apiRequest: vi.fn() }));
import { apiRequest } from "@/lib/api";

const cell = (value: string, version = 1) => ({ id: "cell", matrix_id: "matrix", row_key: "finding", paper_id: "paper", value, status: "draft" as const, version });
afterEach(() => { vi.useRealTimers(); vi.clearAllMocks(); });

describe("useMatrixAutosave", () => {
  it("coalesces edits and sends the latest value after 800ms with concurrency headers", async () => {
    vi.useFakeTimers();
    vi.mocked(apiRequest).mockResolvedValue(cell("latest", 2));
    const { result } = renderHook(() => useMatrixAutosave({ matrixId: "matrix", onSaved: vi.fn() }));
    act(() => { result.current.edit(cell("first")); result.current.edit(cell("latest")); });
    expect(apiRequest).not.toHaveBeenCalled();
    await act(async () => { await vi.advanceTimersByTimeAsync(799); });
    expect(apiRequest).not.toHaveBeenCalled();
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(apiRequest).toHaveBeenCalledTimes(1);
    expect(apiRequest).toHaveBeenCalledWith("/matrices/matrix/cells/cell", expect.objectContaining({ method: "PATCH", body: { value: "latest", status: "draft" }, headers: expect.objectContaining({ "If-Match": "\"1\"", "Idempotency-Key": expect.any(String) }) }));
    expect(result.current.states.cell).toBe("saved");
  });

  it("serializes a newer edit behind an in-flight save and uses the returned version", async () => {
    vi.useFakeTimers();
    let finish!: (value: ReturnType<typeof cell>) => void;
    vi.mocked(apiRequest).mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; })).mockResolvedValueOnce(cell("third", 3));
    const { result } = renderHook(() => useMatrixAutosave({ matrixId: "matrix", onSaved: vi.fn() }));
    act(() => result.current.edit(cell("first")));
    await act(async () => { await vi.advanceTimersByTimeAsync(800); });
    act(() => result.current.edit(cell("third")));
    await act(async () => { await vi.advanceTimersByTimeAsync(800); });
    expect(apiRequest).toHaveBeenCalledTimes(1);
    await act(async () => finish(cell("first", 2)));
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(apiRequest).toHaveBeenCalledTimes(2);
    expect(apiRequest).toHaveBeenLastCalledWith("/matrices/matrix/cells/cell", expect.objectContaining({ headers: expect.objectContaining({ "If-Match": "\"2\"" }) }));
  });

  it("exposes 409 local and server values without overwriting either", async () => {
    vi.useFakeTimers();
    vi.mocked(apiRequest).mockRejectedValue(new ApiError("conflict", 409, "VERSION_CONFLICT"));
    const { result } = renderHook(() => useMatrixAutosave({ matrixId: "matrix", onSaved: vi.fn() }));
    act(() => result.current.edit(cell("mine")));
    await act(async () => { await vi.advanceTimersByTimeAsync(800); });
    expect(result.current.conflict).toEqual(expect.objectContaining({ local: expect.objectContaining({ value: "mine" }) }));
    expect(result.current.states.cell).toBe("conflict");
  });
});
