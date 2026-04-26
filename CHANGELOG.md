# Changelog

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
