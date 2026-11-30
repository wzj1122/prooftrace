import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { Tabs } from "./Tabs";

function Example() {
  const [value, setValue] = useState("evidence");
  return <Tabs aria-label="Inspector" value={value} onValueChange={setValue} items={[{ value: "evidence", label: "Evidence" }, { value: "details", label: "Details" }, { value: "activity", label: "Activity", disabled: true }]}><p>Selected content</p></Tabs>;
}

describe("Tabs", () => {
  it("selects with arrows and Home/End while skipping disabled tabs", async () => {
    const user = userEvent.setup();
    render(<Example />);
    const evidence = screen.getByRole("tab", { name: "Evidence" });
    const details = screen.getByRole("tab", { name: "Details" });
    evidence.focus();
    await user.keyboard("{ArrowRight}");
    expect(details).toHaveAttribute("aria-selected", "true");
    expect(details).toHaveFocus();
    await user.keyboard("{Home}");
    expect(evidence).toHaveAttribute("aria-selected", "true");
    await user.keyboard("{End}");
    expect(details).toHaveAttribute("aria-selected", "true");
  });

  it("associates every tab with an existing labelled panel", () => {
    render(<Example />);
    for (const tab of screen.getAllByRole("tab")) {
      const panel = document.getElementById(tab.getAttribute("aria-controls") ?? "");
      expect(panel).toHaveAttribute("role", "tabpanel");
      expect(panel).toHaveAttribute("aria-labelledby", tab.id);
    }
    expect(screen.getByRole("tabpanel")).toHaveTextContent("Selected content");
  });

  it("activates a focused tab on click", async () => {
    const user = userEvent.setup();
    const onValueChange = vi.fn();
    render(<Tabs aria-label="Inspector" value="evidence" onValueChange={onValueChange} items={[{ value: "evidence", label: "Evidence" }, { value: "details", label: "Details" }]} />);
    await user.click(screen.getByRole("tab", { name: "Details" }));
    expect(onValueChange).toHaveBeenCalledWith("details");
  });
});
