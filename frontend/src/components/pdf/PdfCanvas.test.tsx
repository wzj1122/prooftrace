import { describe, expectTypeOf, it } from "vitest";
import type { components } from "@/lib/api.generated";
import type { PaperSearchResponse } from "./PdfCanvas";

describe("PDF search response", () => {
  it("uses the generated live search response type", () => {
    expectTypeOf<PaperSearchResponse>().toEqualTypeOf<components["schemas"]["PaperSearchOut"]>();
  });
});
