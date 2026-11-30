# ProofTrace 常见问题

## 为什么使用 static export？

Qoder Sites 只承载静态文件。Next.js 以 `output: "export"` 生成 `out/`，因此生产环境不能运行 SSR、middleware、Route Handlers 或 Server Actions。API 与 WebSocket 由 Render 上的 FastAPI 提供。

## 为什么地址必须是 `.html`？

静态导出不会依赖前端的 SPA history fallback。三个产品页分别发布为：

```text
/workspace.html?project=<uuid>
/review.html?project=<uuid>&session=<uuid>&issue=<uuid>
/delivery.html?project=<uuid>
```

Nginx 对 `/workspace`、`/review`、`/delivery` 只做精确映射到对应 `.html`，没有 `try_files ... /index.html` 的 SPA rewrite。查询参数用于恢复项目、审稿场次和问题视图。

## 没有 LLM key 能演示吗？

可以。默认使用确定性审稿规则，不依赖外部模型。配置 `LLM_API_KEY` 后会调用 OpenAI 兼容接口；调用失败会明确报错，不会伪装成确定性成功。AI 永远不能代替人工关闭问题。

## Render 免费实例重启或休眠后数据会丢吗？

PostgreSQL 数据在数据库中持久化，但 Render 临时磁盘 `/app/storage` 可能丢失。服务启动时会从合成演示数据自愈，补齐缺失 PDF、文本块、报告和过期任务。免费实例还会休眠，首次访问可能较慢，演示前应访问 `/health` 预热。

## 如何重置演示数据？

可以调用 `POST /v1/demo/reset`，必须携带：

```text
Authorization: Bearer <DEMO_RESET_TOKEN>
Idempotency-Key: <unique-key>
```

GitHub Actions 每天 18:00 UTC 自动调用，也支持手动触发。5xx 会使用同一幂等键重试一次；409 表示有活跃审稿，后端 scheduler 会稍后重试。重置成功后 generation 递增。

## 演示论文是真实论文吗？

不是。五篇论文、作者、机构、样本、数据和原文摘录均为合成内容，仅用于产品演示，不对应真实研究，也不应作为学术证据引用。用户后续上传的 PDF 仍受项目权限、大小限制和服务端解析约束。

## 三种演示成员有什么区别？

| 成员 | 角色 | 权限概要 |
| --- | --- | --- |
| 林岚 `user_lin` | owner | 全部项目操作，包括成员管理 |
| 周予 `user_zhou` | editor | 上传、矩阵编辑、建问题、评论、证据、处理与导出 |
| 陈老师 `user_chen` | viewer | 只读查看与导出，不能修改源数据 |

权限由后端对每个资源及其父项目校验，不能通过前端隐藏按钮绕过。

## 什么是证据锚点验证？

证据必须包含论文、页码和原文 quote。服务端会在指定页重新匹配 quote 并计算 bbox，不能信任客户端传来的坐标。只有授权人类用户能标记 `verified`；AI 证据默认未核验。原文重新解析后，旧锚点进入 `needs_recheck`，界面回退到页码并提示复核。

## 免费层有哪些限制？

- Render 免费 Web Service 会休眠，临时磁盘不保证持久。
- 免费 PostgreSQL 可能过期，不适合高并发生产写入。
- 单实例 WebSocket Hub 不支持多副本；多实例需要共享 pub/sub。
- 演示重置依赖 GitHub 仓库已推送且 secrets 已配置；未配置时由本地 scheduler 与手动重置兜底。
- 本仓库不包含真实 secrets，Render 与 Qoder Sites 的正式 origin 需要部署时填写。

## 为什么 WebSocket 断线后仍能使用？

前端在 WSS 失败时每 5 秒轮询审稿快照，重连后先拉快照再按事件 ID 去重。免费网络或 Render 休眠可能造成短暂断线，但核心评论、证据和状态不会因此静默丢失。
