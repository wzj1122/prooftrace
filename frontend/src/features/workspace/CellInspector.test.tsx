import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { QueryProvider } from "@/lib/queryProvider";
import type { MatrixCell, Paper } from "@/lib/types";
import { CellInspector } from "./CellInspector";

vi.mock("@/features/auth/AuthProvider", () => ({
  useAuth: () => ({ session: { user: { id: "u1", name: "Lin" } } }),
}));

const paper: Paper = { id: "paper-1", project_id: "project-1", title: "Selected-cell paper", file_name: "paper.pdf", parse_status: "ready", created_at: "2026-01-01T00:00:00Z" };
const cell: MatrixCell = { id: "cell-1", matrix_id: "matrix-1", row_key: "finding", paper_id: paper.id, value: "Selected cell value", status: "verified", version: 7 };

describe("CellInspector", () => {
  it("renders one labelled panel and shows selected-cell content in Details", async () => {
    const user = userEvent.setup();
    render(<QueryProvider><CellInspector cell={cell} evidence={[]} papers={[paper]} onOpenEvidence={vi.fn()} onCreateIssue={vi.fn()} /></QueryProvider>);

    expect(screen.getAllByRole("tabpanel")).toHaveLength(1);
    const evidencePanel = screen.getByRole("tabpanel", { name: "证据" });
    expect(evidencePanel).toBeVisible();
    expect(evidencePanel).toHaveTextContent("还没有关联证据");

    await user.click(screen.getByRole("tab", { name: "详情" }));

    const detailsPanel = screen.getByRole("tabpanel", { name: "详情" });
    expect(detailsPanel).toBeVisible();
    expect(within(detailsPanel).getByText(paper.title)).toBeInTheDocument();
    expect(within(detailsPanel).getByText("finding")).toBeInTheDocument();
    expect(within(detailsPanel).getByText("verified")).toBeInTheDocument();
    expect(within(detailsPanel).getByText("7")).toBeInTheDocument();
    expect(screen.getAllByRole("tabpanel")).toHaveLength(1);
  });
});
