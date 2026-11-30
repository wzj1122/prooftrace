# ProofTrace 公网站点完整测试报告

- **测试日期**：2026-11-30
- **测试人**：Qoder（自动化代理测试）
- **被测站点**：<https://prooftrace-htij20m1hap.qoder.zone>
- **后端 API**：`https://prooftrace-api-356958-7-1318738503.sh.run.tcloudbase.com/v1`
- **测试方式**：Qoder 内置 CDP 浏览器人工走查 + Playwright（Chromium/CDP，headless，DPR=2）自动化矩阵
- **测试账号**：林岚 `user_lin`（Owner）、周予 `user_zhou`（Editor）、陈老师 `user_chen`（Viewer）
- **演示数据基线**：1 个项目、5 篇合成论文、1 个 active 审稿场次、5 个审稿问题（2 已解决）、任务看板 5 张卡、测试开始时报告历史为 0
- **证据目录**：`artifacts/prooftrace/live-test/`（截图、脚本、原始日志 results-*.json）

---

## 1. 结论摘要

| 维度 | 结果 |
|---|---|
| 冒烟（S1–S4） | 全部通过 |
| 工作台（W1–W12） | 主流程通过；W7 键盘排序、W10 活动标签、W3 适应宽度有缺陷 |
| 审稿室（R1–R13） | 高亮对齐、详情去 UUID、评论草稿/实时协作通过；**PDF 翻页/搜索被锚点页锁死**、提交复核状态机不匹配、负责人不可改派等问题 |
| 交付台（D1–D10） | 统计/筛选/看板/移动/预览/四格式导出/历史全部通过；任务抽屉缺问题类型、时间显示时区错误 |
| 实时协作（C1–C5） | 全部通过（在线人数、输入中、评论实时同步、断线横幅与自动重连、409 版本冲突、匿名引导） |
| 权限（P1–P3） | 大部分通过；**Viewer 可创建报告（202）且导出按钮可用**；Viewer 仍看到创建问题按钮 |
| 响应式（V1–V4） | 1525/1440/1280/960/853/390 三页均无整页横向滚动，390 面板切换/看板单列通过；**PDF 工具栏在 1280/900/633/390 控件重叠** |
| 异常/边界（E） | E4 过期登录、E5 带 page 深链、E7 PDF 失败重试通过；E8 报告失败注入未执行 |
| 无障碍（A1–A5） | 焦点陷阱/Esc、矩阵键盘、减少动效通过；axe 报 2 处 serious（`aria-prohibited-attr`） |

**共记录缺陷 22 项：P1 × 6、P2 × 9、P3 × 7。** 建议修复 P1 后再对外演示，尤其是审稿 PDF 翻页锁死、PDF 工具栏重叠、时间差 8 小时、Viewer 创建报告四项。

> **重要提醒（2026-11-30 17:00）**：测试期间本地工作区出现了 19 个源码文件的**未提交修改**（`backend/app/models/types.py`、`routers/reports.py`、`services/issue_service.py`、`ReviewPage.tsx`、`PdfCanvas.tsx`、`ErrorState.tsx`、`DeliveryPage.tsx`、`review.css.ts` 等），内容与本次缺陷一一对应，并非本测试报告提交，也**尚未发布到公网**（17:02 复测公网审稿室翻页仍停在第 5 页、`.pdf-highlights` 仍无 role）。请确认这些改动是否为你/其他会话的修复；如需保留，建议先跑 `npm run lint && typecheck && test` 与本地 e2e，再重新发布并从本报告第 2 节逐项回归。

---

## 2. 缺陷记录

### B-20261130-01（P1）审稿室 PDF 翻页 / 页码输入 / 原文搜索全部失效

