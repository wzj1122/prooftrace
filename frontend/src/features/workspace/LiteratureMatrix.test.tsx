import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Matrix } from "@/lib/types";
import { LiteratureMatrix } from "./LiteratureMatrix";

const matrix: Matrix = {
  id: "m", project_id: "p", name: "矩阵", version: 1,
  rows: [{ key: "finding", label: "发现" }, { key: "method", label: "方法" }], columns: ["a", "b"],
  cells: [
    { id: "a-find", matrix_id: "m", row_key: "finding", paper_id: "a", value: "支持", status: "verified", version: 1 },
    { id: "b-find", matrix_id: "m", row_key: "finding", paper_id: "b", value: "反驳", status: "conflicted", version: 1 },
    { id: "a-method", matrix_id: "m", row_key: "method", paper_id: "a", value: "试验", status: "draft", version: 1 },
  ],
};

describe("LiteratureMatrix", () => {
  it("selects cells with arrow keys and starts editing with Enter", () => {
    const onSelect = vi.fn();
    render(<LiteratureMatrix matrix={matrix} papers={[{ id: "a", title: "论文 A" }, { id: "b", title: "论文 B" }]} canEdit onSelect={onSelect} onEdit={vi.fn()} onReorder={vi.fn()} onCreateIssue={vi.fn()} saveStates={{}} />);
    const first = screen.getByRole("gridcell", { name: /发现 论文 A/ });
    first.focus();
    fireEvent.keyDown(first, { key: "ArrowRight" });
    expect(onSelect).toHaveBeenLastCalledWith(expect.objectContaining({ id: "b-find" }));
    fireEvent.keyDown(screen.getByRole("gridcell", { name: /发现 论文 B/ }), { key: "Enter" });
    expect(screen.getByRole("textbox", { name: "编辑 发现 论文 B" })).toHaveValue("反驳");
  });

  it("filters rows and reorders columns with Alt+ArrowRight", () => {
    const onReorder = vi.fn();
    render(<LiteratureMatrix matrix={matrix} papers={[{ id: "a", title: "论文 A" }, { id: "b", title: "论文 B" }]} canEdit onSelect={vi.fn()} onEdit={vi.fn()} onReorder={onReorder} onCreateIssue={vi.fn()} saveStates={{}} />);
    fireEvent.change(screen.getByRole("combobox", { name: "矩阵维度" }), { target: { value: "method" } });
    expect(screen.queryByText("支持")).not.toBeInTheDocument();
    fireEvent.keyDown(screen.getByRole("columnheader", { name: /论文 A/ }), { key: "ArrowRight", altKey: true });
    expect(onReorder).toHaveBeenCalledWith(["b", "a"]);
  });
});
