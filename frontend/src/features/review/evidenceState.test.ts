import { describe, expect, it } from "vitest";
import type { Evidence } from "@/lib/types";
import { displayEvidence, staleEvidence } from "./evidenceState";

const base: Evidence = { id: "e1", paper_id: "p1", claim_id: "c1", relation: "supports", quote: "Source", page_number: 2, anchor_status: "valid" };

describe("review evidence state", () => {
  it("keeps valid and unverified current anchors but hides stale anchors", () => {
    const valid = base;
    const recheck = { ...base, id: "e2", anchor_status: "needs_recheck" as const };
    const stale = { ...base, id: "e3", anchor_status: "stale" as const };
    expect(staleEvidence([valid, recheck, stale])).toEqual([recheck, stale]);
    expect(displayEvidence([valid, recheck, stale])).toEqual([valid]);
  });
});
