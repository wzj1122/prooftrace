# ProofTrace 部署与运行手册

## 1. 拓扑与约束

```text
Browser
  ├─ HTTPS → Qoder Sites（Next.js static export）
  ├─ HTTPS → Render FastAPI（/v1）
  └─ WSS   → Render FastAPI（/v1/ws）
                 ├─ PostgreSQL 16
                 ├─ /app/storage（临时 PDF / 报告）
                 ├─ 持久化 Job Worker
                 └─ 启动自愈 + 定时演示重置
```

- 前端只发布 `frontend/out/`，不使用 SSR、middleware、Route Handlers、Server Actions、rewrites 或目录索引。
- API 使用单实例、单 Uvicorn worker 和进程内 WebSocket Hub。
- Compose 使用一次性 `migrate` 服务迁移；Render 免费实例不支持 pre-deploy command，因此在单实例容器启动时先执行迁移再启动 API。
- 演示只使用 `artifacts/prooftrace/demo_data.json` 中的合成数据。

## 2. 本地一键运行

要求 Docker Engine 与 Compose v2。在仓库根目录执行：

```bash
docker compose -f backend/docker-compose.yml up --build
```

服务说明：

| 服务 | 作用 | 地址 |
| --- | --- | --- |
| `db` | PostgreSQL 16，带健康检查与持久卷 | `localhost:5432` |
| `migrate` | 执行 `alembic upgrade head` 后退出 | 无 |
| `api` | FastAPI + Uvicorn 单 worker | `localhost:8000` |
| `web` | Nginx 提供 static export | `localhost:3000` |
| `scheduler` | `python -m app.services.demo.scheduler` | 无 |

本地 Compose 将 API 进程内的兜底 scheduler 间隔设置为极长，由独立 `scheduler` 容器每 6 小时执行重置，避免两个进程同时调度。Render 单实例仍使用 API 进程内的 scheduler 作为兜底。

验证：

```bash
curl -fsS http://localhost:8000/health
curl -fsS http://localhost:8000/ready
curl -fsS http://localhost:3000/workspace.html >/dev/null
curl -fsS http://localhost:3000/review.html >/dev/null
curl -fsS http://localhost:3000/delivery.html >/dev/null
```

本地构建参数固定为 `http://localhost:8000/v1` 与 `ws://localhost:8000/v1/ws`。它们会在 Next.js 构建时写入静态资源；部署到公网时必须使用正式 origin 重新构建。

清理：

```bash
docker compose -f backend/docker-compose.yml down
# 同时删除 PostgreSQL 与本地存储卷
docker compose -f backend/docker-compose.yml down -v
```

## 3. Render Blueprint

### 3.1 前置条件

- 仓库已推送到 GitHub。
- Render 账号已授权访问仓库。
- 已有后续可用于 Qoder Sites 的静态构建产物；origin 可先使用占位值，取得正式地址后再更新。

### 3.2 创建服务

1. 在 Render 选择 **New → Blueprint**。
2. 选择仓库与 `backend/render.yaml`。
3. Blueprint 创建：
   - 免费 PostgreSQL 16：`prooftrace-db`
   - 单个免费 Docker Web Service：`prooftrace-api`
4. 构建上下文为仓库根目录，Dockerfile 为 `backend/Dockerfile`。
5. 单实例容器启动时执行 `alembic upgrade head`，再启动 Uvicorn；健康检查路径为 `/health`。
6. `DATABASE_URL` 从 Blueprint 数据库注入；`JWT_SECRET` 与 `DEMO_RESET_TOKEN` 使用 `generateValue: true`。

### 3.3 必填环境变量

| 变量 | Blueprint 值 / 操作 |
| --- | --- |
| `ENVIRONMENT` | `production` |
| `DEMO_MODE` | `true` |
| `STORAGE_DIR` | `/app/storage` |
| `PROOFTRACE_DEMO_DATA` | `/app/artifacts/prooftrace/demo_data.json` |
| `DATABASE_URL` | 从 `prooftrace-db` 的 `connectionString` 注入 |
| `JWT_SECRET` | 自动生成，不写入仓库 |
| `DEMO_RESET_TOKEN` | 自动生成，不写入仓库 |
| `CORS_ORIGINS` | 将占位值替换为 `["https://<site>.qoder.site"]` |
| `PUBLIC_ORIGINS` | 将占位值替换为 `["https://<site>.qoder.site"]` |

`CORS_ORIGINS` 与 `PUBLIC_ORIGINS` 必须是精确 origin（包含 scheme 与可选端口，不含路径），且使用 JSON 数组字符串。不要配置 `*`，不要携带尾斜杠。

### 3.4 Render 验证

```bash
curl -fsS https://<service>.onrender.com/health
curl -fsS https://<service>.onrender.com/ready

curl -i -X OPTIONS https://<service>.onrender.com/v1/projects \
  -H 'Origin: https://<site>.qoder.site' \
  -H 'Access-Control-Request-Method: GET' \
  -H 'Access-Control-Request-Headers: authorization,idempotency-key,if-match'
```

预期 `/health` 返回进程健康，`/ready` 同时验证数据库与存储可写性；preflight 返回匹配的 `Access-Control-Allow-Origin`。WebSocket 需先通过授权端点取得 60 秒一次性 ticket，再连接 `wss://<service>.onrender.com/v1/ws/review/<sessionId>?ticket=...`。

## 4. Qoder Sites 静态发布

1. 先完成 Render 部署并记录 API origin。
2. 在仓库根目录构建：

   ```bash
   cd frontend
   npm ci
   NEXT_PUBLIC_API_BASE_URL=https://<service>.onrender.com/v1 \
   NEXT_PUBLIC_WS_BASE_URL=wss://<service>.onrender.com/v1/ws \
   npm run build
   ```

