import { describe, expect, it } from "vitest";
import { deliveryUrl, reviewUrl, workspaceUrl } from "./urls";
import { queryKeys } from "./queryKeys";

describe("static html urls", () => {
  it("builds real .html deep links and preserves optional values", () => {
    expect(workspaceUrl({ project: "p 1" })).toBe("/workspace.html?project=p+1");
    expect(reviewUrl({ project: "p1", session: "s1", issue: "i1" })).toBe("/review.html?project=p1&session=s1&issue=i1");
    expect(reviewUrl({ project: "p1", session: "s1" })).toBe("/review.html?project=p1&session=s1");
    expect(deliveryUrl({ project: "p1" })).toBe("/delivery.html?project=p1");
  });
});

describe("queryKeys", () => {
  it("uses stable, scoped keys", () => {
    expect(queryKeys.projects.all).toEqual(["projects"]);
    expect(queryKeys.projects.detail("p1")).toEqual(["projects", "detail", "p1"]);
    expect(queryKeys.reviews.snapshot("s1")).toEqual(["reviews", "snapshot", "s1"]);
  });
});