- **环境**：Linux / Chromium（Playwright 1.65）/ 缩放 100% / DPR=2 / 1280×900
- **账号**：林岚
- **页面**：`review.html?project=bcdde319-…&session=e70d0fed-…&issue=1c54d164-…&page=5`
- **前置状态**：选中「综述结论强度超过当前证据」，PDF 停在第 5 页
- **复现步骤**：
  1. 点「下一页」；
  2. 页码输入框改为 8；
  3. 搜索原文输入 `page 8/18` 并点「搜索」。
- **期望**：分别翻到第 6、8、8 页。
- **实际**：画布始终 `第 5 页，共 18 页`；搜索无报错也不跳转。对照工作台 PDF 同一论文翻页/搜索正常（下一页→2、页码→8、搜索→3）。
- **稳定性**：必现
- **证据**：`run-b.log` R5 三项；`review-pdf-633.png`；代码 [ReviewPage.tsx:36](file:///home/wzj/文档/Qoder%20CN/qoder/frontend/src/features/review/ReviewPage.tsx#L36)、[ReviewPage.tsx:136](file:///home/wzj/文档/Qoder%20CN/qoder/frontend/src/features/review/ReviewPage.tsx#L136)（`onPageChange={() => undefined}`）、[PdfEvidenceViewer.tsx:41](file:///home/wzj/文档/Qoder%20CN/qoder/frontend/src/features/review/PdfEvidenceViewer.tsx#L41)（`pageRequest` 覆盖内部页）
- **原因**：审稿室把 URL 的 `page` 作为 `pageRequest` 永久传入，内部 `goTo` 更新被覆盖，且 `onPageChange` 是空函数，URL 永不更新。

### B-20261130-02（P1）审稿室 PDF 工具栏控件重叠（搜索被“原文件”覆盖）

- **环境**：DPR=2；宽度 1280 / 900 / 633 / 390
- **页面**：审稿室深链（同上）
- **复现**：测量「搜索」与「原文件」按钮矩形交叠面积。
- **期望**：0 交叠。
- **实际**：交叠面积 1280→1152px²、900→1512px²、633→972px²、390→1116px²；1024/800/720 无交叠。633 时自动化点击报 “Element is covered by another element”。
- **稳定性**：必现
- **证据**：`run-c.log` R5/V3 sweep；`review-pdf-633.png`、`review-pdf-390.png`；`styles/components.css:26`（flex-wrap 仅换行，搜索行内容仍溢出）、`review.css.ts:49`（≤720 仅 flex-wrap）
- **影响**：这些宽度下无法用鼠标点「搜索」，键盘/触屏亦受遮挡。

### B-20261130-03（P1）Qoder Sites 浮标遮挡弹窗主操作按钮

- **环境**：DPR=2；宽度 390、633
- **页面**：`workspace.html?project=…&session=e70d0fed-…`
- **复现**：窄视口打开「创建审稿问题」弹窗，检视底部主按钮中心 `elementFromPoint`。
- **期望**：主按钮可点击。
- **实际**：633 宽下按钮中心被 `QODER-SITES-BADGE`（Made with Qoder 浮标）覆盖，自动化点击报 “Element is covered by another element”，人工无法提交；390 截图中浮标同样压在底部主按钮右下方；1280 正常。
- **稳定性**：必现（633）；390 视觉遮挡
- **证据**：内置浏览器 633 实测（`elementFromPoint` = `QODER-SITES-BADGE`）与截图；`modal-390.png`；`app/globals.css:57` 的 64px 底部安全区不作用于弹窗 fixed footer。

### B-20261130-04（P1）时间戳把 UTC 当本地时间显示，整体慢 8 小时（含截止时间）

- **环境**：UTC+8（CST）系统
- **页面**：审稿室详情/评论区、交付台报告历史、矩阵检查器
- **复现**：
  1. 林岚在测试问题发评论；
  2. `GET /v1/issues/{id}/comments` 返回 `created_at: "2026-11-30T08:24:10.020326"`（无时区后缀）；
  3. 页面显示 `11-30 08:24`，本机本地时间 `16:24`。
- **对照**：报告预览 `generated_at: "2026-11-30T08:45:49.819900+00:00"`（带 +00:00）页面正确显示 `16:45`；同一份报告历史 `created_at` 无后缀却显示 `08:45`。
- **影响**：截止时间“11-30 18:00”实际本地为次日 02:00；评论/报告时间全部错 8 小时。
- **稳定性**：必现
- **证据**：`run-b.log` R7/R11；`run-b2.log` D9；`report-export.md` 中 `Due: 2026-11-30T18:00:00`；代码 [format.ts:1](file:///home/wzj/文档/Qoder%20CN/qoder/frontend/src/lib/format.ts#L1) 直接 `new Date(value)`。

### B-20261130-05（P1）Viewer（陈老师）可创建报告，交付台“导出报告”按钮可用

- **环境**：viewer 登录；API 直调（两轮独立验证）
- **复现**：陈老师 `POST /v1/projects/{project}/reports`（`{"format":"markdown"}`）→ **202 Accepted**，实际生成报告 v5、v6，`created_by` 均为陈老师；交付台“导出报告”按钮对 viewer 可见且未禁用。
- **期望**：只读角色写接口 403（测试计划 P2）。
- **对照**：同角色 `POST /v1/review-sessions/{session}/issues` → 403 `FORBIDDEN`；`PATCH /v1/issues/{id}` → 403；`POST /transitions` → 403；`POST /review-sessions` → 403。
- **稳定性**：必现
- **证据**：`run-b2.log` P2；`agent-perm-results.json`（B5：report_id 994fd664…，created_by=v viewer，version 6）；`viewer-delivery.png`；`viewer-workspace.png`；代码 [reports.py:24](file:///home/wzj/文档/Qoder%20CN/qoder/backend/app/routers/reports.py#L24) 使用 `require_project_role(*ALL_ROLES)`。
- **备注**：若“允许 viewer 导出”是产品决策，应同步 UI 文案与权限矩阵，并限制报告生成的资源消耗。

### B-20261130-06（P1）“提交复核”从“处理中”直接被状态机拒绝，却被提示为“问题版本冲突”

- **环境**：1280 DPR2；林岚
- **页面**：审稿室测试问题 `ef6a463b-…`（assigned，无新增证据）
- **复现**：详情点「提交复核」→ 填写复核说明 → 确认。
- **期望**：按计划进入“待复核”，或按钮置灰并提示“请先补充证据”。
- **实际**：后端 `409 INVALID_TRANSITION`（assigned 只能到 evidence_added），前端按任何 409 弹「问题版本冲突」，显示“服务器当前状态 assigned”，误导用户且流程无法前进。
- **稳定性**：必现
- **证据**：内置浏览器冲突框截图；`run-b.log` 冲突；代码 [IssueDetail.tsx:17](file:///home/wzj/文档/Qoder%20CN/qoder/frontend/src/features/review/IssueDetail.tsx#L17)（assigned → pending_recheck）、[issue_service.py:15](file:///home/wzj/文档/Qoder%20CN/qoder/backend/app/services/issue_service.py#L15)（assigned→{evidence_added,dismissed}）、[ReviewPage.tsx:105](file:///home/wzj/文档/Qoder%20CN/qoder/frontend/src/features/review/ReviewPage.tsx#L105)（所有 409 都按版本冲突处理）。

### B-20261130-07（P2）深链只带 issue 不带 page 时 PDF 停在第 1 页且无高亮

- **页面**：`review.html?…&issue=1c54d164-…`（无 `page`）
- **实际**：画布第 1 页、无高亮；面板头却显示“已定位第 5 页”。带 `&page=5` 的深链与刷新恢复均正常（E5 通过）。
- **期望**：未给 page 时应回退到问题锚点页。
- **证据**：`run-b.log` R3/R13。

### B-20261130-08（P2）矩阵列头 `Alt+←/→` 排序不可达（列头不可聚焦）

- **页面**：工作台文献矩阵
- **复现**：`th.tabIndex === -1`，`focus()` 后 `document.activeElement` 仍是按钮；按 Alt+→ 无反应。
- **对照**：鼠标拖拽列头排序成功，PATCH 200 并刷新保持。
- **证据**：内置浏览器实测；代码 [LiteratureMatrix.tsx:54](file:///home/wzj/文档/Qoder%20CN/qoder/frontend/src/features/workspace/LiteratureMatrix.tsx#L54)（onKeyDown 挂在无 tabIndex 的 th 上）。

### B-20261130-09（P2）负责人下拉只能选“当前成员/当前负责人”，无法改派第三方成员

- **页面**：审稿室详情
- **实际**：初始选项 `暂不分配 / 林岚（当前成员）/ 周予`；改派给林岚后，周予选项消失，无法再改回，也从未列出陈老师。
- **期望**：列出项目成员（后端已有 `GET /projects/{id}/members`）。
- **证据**：`run-b.log` R9；代码 [IssueDetail.tsx:19](file:///home/wzj/文档/Qoder%20CN/qoder/frontend/src/features/review/IssueDetail.tsx#L19)。测试后已用 API 将演示问题负责人恢复为周予。

### B-20261130-10（P2）审稿问题列表没有“清除筛选”；“待处理”标签语义错误

- **实际**：状态下拉 `value=active`、显示“待处理”，但列表包含处理中问题；改筛选后无“清除筛选”按钮（矩阵/交付台都有）。
- **期望**：提供清除筛选；“全部未解决”与“待处理(open)”区分。
- **证据**：`run-b.log` R2；代码 [ReviewIssueList.tsx:12](file:///home/wzj/文档/Qoder%20CN/qoder/frontend/src/features/review/ReviewIssueList.tsx#L12)。

### B-20261130-11（P2）检查器“活动”标签空白且无空态

- **页面**：工作台检查器 → 活动
- **实际**：加载完成后整个面板空白；`GET /projects/{id}/activity?target_id=…` 返回 `{"items":[]}`，前端渲染空 `<ol>`。
- **期望**：显示“暂无活动”或说明。
- **证据**：内置浏览器实测；`CellInspector.tsx:26`。

### B-20261130-12（P2）Viewer 工作台仍暴露多个写入口

- **实际**：只读徽标正确，上传/编辑铅笔隐藏，但：顶部“创建审稿问题”按钮可见可点；矩阵每个单元格的“＋ 从…创建问题”共 25 个仍可见；审稿详情评论区输入框与“发送评论”仍可用。点击提交后才 403。
- **期望**：按 canEdit 隐藏/禁用所有写入口。
- **证据**：`run-b2.log` P1；`agent-perm-results.json`（A1/A2/A3：createIssueVisible=true、matrixCellPlus=25、commentBox=true）；`viewer-workspace.png`；`WorkspacePage.tsx:127`、`LiteratureMatrix.tsx:61`、`CommentThread.tsx`（未按 canEdit 限制）。

### B-20261130-13（P2）axe `aria-prohibited-attr`：多个无 role 的 div 使用 aria-label

- **页面**：审稿室 PDF（有高亮时）、工作台检查器、选区工具条
- **实际**：axe 4.11 命中 `aria-prohibited-attr`（serious/incomplete 会随渲染时序变化）：
  - `<div class="pdf-text-layer" aria-label="第 1 页可选文字">`（无 role）
  - `<div class="pdf-highlights" aria-label="本页证据高亮">`（无 role；空层时为 violation，有按钮时降级 incomplete）
  - 同类：`.review-presence`、`.selection-toolbar`、`.pdf-evidence-strip`
- **期望**：加 `role="group"/"presentation"` 或移除 aria-label。
- **证据**：`run-c.log` A4（2 个 violation 节点）；`agent-a11y-axe-incomplete.json`；`axe-review.png`；`PdfCanvas.tsx:201`、`HighlightLayer.tsx:10`。

### B-20261130-14（P2）导出报告含裸 UUID 与英文枚举

- **实际**：
  - Markdown：`Type: overstated_claim`、`Status: assigned`、`Assignee: e1adf862-…`、`Due: 2026-11-30T18:00:00`，共 9 个转义 UUID；
  - CSV：17 个裸 UUID；
  - PNG：图谱节点标签 `c_ab6cf578_c864_559a_a5b6_496fc2cc8bd8`。
- **期望**：交付文档使用中文枚举与成员姓名（与 UI 一致）。
- **证据**：`report-export.md`；`agent-report-export-verify.json`。

### B-20261130-15（P3）ErrorState 重试按钮文案为英文 “Retry”

- **页面**：PDF 加载失败等
- **实际**：`PDF 加载失败` + 英文 “Retry”；计划要求“重试”。
- **证据**：`pdf-error.png`、`run-d.log`；`ErrorState.tsx` 硬编码 `Retry`。

### B-20261130-16（P3）“适应宽度”在已缩放时无效

- **实际**：PDF 放大到 125%/150% 后点“适应宽度”，仍保持 125%/150%；两个分支计算完全相同。
- **证据**：`run-c.log` W3（wFitZoom=125%）；`PdfCanvas.tsx:105`。

### B-20261130-17（P3）任务详情抽屉缺少问题类型，角色显示英文

- **实际**：抽屉显示 阻塞/处理中/AI 建议，但无“结论过强/方法不符”；负责人显示“周予（editor）”。
- **期望**：显示问题类型中文、角色中文（如“编辑”）。
- **证据**：`run-b.log` D6；`TaskDetailDrawer.tsx`。

### B-20261130-18（P3）创建问题弹窗严重度显示英文枚举

- **实际**：`blocker/major/minor/suggestion`；类型已是中文。
- **证据**：`modal-390.png`；`CreateIssueDialog.tsx:46`。

### B-20261130-19（P3）无报告时“预览报告”直接禁用，未提供“尚无报告快照”空态

- **实际**：按钮 disabled，锚定率显示“— / 尚未生成报告”（与 D1 一致）；点击无反馈。
- **期望**（按测试计划）：EmptyState「尚无报告快照」。
- **证据**：`run-b.log` D1（previewDisabled=true）。

### B-20261130-20（P3）合成 PDF 正文长标题在页面右缘被裁切

- **实际**：论文 5 第 1 页标题 “Digital Note-Taking Tools … A Cluster Randomi” 被截断。
- **说明**：更可能是后端合成 PDF 的排版问题，非前端 PDF.js；记录备查。

### B-20261130-21（P2）CSV 报告证据列全空，与快照统计不一致

- **实际**：CSV 5 行问题数据中 `anchors` 全空、`evidence_count` 全为 0、无证据明细；同报告预览快照为 13 条证据、13 个有效锚点、每条证据 issue_id 均为 null。
- **期望**：CSV 至少包含证据计数/锚点信息，与 PDF/Markdown 报告一致。
- **证据**：`agent-report-export-verify.json`（CSV 93905fcb，2171 B，14 列 5 行）。

### B-20261130-22（P3）导出渲染细节：PDF 字体未内嵌、PNG 多空节点、Markdown 版本重复

- **实际**：
  - PDF（2 页）未内嵌中文字体，英文标题出现 “I ssues / U nresolved R isks” 字距异常；
  - PNG 图谱 2 个 claim 节点，但统计 claims=1，多出的节点标签为内部 ID；
  - Markdown v5 与 v4 字节完全相同（viewer 重复导出一致内容）。
- **期望**：内嵌字体、节点数与统计一致、重复导出应有明确语义（或去重）。
- **证据**：`agent-report-export-verify.md`。

---

## 3. 模块结果明细

### 3.1 冒烟（全通过）

| # | 结果 | 证据 |
|---|---|---|
| S1 | PASS 登录林岚，右上显示林岚，项目/矩阵加载 | `run-a.log` |
| S2 | PASS 三页导航无白屏；1525/1440/1280/960/853/390 下 `scrollWidth-innerWidth=0` | `run-a.log` |
| S3 | PASS 干净冒烟无 Console error、无失败请求、无 CORS | `run-a.log` |
| S4 | PASS 刷新保持登录（60 分钟内） | `run-a.log` |

### 3.2 证据工作台

| # | 结果 | 备注 |
|---|---|---|
| W1 | PASS | 5 篇、版本 1、可阅读 |
| W2 | PASS | 搜索 Measuring 仅 1 篇；清空恢复 5 篇 |
| W3 | PASS（功能） | DPR2 canvas 848×1199 CSS / 1696×2398 像素，左右留白 134/134，居中满宽；翻页/缩放/搜索/下载正常；适应宽度见 B-16 |
| W4 | PASS | 选区工具条“已选择第 1 页文字”，三按钮启用，高亮与文字重合 |
| W5 | PASS | Esc 关闭，无残留遮罩，焦点回触发按钮 |
| W6 | PASS | 表头“论文 1..5”，高 45px 非竖排，title 完整标题 |
| W7 | 部分 | 拖拽排序成功、PATCH 200、刷新保持；Alt+方向键不可达 B-08 |
| W8 | PASS | 编辑自动保存“已保存”，刷新仍在（测试值已恢复） |
| W9 | PASS | 证据图谱渲染节点/关系/主张卡，无空白 |
| W10 | 部分 | 证据/详情有内容；“活动”空 B-11；窄屏可收起并重新打开 |
| W11 | PASS | 空提交校验提示；填写后创建成功并给出“进入审稿室”链接 |
| W12 | PASS（未上传） | 多 PDF、单文件≤50MB 提示；实际未上传以免污染 |

### 3.3 共同审稿室

| # | 结果 | 备注 |
|---|---|---|
| R1 | PASS | active、1 人在线、问题列表 3/5（默认未解决筛选） |
| R2 | PASS | 状态/严重度/来源/我负责的/搜索均正确；无清除筛选 B-10 |
| R3 | PASS | 第 4 页；高亮矩形与文本行 top/left/width 完全一致（125/67/262）；`review-r3-page4.png` |
| R4 | PASS | 第 5 页；绿色高亮同坐标（125/67/215） |
| R5 | **FAIL** | 翻页/页码/搜索失效 B-01；工具栏重叠 B-02；适应宽度 B-16；下载原文件 PASS（paper_a-synthetic.pdf） |
| R6 | PASS | 选区工具条启用 |
| R7 | PASS（格式） | 姓名/MM-DD HH:mm/论文标题/页码，无 UUID；时区错 B-04 |
| R8 | PASS | “证据 · Digital No… 第 5 页 · 合成摘录…”，无裸 UUID |
| R9 | 部分 | 姓名显示正常；不能改派第三方 B-09 |
| R10 | 部分 | 按状态出现 提交复核/忽略 等；提交复核流程 B-06 |
| R11 | PASS | 草稿本地保存、切换问题恢复、发送后姓名/头像/时间、草稿清空；输入中提示（C2） |
| R12 | PASS | 三项 finish checks 展示（blocker 未通过、major 未分配未通过、pending_recheck 通过），未勾选时确认禁用；**未确认结束**以保留演示场次 |
| R13 | 部分 | 评论与选中态刷新保持；仅 issue 无 page 时页码丢失 B-07 |

### 3.4 交付台

| # | 结果 | 备注 |
|---|---|---|
| D1 | PASS | 总数 5 / 已解决 2(40%) / 阻塞 1 / 锚定率 —（尚未生成报告） |
| D2 | PASS | 统计卡筛选生效且 aria-pressed 正确 |
| D3 | PASS | 严重度=blocker→1、搜索“测量”→1、清除筛选→5 |
| D4 | PASS | 5 列 1/2/0/2/0，空列“暂无任务” |
| D5 | PASS | 测试问题移动至“阻塞”需填理由、成功、刷新保持（测试后已恢复处理中） |
| D6 | 部分 | 抽屉打开、严重度/状态/来源/负责人中文；缺问题类型、角色英文 B-17 |
| D7 | PASS | 无报告时预览禁用；导出后预览显示后端不可变快照（5 论文/5 问题/13 证据/13 有效锚点） |
| D8 | PASS（内容有缺陷） | PDF/Markdown/CSV/图谱 PNG 全部“可下载”；Markdown 下载 `prooftrace-v4.md`；CSV 证据列空 B-21、PDF 字体/PNG 节点 B-22、UUID/英文枚举 B-14 |
| D9 | PASS | 4 份历史状态正确、版本递增、可下载；时间时区错 B-04；报告内容 B-14；v5 与 v4 相同 B-22 |
| D10 | PASS | 390 看板单列（五列 x=29）、无横向滚动（随 V4） |

### 3.5 双人实时协作（全通过）

| # | 结果 | 备注 |
|---|---|---|
| C1 | PASS | 双人同场次显示“2 人在线” |
| C2 | PASS | 周予输入时林岚侧出现“周予 正在输入” |
| C3 | PASS | 周予评论无需刷新即出现在林岚侧；断网出现横幅“实时连接中断，正在重连…草稿已保留”，恢复后横幅消失并自动重连 |
| C4 | PASS | 并发 PATCH 同一版本：先 200，后 409 `VERSION_CONFLICT`；UI 已有明确冲突对话框（但见 B-06 误分类） |
| C5 | PASS | 匿名访问审稿室/工作台显示登录引导，无白屏 |

### 3.6 角色权限

| # | 结果 | 备注 |
|---|---|---|
| P1 | 部分 | 只读徽标、上传/编辑/流转/完成审稿/移动隐藏；仍显示创建问题按钮、25 个单元格“＋创建问题”、评论输入框、导出按钮 B-12/B-05 |
| P2 | **FAIL** | 创建问题/改问题/流转/建场次 403；**创建报告 202** B-05 |
| P3 | PASS | Owner 导出四格式、预览、关闭问题按钮可用（完成审稿未执行） |

### 3.7 高 DPI / 响应式

| # | 结果 | 备注 |
|---|---|---|
| V1 | PASS | DPR2 两层缓冲、满宽居中、高亮对齐（R3/R4） |
| V2 | 未直接执行 | 自动化无法设浏览器缩放；以 960/853 宽度近似，无横向滚动、布局正常 |
| V3 | PASS（除工具栏） | 1525/1440/1280 无整页横向滚动，矩阵内部可滚；PDF 工具栏重叠 B-02 |
| V4 | PASS（除工具栏） | 390 三页面板切换正常、看板单列、`scrollWidth≤innerWidth`；弹窗浮标遮挡 B-03 |

### 3.8 异常 / 边界 / 恢复

| # | 结果 | 备注 |
|---|---|---|
| E1 | 部分 | 匿名空态正确；无“空项目”账号可测 |
| E2 | PASS（观察） | 首屏有“正在恢复登录状态…/正在加载…”与 PDF Skeleton |
| E3 | 部分 | 断线横幅+快照轮询、PDF 失败态已验证；整页弱网重试未单测 |
| E4 | PASS | 手工把 sessionStorage 过期后刷新：提示“登录已过期，请重新选择演示成员”，出现 Sign in，无无限 401 |
| E5 | PASS（带 page） | issue+page=5 刷新后仍第 5 页、有高亮、选中正确；仅 issue 见 B-07 |
| E6 | PASS（观察） | 长英文标题换行/省略，未撑破布局 |
| E7 | PASS | 拦截 PDF 请求→“PDF 加载失败”+Retry+原文件；恢复网络点 Retry 后成功渲染（英文文案 B-15） |
| E8 | 未执行 | 未注入后端报告生成失败；重试按钮逻辑存在 |

### 3.9 无障碍 / 键盘

| # | 结果 | 备注 |
|---|---|---|
| A1 | PASS | 弹窗 Tab 10 次/Shift+Tab 焦点始终在对话框内；Esc 关闭且焦点回“导出报告” |
| A2 | PASS | 单元格 Tab 聚焦、方向键切换选中、Enter 进入编辑、Esc 退出 |
| A3 | PASS（抽查） | 对话框/按钮/表格均有可访问名称（AX 树） |
| A4 | **FAIL** | axe `aria-prohibited-attr`：2 个节点在空层时为 serious violation，渲染后降级 incomplete；同类问题还见于 `.review-presence`、`.selection-toolbar`、`.pdf-evidence-strip` B-13 |
| A5 | PASS | reduced-motion 下 `.review-page button` animation none / transition 0s |

---

## 4. 数据与副作用说明

- 创建了测试问题「【测试】矩阵单元格核对记录」（`ef6a463b-…`，现恢复为“处理中/林岚”）。
- 在该问题下留下评论：林岚 1 条（测试草稿）、周予 1 条（实时同步验证）。
- 导出了 4 份报告（pdf/markdown/csv/graph_png，v1–v4）；另有权限测试由陈老师创建的 markdown 报告 v5。
- 矩阵单元格曾修改并已恢复原值；列顺序拖拽后已恢复；阻塞问题负责人曾改林岚并已恢复周予。
- **未**结束审稿场次、**未**上传论文、**未**删除任何数据。演示后端定时重置可清理以上测试痕迹。

## 5. 测试限制

- 内置浏览器面板中途被隐藏，后台标签页的 `requestAnimationFrame` 暂停导致“正在恢复登录状态…”长时间停留；后续用 Playwright（同一 CDP 内核）完成。该现象属环境/实现健壮性观察，不计入缺陷。
- 浏览器缩放 125%/150% 无法由自动化直接设置，以窄视口近似。
- R12 未实际完成场次；E8 未注入失败；P3 的“复核/关闭”仅验证按钮可用。

## 6. 修复优先级建议

1. **B-01** 审稿 PDF 页码解耦：`pageRequest` 只在锚点变化时同步，`onPageChange` 回写 URL（或移除 pageRequest 覆盖）。
2. **B-03 / B-02** 窄屏安全区与 PDF 工具栏布局：弹窗 footer 增加浮标避让（或隐藏浮标）；搜索行设置 `flex:1 1 100%` 或独立行，避免与“原文件”重叠。
3. **B-04** 后端统一输出带时区的 ISO 时间（或前端对无时区值按 UTC 解析并本地化）。
4. **B-05** 明确 viewer 权限：若只读，则报告创建与导出按钮均需 403/禁用并同步 UI。
5. **B-06** 状态机与 UI 对齐：assigned 隐藏“提交复核”，引导“补充证据”；409 按 `code` 区分 VERSION_CONFLICT 与 INVALID_TRANSITION。
6. **B-13** 两个 div 补 `role="group"`，消除 axe serious。
7. 其余 P2/P3 按页面分批修复（负责人下拉、清除筛选、活动空态、抽屉类型、英文枚举、Retry 文案等）。

## 7. 附件

- 原始日志：`artifacts/prooftrace/live-test/run-a.log`、`run-b.log`、`run-b2.log`、`run-c.log`、`run-d.log`
- 结构化结果：同目录 `results-a.json`、`results-b.json`、`results-b2.json`、`results-c.json`、`results-d.json`
- 截图：`1280-workspace.png`、`390-workspace.png`、`390-review.png`、`390-delivery.png`、`review-r3-page4.png`、`delivery-d1.png`、`delivery-export.png`、`pdf-error.png`、`pdf-toolbar-1280.png`、`workspace-pdf-toolbar.png`、`modal-390.png`、`viewer-workspace.png`、`viewer-delivery.png`、`review-pdf-633.png`、`review-pdf-390.png`
- 导出样例：`artifacts/prooftrace/live-test/report-export.md`
