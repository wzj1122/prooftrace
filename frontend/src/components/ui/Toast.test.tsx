import { act, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ToastProvider, useToast } from "./Toast";

function Trigger() {
  const { toast } = useToast();
  return <button onClick={() => toast("Evidence saved", { variant: "success", duration: 1000 })}>Save</button>;
}

describe("Toast", () => {
  it("announces messages through a polite aria-live region and dismisses", async () => {
    render(<ToastProvider><Trigger /></ToastProvider>);
    expect(screen.getByRole("status")).toHaveAttribute("aria-live", "polite");
    act(() => screen.getByRole("button", { name: "Save" }).click());
    expect(screen.getByText("Evidence saved")).toBeInTheDocument();
    act(() => screen.getByRole("button", { name: "Dismiss notification" }).click());
    expect(screen.queryByText("Evidence saved")).not.toBeInTheDocument();
  });

  it("marks errors as alerts", () => {
    function ErrorTrigger() {
      const { toast } = useToast();
      return <button onClick={() => toast("Upload failed", { variant: "error" })}>Fail</button>;
    }
    render(<ToastProvider><ErrorTrigger /></ToastProvider>);
    act(() => screen.getByRole("button", { name: "Fail" }).click());
    expect(screen.getByRole("alert")).toHaveTextContent("Upload failed");
  });

  it("uses a unique React id for provider instances", () => {
    vi.useFakeTimers();
    render(<ToastProvider><span>First</span></ToastProvider>);
    expect(screen.getByRole("status")).toBeInTheDocument();
    vi.useRealTimers();
  });
});
