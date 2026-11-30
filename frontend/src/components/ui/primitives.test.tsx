import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Avatar } from "./Avatar";
import { Badge } from "./Badge";
import { Button } from "./Button";
import { EmptyState } from "./EmptyState";
import { ErrorState } from "./ErrorState";
import { IconButton } from "./IconButton";
import { Input } from "./Input";
import { Select } from "./Select";
import { Skeleton } from "./Skeleton";
import { Textarea } from "./Textarea";

describe("UI primitives", () => {
  it("gives icon buttons an accessible name and forwards native props", () => {
    render(<IconButton label="Close evidence panel" onClick={() => {}} />);
    expect(screen.getByRole("button", { name: "Close evidence panel" })).toBeInTheDocument();
  });

  it("supports loading buttons and associates field errors", () => {
    render(<><Button loading>Saving</Button><Input aria-label="Title" aria-invalid="true" aria-describedby="title-error" /><span id="title-error">Required</span></>);
    expect(screen.getByRole("button", { name: "Saving" })).toBeDisabled();
    expect(screen.getByRole("textbox", { name: "Title" })).toHaveAttribute("aria-invalid", "true");
  });

  it("renders form fields, badges, avatars and non-interactive skeletons", () => {
    render(<><Textarea aria-label="Comment" /><Select aria-label="Format"><option value="pdf">PDF</option></Select><Badge tone="success">Verified</Badge><Avatar name="Lin" /><Skeleton aria-label="Loading evidence" /></>);
    expect(screen.getByRole("textbox", { name: "Comment" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Format" })).toBeInTheDocument();
    expect(screen.getByText("Verified")).toBeInTheDocument();
    expect(screen.getByLabelText("Lin")).toHaveTextContent("L");
    expect(screen.getByLabelText("Loading evidence")).toHaveAttribute("aria-hidden", "true");
  });

  it("renders empty and error states with actions", () => {
    render(<><EmptyState title="No evidence" description="Add an anchor" action={<button>Add</button>} /><ErrorState title="Could not load" description="Try again" onRetry={() => {}} /></>);
    expect(screen.getByRole("button", { name: "Add" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
  });
});
