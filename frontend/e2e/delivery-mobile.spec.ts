if (process.env.VITEST) {
  const { test } = await import("vitest");
  test.skip("Playwright delivery scenarios require a real backend and the e2e runner.", () => {});
} else {
  const { expect, test } = await import("@playwright/test");
  const { backendUrl, loginApi, requireBackend, seededProject, signIn } = await import("./helpers");

  test.use({ viewport: { width: 390, height: 844 } });
  test.beforeEach(async ({ request }) => { await requireBackend(request); });
  test("backend report preview, authenticated export and 390px layout", async ({ page, request }) => {
    const { token } = await loginApi(request);
    const { project } = await seededProject(request, token);
    const reportResponse = await request.post(`${backendUrl}/v1/projects/${project.id}/reports`, { headers: { Authorization: `Bearer ${token}`, "Idempotency-Key": crypto.randomUUID() }, data: { format: "pdf", include_resolved: true } });
    expect(reportResponse.ok()).toBeTruthy();
    const report = await reportResponse.json();
    await signIn(page);
    await page.goto(`/delivery.html?project=${project.id}&report=${report.id}`);
    await expect(page.getByRole("heading", { name: "交付台" })).toBeVisible();
    await expect(page.getByRole("region", { name: /待办|进行中|待复核|完成|阻塞/ })).toHaveCount(5);
    await page.getByRole("button", { name: "预览报告" }).click();
    await expect(page.getByRole("dialog", { name: "后端报告预览" })).toContainText(project.name);
    await page.getByRole("button", { name: "关闭", exact: true }).last().click();
    await page.getByRole("button", { name: "导出报告" }).click();
    await page.getByLabel("Markdown").check();
    await page.getByRole("button", { name: "生成所选格式" }).click();
    const markdownJob = page.getByRole("dialog", { name: "导出报告" }).locator("article").filter({ hasText: "markdown" });
    const downloadButton = markdownJob.getByRole("button", { name: "下载", exact: true });
    await expect(downloadButton).toBeVisible({ timeout: 20000 });
    const downloadPromise = page.waitForEvent("download");
    await downloadButton.click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toMatch(/\.md$/);
    await page.getByRole("button", { name: "关闭", exact: true }).last().click();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow).toBeLessThanOrEqual(1);
  });
}
