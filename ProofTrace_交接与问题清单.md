# ProofTrace 交接说明与问题清单

> 整理时间：2026-11-29 · 基线提交：`e908ae7`
> 依据：仓库源码通读 + 公网站点实测（登录演示身份 `user_lin`，只读浏览，未提交任何数据）

---

## 1. 仓库结构地图

```
ProofTrace/
├── backend/            FastAPI + SQLAlchemy + Alembic
│   ├── app/            路由、模型、授权、outbox、PDF quote 匹配
│   ├── alembic/        迁移脚本
│   └── tests/          124 项（SQLite 下 123 + 1 跳过）
├── frontend/           Next.js（App Router，静态导出）
│   ├── src/app/        page.tsx / workspace / review / delivery / globals.css
│   ├── src/components/ layout(AppShell) · pdf(PdfCanvas 等) · ui(18 个原子件)
│   ├── src/features/   workspace(矩阵/检查器/上传) · review(问题流/PDF) · delivery(看板/报告)
│   ├── e2e/            Playwright（21 项含 Axe）
│   └── public/pdfjs/   PDF.js 静态资源
├── .github/workflows/  CI + 定时重置
└── docs/               部署与验收记录
```

前端三个路由对应三个页面：`/workspace`、`/review`、`/delivery`（静态导出成 workspace.html 等）。

---

## 2. P0 问题（评审打开 30 秒内必看到）

### P0-1 矩阵表头被挤成竖排

- **位置**：`frontend/src/features/workspace/LiteratureMatrix.tsx:52`
- **现象**：表头直接渲染完整论文标题（`{titles.get(paperId)}`），列宽由 table 自动分配，1280 视口下每列约 150px，标题逐词断行成竖排。
- **改法**：
  1. 表头显示 `论文1 / 论文2 …` 编号（`ch-${index+1}` 或论文短名前 8 字），完整标题放 `title` 属性 + hover 卡
  2. 表格 `col` 设置 `min-width: 220px`，首列「比较维度」`position: sticky; left: 0`
  3. 列宽用 `<colgroup>` 固定，避免内容撑变形

### P0-2 审稿室中间 PDF 区全空白

- **位置**：`frontend/src/features/review/PdfEvidenceViewer.tsx:41`（把 `paper` 传给 `PdfCanvas`）
- **现象**：当 `paper` 为空或加载失败时，`PdfCanvas` 没有任何空态/错误态分支，容器直接空白。
- **改法**：在 `PdfCanvas` 增加三个分支——`!paper` → `EmptyState`（"选择左侧证据后在此查看原文"）、`loading` → `Skeleton`、`error` → `ErrorState` + 重试/下载按钮。项目里已有 `components/ui/EmptyState.tsx`、`ErrorState.tsx`，直接复用。

### P0-3 证据列表直接显示 UUID

- **位置**：`frontend/src/features/review/IssueDetail.tsx:20`
- **现象**：`issue.evidence_ids.map(id => <li className="mono">{id}</li>)` —— 把主键端给评委看。
- **改法**：evidence 列表改为「论文短名 · 第 N 页 · 引文前 20 字」，鼠标悬停显示 mono 小字 ID（可选）。需要接口返回 evidence 摘要，或前端用 `claims/evidence` 查询结果映射。

### P0-4 评论作者显示 UUID

- **位置**：`frontend/src/features/review/CommentThread.tsx:34`
- **现象**：`comment.author_id === session?.user.id ? session.user.name : comment.author_id` —— 别人发的评论直接渲染 ID。
- **改法**：建立 `memberId → 姓名` 映射（后端已有固定三成员），非本人也显示姓名 + 头像 + 角色徽章；映射缺失时降级为「成员」。

### P0-5 右下角浮标遮挡可点区域

- **现象**：三页右下角 `Made with Qoder` 浮标压住矩阵操作区 / 看板卡片 / 正文末行。
- **改法**：`AppShell` 的主内容区加 `padding-bottom: 56px`（或 `scroll-padding-bottom`），保证任何滚动位置最后一个可交互元素不被覆盖。

---

## 3. P1 问题（观感与密度）

