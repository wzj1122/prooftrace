if (process.env.VITEST) {
  const { test } = await import("vitest");
  test.skip("Playwright two-user scenarios require a real backend and the e2e runner.", () => {});
} else {
  const { expect, test } = await import("@playwright/test");
  const { loginApi, openReviewDetail, requireBackend, seededReviewIssue, signIn } = await import("./helpers");

  test("two real users see presence, typing and a durable server comment", async ({ browser, request }) => {
    await requireBackend(request);
    const reviewer = await loginApi(request, "user_zhou");
    const { project, session, issue } = await seededReviewIssue(request, "user_lin");
    const contextA = await browser.newContext();
    const contextB = await browser.newContext();
    const pageA = await contextA.newPage();
    const pageB = await contextB.newPage();
    await signIn(pageA, "user_lin");
    await signIn(pageB, "user_zhou");
    const url = `/review.html?project=${project.id}&session=${session.id}&issue=${issue.id}`;
    await Promise.all([pageA.goto(url), pageB.goto(url)]);
    for (const page of [pageA, pageB]) await openReviewDetail(page);
    await expect(pageA.getByRole("heading", { name: "E2E authoritative comment" })).toBeVisible();
    await expect(pageB.getByRole("heading", { name: "E2E authoritative comment" })).toBeVisible();
    await expect(pageB.getByLabel("在线成员")).toContainText("林岚", { timeout: 15000 });
    const comment = `真实用户评论 ${crypto.randomUUID()}`;
    await pageA.getByRole("textbox", { name: "添加评论" }).fill(comment);
    await expect(pageB.getByRole("region", { name: "评论流" }).getByText(/林岚 正在输入/)).toBeVisible({ timeout: 10000 });
    await pageA.getByRole("button", { name: "发送评论" }).click();
    await expect(pageB.getByText(comment, { exact: true })).toBeVisible({ timeout: 15000 });
    await pageA.reload();
    await openReviewDetail(pageA);
    await expect(pageA.getByRole("textbox", { name: "添加评论" })).toHaveValue("");
    await expect(pageA.getByText(comment, { exact: true })).toBeVisible();
    await contextA.close();
    await contextB.close();
    expect(reviewer.token).toBeTruthy();
  });

  test("offline recovery preserves a draft and reconnects with snapshot reconciliation", async ({ browser, request }) => {
    await requireBackend(request);
    const { project, session, issue } = await seededReviewIssue(request, "user_lin");
    const context = await browser.newContext();
    const page = await context.newPage();
    await signIn(page, "user_lin");
    await page.goto(`/review.html?project=${project.id}&session=${session.id}&issue=${issue.id}`);
    await openReviewDetail(page);
    await expect(page).toHaveURL(new RegExp(`issue=${issue.id}`));
    await expect(page.getByRole("heading", { name: "E2E authoritative comment" })).toBeVisible();
    await expect(page.getByRole("status").filter({ hasText: "正在连接实时协作" })).toBeHidden({ timeout: 15000 });
    await expect(page.getByRole("button", { name: "立即重连" })).toBeHidden({ timeout: 15000 });
    const draft = `离线草稿 ${crypto.randomUUID()}`;
    await context.setOffline(true);
    await expect(page.getByRole("status").filter({ hasText: /实时连接中断|当前离线/ })).toBeVisible({ timeout: 15000 });
    await page.getByRole("textbox", { name: "添加评论" }).fill(draft);
    await expect(page.getByRole("textbox", { name: "添加评论" })).toHaveValue(draft);
    await page.getByRole("button", { name: "立即重连" }).click();
    await context.setOffline(false);
    await expect(page.getByRole("button", { name: "立即重连" })).toBeHidden({ timeout: 20000 });
    await expect(page.getByRole("textbox", { name: "添加评论" })).toHaveValue(draft);
    await page.getByRole("button", { name: "发送评论" }).click();
    await expect(page.getByText(draft, { exact: true })).toBeVisible({ timeout: 15000 });
    await expect(page.getByRole("textbox", { name: "添加评论" })).toHaveValue("");
    await page.reload();
    await openReviewDetail(page);
    await expect(page.getByRole("textbox", { name: "添加评论" })).toHaveValue("");
    await expect(page.getByText(draft, { exact: true })).toBeVisible();
    await context.close();
  });
}
