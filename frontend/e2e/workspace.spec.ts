if (process.env.VITEST) {
  const { test } = await import("vitest");
  test.skip("Playwright workspace scenarios require a real backend and the e2e runner.", () => {});
} else {
  const { expect, test } = await import("@playwright/test");
  const { backendUrl, createMatrix, loginApi, openWorkspacePapers, requireBackend, seededProject, signIn } = await import("./helpers");

  test.beforeEach(async ({ request }) => { await requireBackend(request); });
  test("real matrix autosave and authenticated PDF rendering", async ({ page, request }) => {
    const { token } = await loginApi(request);
    const { project, papers } = await seededProject(request, token);
    const ready = papers.filter((paper: { parse_status: string }) => paper.parse_status === "ready");
    expect(ready.length).toBeGreaterThan(0);
    const matrix = await createMatrix(request, token, project.id, ready.map((paper: { id: string }) => paper.id));
    await signIn(page);
    await page.goto(`/workspace.html?project=${project.id}&matrix=${matrix.id}`);
    const cell = page.getByRole("gridcell").first();
    await expect(cell).toBeVisible();
    await cell.focus();
    await cell.press("Enter");
    const editor = page.getByRole("textbox", { name: /编辑 研究方法/ }).first();
    await editor.fill(`E2E 自动保存 ${crypto.randomUUID()}`);
    await editor.press("Escape");
    await expect(cell.locator(".save-saved")).toBeVisible({ timeout: 10000 });
    await openWorkspacePapers(page);
    await page.getByRole("button", { name: `打开 ${ready[0].title} 原文` }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await expect(page.getByRole("img", { name: /第 1 页/ })).toBeVisible({ timeout: 20000 });
  });

  test("authenticated PDF upload reaches server-side parsing", async ({ page, request }) => {
    const { token } = await loginApi(request);
    const { project, papers } = await seededProject(request, token);
    const source = papers.find((paper: { parse_status: string }) => paper.parse_status === "ready");
    expect(source).toBeTruthy();
    const pdf = await request.get(`${backendUrl}/v1/papers/${source.id}/content`, { headers: { Authorization: `Bearer ${token}` } });
    expect(pdf.ok()).toBeTruthy();
    const fileName = `e2e-upload-${crypto.randomUUID()}.pdf`;
    await signIn(page);
    await page.goto(`/workspace.html?project=${project.id}`);
    await openWorkspacePapers(page);
    await page.getByRole("button", { name: "上传论文", exact: true }).click();
    await page.getByLabel("上传论文").locator('input[type="file"]').setInputFiles({ name: fileName, mimeType: "application/pdf", buffer: await pdf.body() });
    await page.getByRole("button", { name: "上传 1 个文件" }).click();
    await expect(page.getByRole("dialog", { name: "上传论文" })).toBeHidden({ timeout: 15000 });
    const uploaded = page.getByRole("article").filter({ hasText: fileName.replace(/\.pdf$/, "") });
    await expect(uploaded).toBeVisible({ timeout: 15000 });
    await expect(uploaded.getByText("可阅读", { exact: true })).toBeVisible({ timeout: 20000 });
    const listed = await request.get(`${backendUrl}/v1/projects/${project.id}/papers`, { headers: { Authorization: `Bearer ${token}` } });
    const stored = (await listed.json()).items.find((paper: { file_name: string }) => paper.file_name === fileName);
    expect(stored.parse_status).toBe("ready");
    expect(stored.page_count).toBeGreaterThan(0);
  });

  test("409 retains the local edit and retries against the server version", async ({ page, request }) => {
    const { token } = await loginApi(request);
    const { project, papers } = await seededProject(request, token);
    const matrix = await createMatrix(request, token, project.id, [papers[0].id]);
    await signIn(page);
    await page.goto(`/workspace.html?project=${project.id}&matrix=${matrix.id}`);
    const cell = page.getByRole("gridcell").first();
    await cell.press("Enter");
    const localValue = `保留本地修改 ${crypto.randomUUID()}`;
    await page.getByRole("textbox", { name: /编辑 研究方法/ }).fill(localValue);
    const serverCell = matrix.cells[0];
    const changed = await request.patch(`${backendUrl}/v1/matrices/${matrix.id}/cells/${serverCell.id}`, { headers: { Authorization: `Bearer ${token}`, "If-Match": String(serverCell.version) }, data: { value: "服务器先完成", status: serverCell.status } });
    expect(changed.ok()).toBeTruthy();
    await expect(page.getByRole("dialog", { name: "版本冲突" })).toBeVisible({ timeout: 10000 });
    await expect(page.getByRole("dialog")).toContainText(localValue);
    await page.getByRole("button", { name: "保留我的修改并重试" }).click();
    await expect(page.getByRole("dialog", { name: "版本冲突" })).toBeHidden();
    await expect(cell.locator(".save-saved")).toBeVisible({ timeout: 10000 });
  });
}
