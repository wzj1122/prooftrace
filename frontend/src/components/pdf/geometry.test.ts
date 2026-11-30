import { describe, expect, it } from "vitest";
import { highlightStyle } from "./geometry";

describe("PDF highlight geometry", () => {
  it("converts PDF point coordinates to responsive percentages", () => {
    expect(highlightStyle({ x: 50, y: 100, width: 200, height: 40 }, 500, 800)).toEqual({ left: "10%", top: "12.5%", width: "40%", height: "5%" });
  });
  it("rejects invalid page geometry", () => {
    expect(highlightStyle({ x: 0, y: 0, width: 0, height: 2 }, 500, 800)).toEqual({});
  });
});
