import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { CreateIssueDialog } from "./CreateIssueDialog";

vi.mock("@/lib/api", async (original) => ({ ...(await original<typeof import("@/lib/api")>()), apiRequest: vi.fn(), idempotencyKey: () => "issue-key" }));
vi.mock("@/features/auth/AuthProvider", () => ({ useAuth: () => ({ session: { user: { id: "user-1", name: "林岚" } } }) }));
import { apiRequest } from "@/lib/api";

beforeEach(() => { vi.clearAllMocks(); });

describe("CreateIssueDialog", () => {
  it("includes an empty claim selection when creating its review session", async () => {
    vi.mocked(apiRequest)
      .mockResolvedValueOnce({ id: "session-1" })
      .mockResolvedValueOnce({ id: "issue-1" });
    const onCreated = vi.fn();
    render(<CreateIssueDialog open onClose={vi.fn()} projectId="project-1" papers={[{ id: "paper-1" }]} context={{}} onCreated={onCreated} />);
    fireEvent.change(screen.getByPlaceholderText("简要说明需要处理的问题"), { target: { value: "核对引文" } });
    fireEvent.change(screen.getByPlaceholderText("说明判断依据和影响"), { target: { value: "引文与主张不完全一致。" } });
    fireEvent.change(screen.getByPlaceholderText("说明复核人应验证什么"), { target: { value: "逐字核对原文。" } });
    await userEvent.click(screen.getByRole("button", { name: "创建审稿并添加问题" }));
    await waitFor(() => expect(onCreated).toHaveBeenCalledOnce());
    expect(apiRequest).toHaveBeenNthCalledWith(1, "/projects/project-1/review-sessions", expect.objectContaining({ body: expect.objectContaining({ mode: "single_paper", paper_ids: ["paper-1"], claim_ids: [] }) }));
  });
});