3. 确认以下文件存在：

   ```text
   frontend/out/index.html
   frontend/out/workspace.html
   frontend/out/review.html
   frontend/out/delivery.html
   frontend/out/pdfjs/
   ```

4. 发布 `frontend/out/` 到 Qoder Sites：
   - project root：仓库根目录
   - web directory：`frontend/out`
   - SPA 模式：关闭（`spa:false`）
   - access policy：公开
5. 将正式 Sites origin 写回 Render 的 `CORS_ORIGINS` 与 `PUBLIC_ORIGINS`，重新部署 API。
6. 在未登录浏览器验证三个 `.html` 地址、worker、JS/CSS、深链查询参数和报告下载。

三个产品页的正式地址：

```text
/workspace.html?project=<uuid>
/review.html?project=<uuid>&session=<uuid>&issue=<uuid>
/delivery.html?project=<uuid>
```

## 5. 定时重置与自愈

### 5.1 GitHub Actions

仓库推送到 GitHub 后，在 **Settings → Secrets and variables → Actions** 配置：

| Secret | 值 |
| --- | --- |
| `DEMO_RESET_URL` | Render 服务 origin，例如 `https://<service>.onrender.com`，不要带 `/v1` |
| `DEMO_RESET_TOKEN` | 与 Render `DEMO_RESET_TOKEN` 完全一致 |

工作流 `.github/workflows/prooftrace-demo-reset.yml`：

- 每天 18:00 UTC 运行，也支持 `workflow_dispatch`。
- `POST /v1/demo/reset`，使用 Bearer token 与 `Idempotency-Key`。
- 5xx 使用同一幂等键重试一次。
- 409 表示有活跃审稿，本次跳过，由后端 scheduler 稍后重试。
- 不打印 token、响应正文或其他 secret。

### 5.2 启动自愈

Render 免费实例的本地磁盘不是持久卷。服务启动时应在 advisory lock 内：

1. 创建 `/app/storage` 所需目录。
2. 补齐缺失的合成项目、成员和领域记录。
3. 重新生成缺失 PDF、文本块与报告。
4. 恢复过期任务租约。

重复启动不得覆盖用户已经完成的修改，也不得重复创建种子记录。

### 5.3 手动重置

```bash
curl -fsS -X POST https://<service>.onrender.com/v1/demo/reset \
  -H "Authorization: Bearer ${DEMO_RESET_TOKEN}" \
  -H 'Idempotency-Key: manual-local-check-001' \
  -H 'Content-Type: application/json'
```

重置成功后 generation 应递增，合成数据恢复。不要将真实 token 写入命令历史、日志或仓库。

## 6. 故障排查

| 现象 | 检查 |
| --- | --- |
| 浏览器 CORS 失败 | `CORS_ORIGINS` 是否为精确 Sites origin，是否已重新部署 |
| WebSocket 被拒绝 | `PUBLIC_ORIGINS`、ticket 是否一次性且未过期、是否使用 WSS |
| API 健康但 `/ready` 失败 | PostgreSQL 连接、`STORAGE_DIR` 权限与可写性 |
| 首次访问很慢 | Render 免费实例休眠，先访问 `/health` 预热 |
| PDF / 报告丢失 | 查看启动自愈日志，确认 `PROOFTRACE_DEMO_DATA` 路径存在 |
| 页面刷新 404 | 是否使用真实 `.html` 地址，Sites 是否错误开启 SPA 模式 |
| 重置返回 409 | 有活跃 WebSocket 审稿，关闭会话后等待 scheduler 或手动重试 |

## 7. 免费层限制与回滚

- Render 免费实例会休眠；临时磁盘可能丢失；免费 PostgreSQL 可能过期。
- 单实例 WebSocket Hub 不支持多副本；需要多实例时应引入共享 pub/sub。
- 前端静态资源通过重新发布回滚；数据库迁移必须保持向后兼容。
- 出现数据一致性问题时先暂停写入，保留日志与数据库快照，再回滚到兼容版本。

## 8. 当前公网交付（CloudBase）

2026-11-30 实际公网演示使用以下替代拓扑，而非 Render：

- Qoder Sites：<https://prooftrace-htij20m1hap.qoder.zone>（公开访问，静态 `frontend/out/`）
- CloudBase 环境：`prooftrace-db-d8g3voxfe9d52dc9c`（上海，体验版至 2027-05-31）
- 云托管：`prooftrace-api`，root `Dockerfile`，端口 8000，单实例 1/1
- 公网 API：<https://prooftrace-api-356958-7-1318738503.sh.run.tcloudbase.com>
- 部署命令：

```bash
# ENV_JSON 从 CloudBase 控制台导出，含密钥，务必保存在仓库外
tcb cloudrun deploy -e prooftrace-db-d8g3voxfe9d52dc9c \
  --service-name prooftrace-api --source . --port 8000 \
  --min-num 1 --max-num 1 --open-access-types PUBLIC \
  --env-params "$ENV_JSON" --force --wait
```

当前后端使用 `sqlite:////tmp/prooftrace.db` + 启动自愈，原因：CloudBase 体验版虽然显示 PostgreSQL 实例，但控制台的内网地址、外网 IPv4 和新建角色能力均不可用，云托管容器无法建立 PostgreSQL 协议连接。推迟到阿里云或 Neon 等可直连 PostgreSQL 的环境迁移。公网已验证：三页、PDF.js worker、CORS、`/health`、`/ready`、登录、公网 7/7 Playwright（含 Axe）。GitHub Actions 在 `6c9c400` 全绿；定时重置 secrets 已配置且手动触发成功。
