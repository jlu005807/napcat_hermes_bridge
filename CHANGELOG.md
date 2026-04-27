# Changelog

## 0.5.4-final-polish

最终文档打磨和全局检查版本，不新增核心功能。

### 改进

- README 增加最终版说明。
- README 增加最终回归测试清单。
- 新增 `docs/FINAL_RELEASE.md`。
- 补充 `docs/RELEASE_CHECKLIST.md` 中 `/model` 和 `/status` 回归项。
- 全局检查 Python 语法、gateway 生命周期、/model、/status 和打包内容。


## 0.5.3-status-slim-final

维护优化版本。

### 改进

- `/status` 改为精简状态摘要。
- `/status` 只显示系统状态、profile、model、conversation、Hermes gateway 和 OneBot 连接。
- 不再返回完整环境配置、权限配置、媒体目录和热重载详细配置。
- 同步更新 README 和 `docs/STATUS_COMMAND.md`。


## 0.5.2-status-enhanced

增强 `/status` 命令，不新增运行时核心功能。

### 改进

- `/status` 显示当前 profile。
- `/status` 显示当前 model。
- `/status` 显示 conversation。
- `/status` 显示 Hermes gateway 是否托管、是否运行。
- `/status` 显示 OneBot WebSocket 是否连接、self_id、pending actions、handler tasks。
- `/status` 显示管理员数量、允许 profile、用户/群白名单状态。
- `/status` 显示触发规则、媒体目录、artifact 目录和热重载状态。
- 新增 `docs/STATUS_COMMAND.md`。
- README 增加 `/status` 文档入口。


## 0.5.1-model-hermes-syntax

增强 `/model` 命令，支持 Hermes 会话风格的模型切换语法，并调整管理命令权限行为。

### 新增

- `/model`：显示当前 Model 和可用选项。
- `/model claude-sonnet-4`：切换 Model，Provider 由 Hermes 自动识别。
- `/model zai:glm-5`：切换 Provider 和 Model。
- `/model custom:qwen-2.5`：使用 custom Provider 上的 Model。
- `/model custom`：切换到 custom，让 Hermes 自行检测/使用默认模型。
- `/model custom:local:qwen-2.5`：支持 Provider 后的多段模型名。

### 权限调整

- `/profile`
- `/model`
- `/new`
- `/reloadenv`

以上管理命令只有管理员可执行。  
非管理员发送这些命令时，不会收到“无权限”提示，而是被当作普通聊天内容交给 Hermes。


## 0.4.5-gateway-replace

修复切换 Hermes profile 时出现 `Gateway already running (PID xxx)` 的问题。

### 修正

- 启动 Hermes gateway 改为使用：
  - `hermes gateway run --replace`
  - `hermes -p <profile> gateway run --replace`
- 停止 Hermes gateway 时额外调用官方 stop 命令：
  - `hermes gateway stop`
  - `hermes -p <profile> gateway stop`
- 切换 profile 时会先停止旧 profile 的 gateway，再启动新 profile。
- 如果 Hermes CLI 内部残留 gateway PID，`run --replace` 会自动替换。
- 退出 bridge 时也会调用 `gateway stop` 清理 Hermes 自己记录的 gateway。


## 0.4.4-final-wsl

最终收敛版，针对“NapCat、Hermes、bridge 全部在 WSL 内运行”的场景做检查和小幅优化。

### 修正

- OneBot WebSocket 正常关闭时也会等待 5 秒再重连，避免快速重连循环。
- OneBot 异常断开和正常关闭都不会重启 Hermes gateway。
- 保持 Hermes gateway 与 OneBot WebSocket 生命周期解耦。
- 补充 WSL 全部本地运行文档 `docs/WSL_ALL_IN_ONE.md`。
- 更新 `docs/LIFECYCLE.md`，说明正常关闭与异常断开的重连行为。


## 0.4.3-lifecycle-fix

本版本修复用户反馈的“项目总是重置并重新开始网关”问题。

### 修正

- Hermes gateway 生命周期与 OneBot WebSocket 生命周期解耦。
- NapCat / OneBot 断线重连时，不再停止或重启 Hermes gateway。
- Hermes gateway 只会在以下情况启动/停止：
  - bridge 启动；
  - bridge 退出；
  - /profile use；
  - /profile restart。
- OneBot 断线时只重建 OneBotClient 和 MessageRouter。
- 保留上一轮稳定性修复：
  - profile 切换失败回滚；
  - 401/403 ready 检查；
  - OneBot pending/task 清理；
  - 媒体流式下载；
  - .gitignore 嵌套 .gitkeep 修复。


## 0.4.2-stability-fixes

本版本不新增用户侧功能，修复全局检查中发现的稳定性问题。

### 修正

- Ctrl+C / SIGTERM 现在会立即取消运行任务并清理资源。
- Hermes profile 启动失败时会清理残留子进程。
- `/profile use` 切换失败时会尝试回滚到旧 profile。
- `/v1/models` 返回 401/403 时不再被误判为 ready，而是明确提示 API Key 问题。
- OneBot `call_api()` 在 `send_str()` 失败时也会清理 pending future。
- OneBot 消息 handler task 现在会被集中管理，退出时统一取消。
- 用户上传文件下载改为流式下载，避免大文件一次性进入内存。
- 上传文件超过大小限制时会立即中断并删除临时文件。
- 用户上传文件名加入短 UUID，避免同秒同名覆盖。
- `<think>...</think>` 清理逻辑更安全，不再误删前置正文。
- 命令消息会优先处理，不再先下载无关媒体。
- `.gitignore` 修正嵌套 `.gitkeep` 跟踪规则。
- `.env` 热重载提醒字段补充 health/env 相关配置。


## 0.4.1-stability-docs

本版本不新增用户侧功能，主要是工程化、稳定性和文档优化。

### 修正

- 健康检查服务现在会在 OneBot 断线重连时正确释放端口。
- `run_once()` 在任意启动阶段失败时会清理已启动资源，避免残留 Hermes 子进程。
- 移除打包产物中的 `__pycache__`。
- 整理 `router.py` 中媒体 prompt 拼接方式，提升可读性。
- `/status` 补充展示 media/artifact 目录状态。

### 文档

- 增加维护清单和运行排查建议。
- 增加版本文件 `VERSION`。
- 增加 `.editorconfig`。
- README 增加维护文档入口。

## 0.4.0-hot-reload

- 增加 `.env` 自动热重载。
- 增加 `/reloadenv` 管理命令。
- 增加 `docs/ENV_RELOAD.md`。
- 增加 `pyproject.toml`，提供 black/ruff 配置。

## 0.3.0-media-artifacts

- 支持用户上传图片/文件保存到 `data/media/incoming`。
- 支持 Hermes 通过 `[[send_image:path]]` 发送图片。
- 支持 Hermes 通过 `[[send_file:path]]` 发送文件。
- 增加 artifact 安全校验。

## 0.2.0-default-profile

- 支持 Hermes 默认 agent：`default -> hermes gateway`。
- 支持具名 profile：`coder -> hermes -p coder gateway`。

## 0.1.0-initial

- NapCat / OneBot WebSocket 接入。
- Hermes `/v1/responses` 调用。
- `/ping`、`/status`、`/profile` 基础命令。
