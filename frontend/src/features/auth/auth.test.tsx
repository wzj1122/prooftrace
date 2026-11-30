import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { QueryProvider } from "../../lib/queryProvider";
import { ToastProvider } from "../../components/ui/Toast";
import { AuthProvider, useAuth } from "./AuthProvider";
import { saveSession } from "../../lib/auth";
import { AUTH_EXPIRED_EVENT } from "../../lib/authStorage";
import type { AuthSession } from "../../lib/types";
import type { ReactNode } from "react";
import { DemoLoginDialog } from "./DemoLoginDialog";
import { MemberSwitcher } from "./MemberSwitcher";

vi.mock("../../lib/auth", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../lib/auth")>();
  return { ...actual, loginDemo: vi.fn(), logout: vi.fn() };
});
vi.mock("../../lib/api", () => ({ apiRequest: vi.fn() }));
import { loginDemo, logout } from "../../lib/auth";

const session: AuthSession = { access_token: "token", token_type: "bearer", expires_at: new Date(Date.now() + 60_000).toISOString(), user: { id: "u1", member_id: "user_lin", name: "Lin" } };

afterEach(() => { sessionStorage.clear(); vi.useRealTimers(); });

function AuthTestProvider({ children }: { children: ReactNode }) {
  return <QueryProvider><ToastProvider><AuthProvider>{children}</AuthProvider></ToastProvider></QueryProvider>;
}

function AuthConsumer() {
  const auth = useAuth();
  return <div><span data-testid="auth-status">{auth.status}</span><span data-testid="auth-user">{auth.session?.user.name ?? "anonymous"}</span><button onClick={() => void auth.login("user_zhou")}>Login</button><button onClick={() => void auth.signOut()}>Logout</button></div>;
}

describe("AuthProvider", () => {
  it("hydrates the stored session", async () => {
    saveSession(session);
    render(<AuthTestProvider><AuthConsumer /></AuthTestProvider>);
    expect(await screen.findByText("authenticated")).toBeInTheDocument();
    expect(screen.getByTestId("auth-user")).toBeInTheDocument();
  });

  it("exposes real login and clears on unauthorized", async () => {
    vi.mocked(loginDemo).mockResolvedValue({ ...session, user: { id: "u2", member_id: "user_zhou", name: "Zhou" } });
    const user = userEvent.setup();
    render(<AuthTestProvider><AuthConsumer /></AuthTestProvider>);
    await user.click(screen.getByRole("button", { name: "Login" }));
    expect(screen.getByTestId("auth-user")).toHaveTextContent("Zhou");
    act(() => window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT)));
    expect(screen.getByTestId("auth-status")).toBeInTheDocument();
    expect(sessionStorage.getItem("prooftrace.auth")).toBeNull();
    expect(screen.getByTestId("auth-user")).toHaveTextContent("anonymous");
  });

  it("automatically expires a live session", async () => {
    vi.useFakeTimers();
    saveSession(session);
    render(<AuthTestProvider><AuthConsumer /></AuthTestProvider>);
    await act(async () => { await vi.advanceTimersByTimeAsync(20); });
    expect(screen.getByText("authenticated")).toBeInTheDocument();
    await act(async () => { await vi.advanceTimersByTimeAsync(60_001); });
    expect(screen.getByTestId("auth-status")).toBeInTheDocument();
    expect(sessionStorage.getItem("prooftrace.auth")).toBeNull();
    expect(screen.getByTestId("auth-user")).toHaveTextContent("anonymous");
  });

  it("signs out through the auth API", async () => {
    vi.mocked(logout).mockResolvedValue();
    saveSession(session);
    const user = userEvent.setup();
    render(<AuthTestProvider><AuthConsumer /></AuthTestProvider>);
    await screen.findByText("authenticated");
    await user.click(screen.getByRole("button", { name: "Logout" }));
    await waitFor(() => expect(logout).toHaveBeenCalledOnce());
  });
});

describe("DemoLoginDialog", () => {
  it("offers exactly three fixed members and logs in through the provider", async () => {
    vi.mocked(loginDemo).mockResolvedValue(session);
    const onClose = vi.fn();
    const user = userEvent.setup();
    render(<AuthTestProvider><DemoLoginDialog open onClose={onClose} /></AuthTestProvider>);
    expect(screen.getAllByRole("button", { name: /user_(lin|zhou|chen)/ })).toHaveLength(3);
    await user.click(screen.getByRole("button", { name: /user_zhou/ }));
    expect(loginDemo).toHaveBeenCalledWith("user_zhou");
    await waitFor(() => expect(onClose).toHaveBeenCalledOnce());
  });

  it("shows a login error without pretending to authenticate", async () => {
    vi.mocked(loginDemo).mockRejectedValue(new Error("Backend unavailable"));
    const user = userEvent.setup();
    render(<AuthTestProvider><DemoLoginDialog open onClose={() => {}} /></AuthTestProvider>);
    await user.click(screen.getByRole("button", { name: /user_lin/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Backend unavailable");
  });
});

describe("MemberSwitcher", () => {
  it("opens demo login when anonymous and switches members through real login", async () => {
    vi.mocked(loginDemo).mockResolvedValue(session);
    const user = userEvent.setup();
    render(<AuthTestProvider><MemberSwitcher /></AuthTestProvider>);
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(screen.getByRole("dialog", { name: "选择演示成员" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /user_lin/ }));
    await screen.findByRole("button", { name: "Lin" });
    await user.click(screen.getByRole("button", { name: "Lin" }));
    vi.mocked(loginDemo).mockResolvedValue({ ...session, user: { id: "u2", member_id: "user_zhou", name: "Zhou" } });
    await user.click(screen.getByRole("button", { name: /周予/ }));
    expect(await screen.findByRole("button", { name: "Zhou" })).toBeInTheDocument();
  });

  it("keeps the current member and shows a recoverable switch error", async () => {
    vi.mocked(loginDemo).mockResolvedValue(session);
    const user = userEvent.setup();
    render(<AuthTestProvider><MemberSwitcher /></AuthTestProvider>);
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    await user.click(screen.getByRole("button", { name: /user_lin/ }));
    await screen.findByRole("button", { name: "Lin" });
    await user.click(screen.getByRole("button", { name: "Lin" }));
    vi.mocked(loginDemo).mockRejectedValue(new Error("Switch failed"));
    await user.click(screen.getByRole("button", { name: /周予/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Switch failed");
    expect(screen.getByRole("button", { name: "Lin" })).toBeInTheDocument();
  });
});
