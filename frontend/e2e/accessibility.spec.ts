import { createRequire } from "node:module";
import { readFile } from "node:fs/promises";

if (process.env.VITEST) {
  const { test } = await import("vitest");
  test.skip("Playwright accessibility scenarios require the e2e runner and built frontend.", () => {});
} else {
  const { expect, test } = await import("@playwright/test");
  const { loginApi, requireBackend, seededProject, signIn } = await import("./helpers");

  test("workspace, review and delivery expose no serious Axe violations", async ({ page, request }) => {
    await requireBackend(request);
    const { token } = await loginApi(request);
    const { project } = await seededProject(request, token);
    await signIn(page);
    const axePath = createRequire(import.meta.url).resolve("axe-core/axe.min.js");
    const axeSource = await readFile(axePath, "utf8");
    for (const route of ["workspace", "review", "delivery"]) {
      await page.goto(`/${route}.html?project=${project.id}`);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await page.addScriptTag({ content: axeSource });
      const violations = await page.evaluate(async () => {
        const axe = (window as Window & { axe: { run: () => Promise<{ violations: { id: string; impact: string | null; nodes: { target: string[] }[] }[] }> } }).axe;
        const result = await axe.run();
        return result.violations.filter((violation) => violation.impact === "critical" || violation.impact === "serious").map((violation) => ({ id: violation.id, impact: violation.impact, nodes: violation.nodes.length, targets: violation.nodes.slice(0, 8).map((node) => node.target.join(" ")) }));
      });
      expect(violations, `${route} serious/critical accessibility violations`).toEqual([]);
    }
  });
}
