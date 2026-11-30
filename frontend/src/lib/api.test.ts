import { beforeEach, describe, expect, expectTypeOf, it, vi } from "vitest";
import type { components } from "./api.generated";
import type { ErrorEnvelope } from "./types";
import { apiRequest, apiUrl, downloadBlob, getIfMatch, idempotencyKey, ApiError } from "./api";

const fetchMock = vi.fn();

const validSession = (token = "short-token") => ({ access_token: token, expires_at: new Date(Date.now() + 60_000).toISOString() });

beforeEach(() => {
  sessionStorage.clear();
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

describe("apiUrl", () => {
  it("resolves server-relative upload paths against the configured API origin", () => {
    expect(apiUrl("/v1/uploads/paper-1")).toBe("http://api.test/v1/uploads/paper-1");
    expect(() => apiUrl("https://untrusted.example/upload")).toThrow("API paths must be relative");
  });
});

describe("apiRequest", () => {
  it("uses the generated flat runtime error envelope", () => {
    expectTypeOf<ErrorEnvelope>().toEqualTypeOf<components["schemas"]["ErrorEnvelope"]>();
  });
  it("uses the build-time API base and stored bearer token", async () => {
    sessionStorage.setItem("prooftrace.auth", JSON.stringify(validSession()));
    fetchMock.mockResolvedValue(new Response(JSON.stringify({ id: "project-1" }), { status: 200 }));
    await expect(apiRequest<{ id: string }>("/projects/p1")).resolves.toEqual({ id: "project-1" });
    expect(fetchMock.mock.calls[0][0]).toBe("http://api.test/v1/projects/p1");
    expect(new Headers(fetchMock.mock.calls[0][1].headers).get("Authorization")).toBe("Bearer short-token");
  });

  it("parses the flat runtime error envelope", async () => {
    fetchMock.mockResolvedValue(new Response(JSON.stringify({ code: "VERSION_CONFLICT", message: "Changed", trace_id: "trace-1", details: { version: 4 } }), { status: 409 }));
    await expect(apiRequest("/matrices/m1")).rejects.toMatchObject({ name: "ApiError", status: 409, code: "VERSION_CONFLICT", traceId: "trace-1", details: { version: 4 } });
  });

  it("also accepts the legacy nested error envelope", async () => {
    fetchMock.mockResolvedValue(new Response(JSON.stringify({ error: { code: "NOT_FOUND", message: "Missing", trace_id: "trace-2" } }), { status: 404 }));
    await expect(apiRequest("/missing")).rejects.toBeInstanceOf(ApiError);
  });

  it("clears the session and emits an event on 401", async () => {
    sessionStorage.setItem("prooftrace.auth", JSON.stringify(validSession("expired")));
    const listener = vi.fn();
    window.addEventListener("prooftrace:unauthorized", listener);
    fetchMock.mockResolvedValue(new Response(JSON.stringify({ error: { code: "UNAUTHORIZED", message: "Expired", trace_id: "t" } }), { status: 401 }));
    await expect(apiRequest("/projects")).rejects.toMatchObject({ status: 401 });
    expect(sessionStorage.getItem("prooftrace.auth")).toBeNull();
    expect(listener).toHaveBeenCalledOnce();
  });

  it("attaches idempotency and If-Match helpers", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    const key = idempotencyKey();
    expect(key).toMatch(/^[0-9a-f-]{36}$/);
    await apiRequest("/matrices/m1", { method: "PATCH", headers: { "Idempotency-Key": key, "If-Match": getIfMatch(3) } });
    const headers = new Headers(fetchMock.mock.calls[0][1].headers);
    expect(headers.get("If-Match")).toBe('"3"');
    expect(headers.get("Idempotency-Key")).toBe(key);
  });

  it("returns undefined for an empty response", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    await expect(apiRequest("/items/i1", { method: "DELETE" })).resolves.toBeUndefined();
  });
  it("does not attach an expired credential and clears it with an unauthorized event", async () => {
    sessionStorage.setItem("prooftrace.auth", JSON.stringify(validSession("expired")));
    const expires = Date.now() - 1;
    sessionStorage.setItem("prooftrace.auth", JSON.stringify({ ...validSession("expired"), expires_at: new Date(expires).toISOString() }));
    const listener = vi.fn();
    window.addEventListener("prooftrace:unauthorized", listener);
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
    await apiRequest("/projects", { method: "DELETE" });
    expect(new Headers(fetchMock.mock.calls[0][1].headers).has("Authorization")).toBe(false);
    expect(sessionStorage.getItem("prooftrace.auth")).toBeNull();
    expect(listener).toHaveBeenCalledOnce();
    window.removeEventListener("prooftrace:unauthorized", listener);
  });
});

describe("downloadBlob", () => {
  it("downloads an authenticated binary and extracts a safe filename", async () => {
    sessionStorage.setItem("prooftrace.auth", JSON.stringify(validSession("token")));
    fetchMock.mockResolvedValue(new Response("pdf-data", { status: 200, headers: { "Content-Type": "application/pdf", "Content-Disposition": 'attachment; filename="../report.pdf"' } }));
    const result = await downloadBlob("/reports/r1/download", "fallback.pdf");
    expect(result.blob.type).toBe("application/pdf");
    expect(result.filename).toBe("report.pdf");
    expect(new Headers(fetchMock.mock.calls[0][1].headers).get("Authorization")).toBe("Bearer token");
  });

  it("supports extended filenames and safely falls back for malformed values", async () => {
    sessionStorage.setItem("prooftrace.auth", JSON.stringify(validSession()));
    fetchMock.mockResolvedValueOnce(new Response("csv", { status: 200, headers: { "Content-Disposition": "attachment; filename*=UTF-8''report%20final.csv" } }));
    await expect(downloadBlob("/reports/r1/file", "fallback.csv")).resolves.toMatchObject({ filename: "report final.csv" });
    fetchMock.mockResolvedValueOnce(new Response("csv", { status: 200, headers: { "Content-Disposition": 'attachment; filename="bad%name.csv"' } }));
    await expect(downloadBlob("/reports/r1/file", "fallback.csv")).resolves.toMatchObject({ filename: "fallback.csv" });
  });

  it("normalizes network and authorization download failures", async () => {
    sessionStorage.setItem("prooftrace.auth", JSON.stringify(validSession()));
    fetchMock.mockRejectedValueOnce(new TypeError("offline"));
    await expect(downloadBlob("/reports/r1/file")).rejects.toMatchObject({ name: "ApiError", code: "NETWORK_ERROR" });
    fetchMock.mockResolvedValueOnce(new Response(null, { status: 401 }));
    await expect(downloadBlob("/reports/r1/file")).rejects.toMatchObject({ status: 401 });
    expect(sessionStorage.getItem("prooftrace.auth")).toBeNull();
  });
});
