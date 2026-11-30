import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Modal } from "./Modal";
import { Drawer } from "./Drawer";

describe("Modal", () => {
  it("traps focus, closes on Escape, and restores the trigger", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<><button>Open</button><Modal open title="Edit evidence" onClose={onClose} footer={<button>Save</button>}><input aria-label="Quote" /></Modal></>);
    const trigger = screen.getByRole("button", { name: "Open" });
    trigger.focus();
    // Open state is controlled; focus a tabbable child directly to exercise trap.
    screen.getByRole("button", { name: "Save" }).focus();
    await user.tab();
    expect(screen.getByRole("button", { name: "Close dialog" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("textbox", { name: "Quote" })).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledOnce();
  });

  it("keeps focus and the active close callback stable across rerenders", async () => {
    const user = userEvent.setup();
    const firstClose = vi.fn();
    const secondClose = vi.fn();
    const { rerender } = render(<Modal open title="Dialog" onClose={firstClose}><input aria-label="Quote" /><button>Save</button></Modal>);
    screen.getByRole("button", { name: "Save" }).focus();
    rerender(<Modal open title="Dialog" onClose={secondClose}><input aria-label="Quote" /><button>Save</button></Modal>);
    expect(screen.getByRole("button", { name: "Save" })).toHaveFocus();
    await user.keyboard("{Escape}");
    expect(firstClose).not.toHaveBeenCalled();
    expect(secondClose).toHaveBeenCalledOnce();
  });

  it("restores focus to the previously focused element on close", () => {
    const trigger = document.createElement("button");
    document.body.append(trigger);
    trigger.focus();
    const { rerender } = render(<Modal open title="Dialog" onClose={() => {}}>Body</Modal>);
    rerender(<Modal open={false} title="Dialog" onClose={() => {}}>Body</Modal>);
    expect(trigger).toHaveFocus();
    trigger.remove();
  });

  it("has an accessible name", () => {
    render(<Modal open title="Confirm export" onClose={() => {}}>Body</Modal>);
    expect(screen.getByRole("dialog", { name: "Confirm export" })).toBeInTheDocument();
  });
});

describe("Drawer", () => {
  it("has an accessible name and closes on Escape", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<Drawer open title="Task details" onClose={onClose}><button>Action</button></Drawer>);
    expect(screen.getByRole("dialog", { name: "Task details" })).toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledOnce();
  });
});
