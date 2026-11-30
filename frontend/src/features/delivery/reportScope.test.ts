import { describe, expect, it } from "vitest";
import { reportScope } from "./reportScope";

describe("reportScope", () => {
  it("limits graph exports to the selected claim", () => {
    expect(reportScope("claim-1")).toEqual({ claim_id: "claim-1" });
  });

  it("keeps full-project exports unscoped when no claim is selected", () => {
    expect(reportScope()).toEqual({});
    expect(reportScope("")).toEqual({});
  });
});
