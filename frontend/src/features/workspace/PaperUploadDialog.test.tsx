import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { storeSession } from "@/lib/authStorage";
import { PaperUploadDialog } from "./PaperUploadDialog";

vi.mock("@/lib/api", async (original) => ({ ...(await original<typeof import("@/lib/api")>()), apiRequest: vi.fn() }));
import { apiRequest } from "@/lib/api";

afterEach(() => { vi.clearAllMocks(); vi.unstubAllGlobals(); sessionStorage.clear(); });

describe("PaperUploadDialog", () => {
  it("authenticates the binary upload request", async () => {
    storeSession({ access_token: "upload-token", token_type: "bearer", expires_at: new Date(Date.now() + 60_000).toISOString(), user: { id: "user", name: "Member" } });
    vi.mocked(apiRequest).mockResolvedValueOnce({ paper: { id: "paper" }, upload: { url: "/v1/uploads/upload", method: "PUT", headers: {} } }).mockResolvedValueOnce(undefined);
    const fetchMock = vi.fn().mockResolvedValue({ ok: true });
    vi.stubGlobal("fetch", fetchMock);
    const onUploaded = vi.fn();
    render(<PaperUploadDialog open onClose={vi.fn()} projectId="project" onUploaded={onUploaded} />);
    const file = new File(["%PDF-1.4"], "synthetic.pdf", { type: "application/pdf" });
    fireEvent.change(document.querySelector('input[type="file"]')!, { target: { files: [file] } });
    await userEvent.click(screen.getByRole("button", { name: "上传 1 个文件" }));
    await waitFor(() => expect(onUploaded).toHaveBeenCalledOnce());
    expect(fetchMock).toHaveBeenCalledWith("http://api.test/v1/uploads/upload", expect.objectContaining({ headers: expect.objectContaining({ Authorization: "Bearer upload-token" }) }));
  });
});
