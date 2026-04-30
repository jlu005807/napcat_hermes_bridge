# Changelog

## 0.6.5

- 新增一键工程化检查脚本：
  - `scripts/check.sh`（Linux/WSL）
  - `scripts/check.ps1`（Windows PowerShell）
  - 包含 ruff/black/compileall/unittest 全流程检查。
- 新增 GitHub Actions：`.github/workflows/ci.yml`（lint + test + compile）。
- 新增 Windows 原生配置样例：`.env.windows.example`。
- README 增补工程化检查与 Windows 配置指引。

## 0.6.4

- 全局清理命令体系：移除 `/status`，统一以 `/ping` 作为连通性检查入口。
- 清理历史遗留的命令分支与文档描述，避免行为歧义。
- 增强 Windows 兼容性：
  - `HERMES_CMD` 按平台分词（Windows 下避免反斜杠路径被错误拆分）。
  - 媒体处理新增 `file://` URI 跨平台路径转换（支持 `file:///C:/...` 与 UNC）。
- README 重写，补齐部署、命令、会话规则与 Windows/WSL 兼容指南。

## 0.6.3

- 修复 Hermes API 会话复用：请求 `/v1/responses` 时为每个 QQ 私聊/群聊发送稳定 `conversation` 名称（`napcat:<profile>:<chat>:v<generation>`），由 Hermes API Server 维护 response 链与 session_id，避免只依赖 bridge 本地 `previous_response_id` 导致重启/状态不同步后反复新建 session。
- 新增 `conversation_generations` 状态字段；`/new` 与 `/reset` 会递增当前 QQ 会话 generation，开启新 Hermes conversation，但不影响其他 QQ 会话。
- 补充 `unittest` 回归测试，覆盖稳定 conversation 名称、`/new` generation，以及 `conversation` 与 `previous_response_id` 互斥发送。
- 文档更新：说明 API Server 与原生平台命令分发的差异，以及 bridge 当前的会话连续性规则。

## 0.6.2

- 修复 OneBot 启动时序问题：`connect()` 不再立即调用 `get_login_info`，改为在 `listen()` 首个事件中学习 `self_id`，避免 action 响应超时导致的假断线重连。
- 增强 OneBot 可观测性：新增 websocket 关闭日志与 action 超时错误上下文（含 action/echo）。
- 新增 Hermes API Key 全链路支持：
  - `.env` 新增 `HERMES_API_KEY`
  - Hermes HTTP 请求自动携带 `Authorization: Bearer ...`
  - `wait_ready` 与 heartbeat 健康检查均携带鉴权头
- 修复 heartbeat 误判：遇到 401/403 不再累计为网关宕机失败次数。
- 修复非托管模式语义：`MANAGE_HERMES_PROCESS=false` 时 bridge 不再执行 `hermes gateway stop`。
- 增加消息去重与回环抑制：基于 `message_id` 最近窗口去重，并过滤机器人自消息。
- 修复异常路径稳定性：`app.py` 中 `hermes` 变量未初始化风险。
- 文档更新：README/.env.example 补充 token 对齐、`HERMES_API_KEY`、非托管模式建议与排障说明。

## 0.6.1

- **新增自动健康恢复**：HermesHeartbeat 模块周期性检查 Gateway 存活，连续 N 次失败后自动重启当前 profile
- 新增配置项：`HEARTBEAT_ENABLED`、`HEARTBEAT_INTERVAL`、`HEARTBEAT_FAILURE_THRESHOLD`

## 0.6.0

与 Hermes Gateway 深度整合，减少重复造轮子。

### 变更

**命令处理简化**
- `/help`、`/new` 不再由 bridge 拦截处理，直接透传给 Hermes Gateway 原生命令系统

**Profile 管理优化**
- `switch()` 不再显式调用 `stop()` — `start()` 内部通过 `hermes gateway run --replace` 直接替换
- 移除冗余的 stop → start 顺序，减少切换延迟和出错概率

**配置增强**
- 新增 `PROMPT_CONTEXT_PREFIX` 环境变量，支持用户自定义发送给 Hermes 的场景上下文模板
- 内置默认模板不变，优先使用自定义模板

**文档更新**
- README 命令说明重构：Bridge 特有命令 / 管理命令 / Hermes 原生命令 三分类
- 当前功能列表更新
