# ProofTrace

> 本仓库为参赛作品源码存档，公开供赛事评审查看；源码可见的专有软件（Source-available），版权与授权条款见文末 [版权与授权](#版权与授权)。演示数据全部为合成内容。

项目成员：[皮老板（@wzj1122）](https://github.com/wzj1122) 与 [Starweaver（@xjzmStar）](https://github.com/xjzmStar)，两人轮流负责需求、开发与实测，共同完成本项目。

ProofTrace 是一款面向科研学习小组与青年研究团队的证据审稿工作台。它把多篇论文、综述主张、原文证据、文献矩阵、审稿问题和任务看板连接成一条可追踪、可协作、可交付的工作流：发现问题、回到原文、补充证据、复核关闭，最后导出带处理记录的审稿报告。

演示项目为“数字工具对大学生学习效果的影响”。所有论文、作者、机构、数据和原文摘录均为**合成演示内容**，不对应真实研究，不应作为学术证据引用。

## 三个产品页面

| 页面 | 生产地址 | 用途 |
| --- | --- | --- |
| 证据工作台 | `/workspace.html?project=<uuid>` | 导入论文、维护文献矩阵、查看局部证据图谱并回到 PDF 原文 |
| 共同审稿室 | `/review.html?project=<uuid>&session=<uuid>&issue=<uuid>` | 双人实时审稿、原文锚点评论、补充证据、复核与状态流转 |
| 交付台 | `/delivery.html?project=<uuid>` | 查看统计、同步任务看板、预览并导出 PDF / Markdown / CSV / PNG 报告 |

生产环境使用 Next.js static export，页面地址必须是真实的 `.html` 文件；不依赖 SPA rewrite 或目录索引。`index.html` 只是客户端跳转入口，不是第四个产品页面。

## 演示成员

| 成员 ID | 姓名 | 角色 | 演示用途 |
| --- | --- | --- | --- |
| `user_lin` | 林岚 | owner | 创建和复核问题、查看全局、导出报告 |
| `user_zhou` | 周予 | editor | 上传、编辑矩阵、补充证据、提交复核 |
| `user_chen` | 陈老师 | viewer | 只读查看证据链与报告，不能修改源数据 |

演示登录只接受上述固定成员 ID。默认 token 有效期为 60 分钟，并保存在浏览器 `sessionStorage` 中。

## 一键本地启动

前置要求：Docker Engine 与 Compose v2，以及足够构建 Next.js 的内存。

```bash
docker compose -f backend/docker-compose.yml up --build
```

启动后访问：

- 前端：<http://localhost:3000/workspace.html>
- API 健康检查：<http://localhost:8000/health>
- API 就绪检查：<http://localhost:8000/ready>
- PostgreSQL：`localhost:5432`

Compose 包含 `db`、`migrate`、`api`、`web` 和 `scheduler`。本地先由一次性 `migrate` 服务执行迁移；API 启动命令还会再次确认数据库已到 head，以兼容 Render 单实例启动。本地前端构建参数固定为：

```text
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000/v1
NEXT_PUBLIC_WS_BASE_URL=ws://localhost:8000/v1/ws
```

停止并删除本地数据卷：

```bash
docker compose -f backend/docker-compose.yml down -v
```

## 环境变量

复制 `backend/.env.example` 为 `backend/.env` 后按需修改。常见变量如下：

| 变量 | 说明 |
| --- | --- |
| `DATABASE_URL` | PostgreSQL SQLAlchemy 连接串；Compose 与 Render 会自动提供 |
| `ENVIRONMENT` | `development`、`test` 或 `production`；生产环境必须使用强随机 secret |
| `DEMO_MODE` | 演示模式；固定三成员、合成数据和重置能力 |
| `JWT_SECRET` | JWT 签名密钥；生产环境至少 32 字节随机值 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | 访问 token 有效期；演示默认 60 分钟 |
| `STORAGE_DIR` | 本地 PDF 与报告目录；容器内为 `/app/storage` |
| `PROOFTRACE_DEMO_DATA` | 合成演示数据 JSON 路径 |
| `CORS_ORIGINS` | 允许的前端 origin JSON 数组；必须精确配置，不使用通配符 |
| `PUBLIC_ORIGINS` | 允许建立 WebSocket 的精确 origin JSON 数组 |
| `DEMO_RESET_TOKEN` | 独立的重置 token；不得与 `JWT_SECRET` 复用 |
| `LLM_API_KEY` | 可选 OpenAI 兼容接口密钥；留空使用确定性审稿 |
| `LLM_BASE_URL` | 可选 OpenAI 兼容接口地址 |
| `LLM_MODEL` | 可选模型名 |

## AI 双模式

- **无 LLM key（默认）**：使用确定性审稿规则，开箱即可演示，不依赖外部模型、不产生模型费用，也不会伪装成模型成功。
- **配置 LLM key**：调用 OpenAI 兼容接口生成结构化建议。外部调用失败会明确报错并允许重试，不会静默回退为“确定性成功”。

无论哪种模式，AI 都不能代替人工解决或关闭问题；所有证据和关闭动作都需要授权用户确认。

## 部署

### Render API + PostgreSQL

1. 将仓库推送到 GitHub，并在 Render 创建 Blueprint。
2. 选择 `backend/render.yaml`。Blueprint 会创建免费 PostgreSQL 与单个 Docker Web Service。
3. Render 使用 `backend/Dockerfile`，在单实例启动时执行 `alembic upgrade head`（免费实例不支持 pre-deploy command），健康检查路径为 `/health`。
4. 将 `CORS_ORIGINS` 与 `PUBLIC_ORIGINS` 中的占位 origin 替换为正式 Qoder Sites origin，然后重新部署。
5. 验证 `/health`、`/ready`、CORS preflight 和 WebSocket ticket 连接。

`JWT_SECRET` 与 `DEMO_RESET_TOKEN` 由 Render `generateValue` 生成，不在仓库中保存真实 secret。

### Qoder Sites 静态前端

1. 在 Render 部署完成后取得 API URL。
2. 使用正式 API URL 构建前端：

   ```bash
   cd frontend
   NEXT_PUBLIC_API_BASE_URL=https://<your-service>.onrender.com/v1 \
   NEXT_PUBLIC_WS_BASE_URL=wss://<your-service>.onrender.com/v1/ws \
   npm ci
   npm run build
   ```

3. 将 `frontend/out/` 发布到 Qoder Sites，关闭 SPA 模式。
4. 验证 `/workspace.html`、`/review.html`、`/delivery.html`、PDF.js worker、JS/CSS 和报告下载均为 200。

详细步骤、占位值和回滚方法见 [部署文档](docs/prooftrace/deployment.md)。

## 定时演示重置

GitHub Actions 每天 18:00 UTC 调用：

```text
POST /v1/demo/reset
Authorization: Bearer <DEMO_RESET_TOKEN>
Idempotency-Key: <run-id-and-attempt>
```

仓库必须已推送到 GitHub，并配置 `DEMO_RESET_URL`（服务 origin，不含 `/v1`）和 `DEMO_RESET_TOKEN` secret。5xx 会使用同一幂等键重试一次；活跃审稿导致 409 时由后端 scheduler 稍后重试。后端 scheduler 也是本地与 GitHub Actions 不可用时的兜底。

## 测试命令

```bash
# 后端
cd backend
python -m pip install -e ".[dev]"
python -m compileall app alembic
alembic upgrade head
pytest

# 前端
cd frontend
npm ci
npm run lint
npm run typecheck
npm test
npm run build
npx playwright install --with-deps chromium firefox
npx playwright test

# Docker 构建
docker build -f backend/Dockerfile -t prooftrace-api .
docker build -f frontend/Dockerfile -t prooftrace-web .
```

CI 工作流位于 `.github/workflows/prooftrace-ci.yml`，覆盖 PostgreSQL 集成、Alembic、前端静态检查与构建、Playwright Chromium/Firefox 和 Docker smoke。

## 免费层限制

- Render 免费 Web Service 会休眠，首次请求可能等待数十秒；演示前应预热。
- Render 临时磁盘在重启、重新部署或休眠恢复后可能丢失；PDF 与报告由启动自愈逻辑从合成数据恢复。
- 免费 PostgreSQL 可能过期，且不适合高并发写入；本项目按单实例设计。
- 单实例 WebSocket Hub 足够演示；多实例需要共享 pub/sub，当前不实现。
- 前端只能部署静态文件，不能运行 SSR、middleware、Route Handlers 或 Server Actions。

## 当前交付状态

本地实现与验收已完成：三个静态页面、真实 PDF/矩阵/证据/实时审稿/任务/报告流程均已落地。后端在真实 PostgreSQL 18 上通过 124 项测试（SQLite 模式下 123 项通过、1 项 PostgreSQL 专属测试跳过），Alembic 已到 `e1a42d7c9b10`，并验证了空库升级、`0001 → head` 升级、降级、裸 `postgres://` 连接串和 PostgreSQL 启动自愈；前端 lint、typecheck、82 项单测（4 项跳过）和静态构建通过，Chromium、Firefox、390px mobile 三组共 21 项 Playwright/Axe 验收全部通过。

**公网演示已上线：** <https://prooftrace-htij20m1hap.qoder.zone>

后端运行在腾讯云 CloudBase 云托管（`prooftrace-api`，上海），公网 API 为 <https://prooftrace-api-356958-7-1318738503.sh.run.tcloudbase.com>。已验证三个页面和 PDF.js worker 返回 200、CORS 预检匹配正式站点 origin、`/health` 与 `/ready` 正常、林岚演示登录成功，并用真实 Chromium 打开公网站点完成登录与项目矩阵加载（25 个单元格）。公网 Playwright 套件 7/7 通过（矩阵自动保存、上传解析、409 冲突恢复、双人实时评论、离线草稿恢复、390px 交付导出和 Axe），GitHub Actions 在 `6c9c400` 全绿，定时重置工作流已手动触发并成功。

当前限制：CloudBase 体验版虽显示 PostgreSQL 实例，但控制台的“内网地址/外网 IPv4/新建角色”均不可用，容器无法建立 PostgreSQL 协议连接；后端暂以 SQLite + 启动自愈运行。后续应接入一个可直连的免费 PostgreSQL（如 Neon）并补跑数据持久化验收。

## 比赛材料

- [三分钟演示脚本](docs/prooftrace/demo-script.md)
- [架构图（Mermaid）](docs/prooftrace/architecture.mmd) · [架构图（SVG）](docs/prooftrace/architecture.svg)
- [截图与录屏说明](docs/prooftrace/screenshots-and-recording.md)
- [常见问题](docs/prooftrace/faq.md)

## 版权与授权

本项目是作者的原创作品，著作权归作者所有（© 2026 皮老板 [GitHub @wzj1122](https://github.com/wzj1122) 与 Starweaver [GitHub @xjzmStar](https://github.com/xjzmStar)，保留所有权利）。

| | |
| --- | --- |
| ✅ 允许（无需另行许可） | 个人学习、研究与自用（下载、安装、运行，非商业目的）；赛事评委为评审目的查看、运行本作品；在未修改的前提下原样分享官方发布页或仓库链接 |
| ⚠️ 需事先取得作者书面许可 | 修改源代码 · 二次开发 · 创作衍生作品 · 复制再分发/公开发布 · 任何商业用途（含收费服务、SaaS 托管） · 移除或篡改版权与署名 |
| 📧 授权申请 | 18293592881@163.com（请说明使用主体、用途与范围，作者保留决定是否授权及授权条件的权利） |

本作品为源码可见的专有软件（Source-available，非开源软件）：源码公开仅供学习、评估与赛事评审，不代表可以自由使用、修改或再分发。完整条款见 [LICENSE](LICENSE)。