| # | 问题 | 位置 | 改法 |
|:--|:---|:---|:---|
| P1-1 | 每个表头都重复「拖拽或 Alt + 方向键排序」 | `LiteratureMatrix.tsx:52` | 只在表格右上角放一次提示，或列头 hover 显示抓手 |
| P1-2 | 单元格内四层信息 + 13px 图标 | `LiteratureMatrix.tsx:58-59` | 图标 20–24px、热区 ≥40px；`证据 N`、状态徽章合并为一行右侧 |
| P1-3 | 三栏挤压（1280 宽中栏仅约 620px） | `WorkspacePage.tsx` / `ReviewPage.tsx` | 右栏（检查器/详情）默认折叠为抽屉；`<1440` 自动收起 |
| P1-4 | 页面标题与面板标题同字号 | `globals.css` `.panel-header{font-size:var(--text-sm)}` | 页面 `h1` 24–28px，面板标题 14px + letter-spacing |
| P1-5 | 检查器空态只有一个 340×180 空卡 | `features/workspace/CellInspector.tsx` | 用 `EmptyState` + 一句引导（"点矩阵里的单元格试试"） |
| P1-6 | 交付台统计卡过度留白、筛选区散 | `features/delivery/DeliveryPage.tsx` | 统计压到 120px 高的小卡；搜索+三个筛选合成一行 36px 工具条 |
| P1-7 | 交付台直接显示 `method_mismatch` 等下划线英文 | `DeliveryPage.tsx` / `TaskDetailDrawer.tsx` | `IssueDetail.tsx:12` 已有 `typeLabels` 映射，抽成公共常量复用 |
| P1-8 | 「最近同步 11:34:38」无日期 | `AppShell.tsx` | 统一 `MM-DD HH:mm` |

---

## 4. 工程与运维遗留（不属界面，但影响后续）

| # | 事项 | 说明 | 建议 |
|:--|:---|:---|:---|
| E-1 | SQLite 落在 CloudBase 临时盘 | 重启由启动自愈灌演示数据，不能多副本 | 迁移外部 PG（阿里云 RDS / Neon），只改 `DATABASE_URL` |
| E-2 | WS Hub 单实例 | 多副本需共享 pub/sub（Redis） | 扩副本前必须做 |
| E-3 | CI 每次 push 全量跑 21 项 Playwright ≈10 分钟 | 改文档也触发 | workflow 加 `paths-ignore: ['docs/**','*.md']` |
| E-4 | Alembic 与「启动自愈」并存 | 生产迁移时注意不要在启动时 drop/重建 | 自愈仅在 `DEMO_RESET=1` 时生效 |
| E-5 | CORS/WS Origin 精确匹配 | 换域名（如迁到阿里云）要同步改 | 抽到环境变量 |
| E-6 | `.ProofTrace.qoder.site` 有未推送变更 | Qoder Sites 生成，推了会触发全量 CI | 与 P0 修复一起推 |

---

## 5. 建议交给 Qoder 的三批任务（可直接粘贴）

### Batch 1 · P0 修完后可对外演示

> 修三个页面的 P0 问题：① 证据工作台矩阵表头改为「论文1/2/3」编号 + 短标题 + title 提示，列宽 min-width 220px，首列 sticky；② 审稿室 PdfCanvas 增加「无 paper / 加载中 / 加载失败」三种状态（复用 EmptyState、Skeleton、ErrorState 组件）；③ 审稿室证据列表与评论作者不再显示 UUID，改为「论文短名 · 页码 · 引文片段」与「成员姓名+头像」；④ 全局内容区加 56px 底部安全区，避免被右下角浮标遮挡。改完保持现有 82 项单测与 Axe 通过，并补 2 个截图对比测试。

### Batch 2 · 布局与密度

> ① 右栏（CellInspector / IssueDetail）改为可折叠抽屉，视口 <1440px 默认收起；② 页面标题 h1 提到 24–28px，面板标题保持 14px，拉开层级；③ 移除矩阵每列表头重复的「拖拽或 Alt + 方向键排序」，改在表格右上角显示一次；④ 矩阵单元格图标 13px → 20px，热区 ≥40px，状态徽章与「证据 N」合并到一行；⑤ CellInspector 空态改用 EmptyState 并加引导文案。

### Batch 3 · 交付台与细节

> ① 交付台统计卡压缩到 120px 高、带浅底边框；② 搜索 + 严重度 + 负责人 + 截止时间合成一行 36px 工具条；③ 复用 `typeLabels` 把 `method_mismatch` 等枚举显示为中文；④ 时间统一为 `MM-DD HH:mm`；⑤ 五列看板空列加「暂无任务」的轻量占位（当前列宽过大显得空）。

**每批验收标准**：`npm run lint && npm run typecheck && npm run test`、Axe 无新增违规、三页 1280 与 390 宽截图对比。

---

## 6. 建议的协作方式

1. 开分支 `fix/ui-p0`，一批一 PR，别直接推 main（CI 10 分钟，失败定位困难）
2. 每批 PR 附三个页面修改前后截图
3. 文档类提交走 `paths-ignore`，避免占用 CI
