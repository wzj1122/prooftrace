import { beforeEach, describe, expect, it } from "vitest";
import { clearDraft, loadDraft, saveDraft } from "./drafts";

describe("durable comment drafts", () => {
  beforeEach(() => { const storage = new Map<string, string>(); Object.defineProperty(globalThis, "localStorage", { configurable: true, value: { getItem: (key: string) => storage.get(key) ?? null, setItem: (key: string, value: string) => storage.set(key, value), removeItem: (key: string) => storage.delete(key) } }); });
  it("persists only unsent comment text and anchor for an issue", () => {
    saveDraft("issue-1", { body: "未发送", anchor: { paper_id: "paper", page_number: 4, quote: "证据" } });
    expect(loadDraft("issue-1")).toEqual({ body: "未发送", anchor: { paper_id: "paper", page_number: 4, quote: "证据" } });
    clearDraft("issue-1");
    expect(loadDraft("issue-1")).toEqual({ body: "", anchor: undefined });
  });
  it("ignores malformed storage", () => {
    localStorage.setItem("prooftrace.review-draft.issue-2", "not-json");
    expect(loadDraft("issue-2").body).toBe("");
  });
});
