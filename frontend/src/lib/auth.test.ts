import { beforeEach, describe, expect, it, vi } from "vitest";
import { getSession, getToken, isDemoMember, loginDemo, logout, saveSession } from "./auth";

vi.mock("./api", () => ({ apiRequest: vi.fn() }));
import { apiRequest } from "./api";

beforeEach(() => sessionStorage.clear());

describe("demo auth", () => {
  it("accepts only the three fixed demo member ids", () => {
    expect(isDemoMember("user_lin")).toBe(true);
    expect(isDemoMember("user_zhou")).toBe(true);
    expect(isDemoMember("user_chen")).toBe(true);
    expect(isDemoMember("user_anyone")).toBe(false);
  });

  it("performs a real demo login and persists a short-lived session", async () => {
    vi.mocked(apiRequest).mockResolvedValue({ access_token: "token", token_type: "bearer", expires_at: new Date(Date.now() + 60_000).toISOString(), user: { id: "u1", member_id: "user_lin", name: "Lin" } });
    const session = await loginDemo("user_lin");
    expect(apiRequest).toHaveBeenCalledWith("/auth/demo-login", expect.objectContaining({ method: "POST", body: { member_id: "user_lin" } }));
    expect(getToken()).toBe("token");
    expect(getSession()).toEqual(session);
  });

  it("rejects an unknown member before calling the API", async () => {
    await expect(loginDemo("not-a-member")).rejects.toThrow("Unknown demo member");
    expect(apiRequest).not.toHaveBeenCalled();
  });

  it("expires sessions by expires_at even without a JWT", () => {
    saveSession({ access_token: "old", token_type: "bearer", expires_at: new Date(Date.now() - 1).toISOString(), user: { id: "u1", member_id: "user_lin", name: "Lin" } });
    expect(getSession()).toBeNull();
    expect(getToken()).toBeNull();
  });

  it("expires sessions using an unverified JWT exp claim", () => {
    const payload = btoa(JSON.stringify({ exp: Math.floor(Date.now() / 1000) - 10 })).replace(/=+$/, "");
    saveSession({ access_token: `x.${payload}.y`, token_type: "bearer", expires_at: new Date(Date.now() + 60_000).toISOString(), user: { id: "u1", member_id: "user_lin", name: "Lin" } });
    expect(getSession()).toBeNull();
  });

  it("logout revokes an expired local credential and always clears the session", async () => {
    saveSession({ access_token: "expired-local", token_type: "bearer", expires_at: new Date(Date.now() - 1).toISOString(), user: { id: "u1", member_id: "user_lin", name: "Lin" } });
    vi.mocked(apiRequest).mockRejectedValue(new Error("offline"));
    await logout();
    expect(apiRequest).toHaveBeenCalledWith("/auth/logout", expect.objectContaining({ method: "POST", headers: { Authorization: "Bearer expired-local" } }));
    expect(sessionStorage.getItem("prooftrace.auth")).toBeNull();
  });
});
