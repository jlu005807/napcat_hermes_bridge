# Changelog

## 0.6.1

- **新增自动健康恢复**：HermesHeartbeat 模块周期性检查 Gateway 存活，连续 N 次失败后自动重启当前 profile
- 新增配置项：`HEARTBEAT_ENABLED`、`HEARTBEAT_INTERVAL`、`HEARTBEAT_FAILURE_THRESHOLD`

## 0.6.0

与 Hermes Gateway 深度整合，减少重复造轮子。

### 变更

**命令处理简化**
- `/help`、`/new` 不再由 bridge 拦截处理，直接透传给 Hermes Gateway 原生命令系统
- `/status` 简化输出，移除脆弱的 runtime_model 正则解析逻辑
- `/model` 保留拦截（用于本地存储用户模型偏好），同时转发给 Hermes

**Profile 管理优化**
- `switch()` 不再显式调用 `stop()` — `start()` 内部通过 `hermes gateway run --replace` 直接替换
- 移除冗余的 stop → start 顺序，减少切换延迟和出错概率

**配置增强**
- 新增 `PROMPT_CONTEXT_PREFIX` 环境变量，支持用户自定义发送给 Hermes 的场景上下文模板
- 内置默认模板不变，优先使用自定义模板

**文档更新**
- README 命令说明重构：Bridge 特有命令 / 管理命令 / Hermes 原生命令 三分类
- 当前功能列表更新
