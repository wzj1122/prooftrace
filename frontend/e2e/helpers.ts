import { expect, type APIRequestContext, type Page } from "@playwright/test";

export const backendUrl = process.env.E2E_BACKEND_URL ?? "http://127.0.0.1:8000";
export async function requireBackend(request: APIRequestContext) {
  const response = await request.get(`${backendUrl}/health`, { timeout: 5000 });
  if (!response.ok()) throw new Error(`A real ProofTrace backend is required at ${backendUrl}/health`);
}
export async function loginApi(request: APIRequestContext, memberId = "user_lin") {
  const response = await request.post(`${backendUrl}/v1/auth/demo-login`, { data: { member_id: memberId } });
  if (!response.ok()) throw new Error(`Demo login failed: ${response.status()} ${await response.text()}`);
  const body = await response.json();
  return { token: body.access_token as string, user: body.user as { id: string; name: string } };
}
export async function signIn(page: Page, memberId = "user_lin") {
  await page.goto("/workspace.html");
  await page.getByRole("button", { name: "Sign in" }).click();
  const names: Record<string, string> = { user_lin: "林岚", user_zhou: "周予", user_chen: "陈老师" };
  await page.getByRole("button", { name: new RegExp(`${names[memberId]} ${memberId}`) }).click();
  await expect(page.getByRole("button", { name: names[memberId], exact: true })).toBeVisible();
}
export async function openReviewDetail(page: Page) {
  if ((page.viewportSize()?.width ?? 1280) <= 720) {
    const detailTab = page.getByRole("button", { name: "详情", exact: true });
    await expect(detailTab).toBeVisible({ timeout: 15000 });
    await detailTab.click();
    await expect(detailTab).toHaveAttribute("aria-pressed", "true");
  }
  await expect(page.getByRole("complementary", { name: "问题详情" })).toBeVisible();
}
export async function openWorkspacePapers(page: Page) {
  if ((page.viewportSize()?.width ?? 1280) <= 720) {
    const paperTab = page.getByRole("button", { name: "论文", exact: true });
    await expect(paperTab).toBeVisible({ timeout: 15000 });
    await paperTab.click();
    await expect(paperTab).toHaveAttribute("aria-pressed", "true");
  }
  await expect(page.getByRole("button", { name: "上传论文", exact: true })).toBeVisible();
}
export async function seededProject(request: APIRequestContext, token: string) {
  const response = await request.get(`${backendUrl}/v1/projects`, { headers: { Authorization: `Bearer ${token}` } });
  if (!response.ok()) throw new Error("No accessible real project; seed the demo backend first.");
  const projects = (await response.json()).items;
  if (!projects.length) throw new Error("No accessible real project; seed the demo backend first.");
  const project = projects[0];
  const papersResponse = await request.get(`${backendUrl}/v1/projects/${project.id}/papers`, { headers: { Authorization: `Bearer ${token}` } });
  const papers = (await papersResponse.json()).items;
  return { project, papers };
}
export async function createMatrix(request: APIRequestContext, token: string, projectId: string, paperIds: string[]) {
  const response = await request.post(`${backendUrl}/v1/projects/${projectId}/matrices`, { headers: { Authorization: `Bearer ${token}`, "Idempotency-Key": crypto.randomUUID() }, data: { name: `E2E matrix ${crypto.randomUUID()}`, paper_ids: paperIds, rows: [{ key: "method", label: "研究方法", prompt: "核对研究设计" }] } });
  if (!response.ok()) throw new Error(`Matrix creation failed: ${response.status()} ${await response.text()}`);
  return response.json();
}
export async function seededReviewIssue(request: APIRequestContext, memberId = "user_lin") {
  const owner = await loginApi(request, memberId);
  const { project, papers } = await seededProject(request, owner.token);
  const sessionResponse = await request.post(`${backendUrl}/v1/projects/${project.id}/review-sessions`, { headers: { Authorization: `Bearer ${owner.token}`, "Idempotency-Key": crypto.randomUUID() }, data: { title: `E2E collaboration ${crypto.randomUUID()}`, mode: "cross_paper", paper_ids: papers.map((paper: { id: string }) => paper.id), claim_ids: [] } });
  if (!sessionResponse.ok()) throw new Error(`Review session creation failed: ${sessionResponse.status()} ${await sessionResponse.text()}`);
  const session = await sessionResponse.json();
  const issueResponse = await request.post(`${backendUrl}/v1/review-sessions/${session.id}/issues`, { headers: { Authorization: `Bearer ${owner.token}`, "Idempotency-Key": crypto.randomUUID() }, data: { title: "E2E authoritative comment", description: "Verify realtime collaboration without mocks.", issue_type: "other", severity: "minor", resolution_criteria: "Both users observe the same server comment.", assignee_id: owner.user.id, source: "human" } });
  if (!issueResponse.ok()) throw new Error(`Review issue creation failed: ${issueResponse.status()} ${await issueResponse.text()}`);
  return { owner, project, papers, session, issue: await issueResponse.json() };
}
