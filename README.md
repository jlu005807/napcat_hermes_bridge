# napcat_hermes_bridge

一个把 NapCat/OneBot QQ 消息桥接到 Hermes Agent 的 Python 项目。

- 核心目标：稳定会话、简单运维、可恢复
- 健康检查主命令：/ping

## 功能概览

1. QQ 私聊/群聊消息转发到 Hermes (`/v1/responses`)
2. 会话按 QQ 维度稳定复用（`conversation` 命名 + generation）
3. 支持 `/new`、`/reset` 开启当前 QQ 会话新上下文
4. 支持 `/profile` 切换 Hermes profile（管理员）
5. 支持 `/reloadenv` 热重载配置（管理员）
6. 支持用户上传图片/文件，落盘到 `data/media/incoming`
7. 支持 Hermes 回传 `[[send_image:...]]` / `[[send_file:...]]`
8. OneBot 自动重连；可选网关心跳自恢复
9. 消息去重：跨 OneBot 重连持久化，避免重放消息重复处理
10. 健康检查 HTTP 服务：`/health` 端点确认 bridge 状态
11. 自动健康恢复：周期性检查 Hermes Gateway，连续失败自动重启
12. 配置热重载：`.env` 文件变化自动检测，运行时配置立即生效

## 项目结构

```text
napcat_hermes_bridge/
├── main.py
├── src/
│   ├── __init__.py
│   ├── app.py
│   └── bridge/
│       ├── __init__.py
│       ├── clients/
│       │   ├── __init__.py
│       │   ├── hermes.py
│       │   └── onebot.py
│       ├── config/
│       │   ├── __init__.py
│       │   ├── config.py
│       │   └── reloader.py
│       ├── core/
│       │   ├── __init__.py
│       │   ├── heartbeat.py
│       │   ├── message_parser.py
│       │   ├── profile_manager.py
│       │   ├── router.py
│       │   └── state.py
│       ├── media/
│       │   ├── __init__.py
│       │   ├── artifact_parser.py
│       │   ├── artifact_sender.py
│       │   └── manager.py
│       ├── server/
│       │   ├── __init__.py
│       │   └── health.py
│       └── utils/
│           ├── __init__.py
│           ├── formatter.py
│           └── security.py
├── tests/
│   └── test_session_commands.py
├── data/
│   ├── seen_messages.json
│   └── state.json
├── scripts/
│   ├── check.sh
│   └── check.ps1
├── requirements.txt
├── .env.example
├── .env.windows.example
└── CHANGELOG.md
```

## 环境要求

- Python 3.10+
- Hermes CLI 可用（`hermes`）
- NapCat/OneBot v11 可用

## 快速开始

```bash
cd napcat_hermes_bridge
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python main.py
```

## 关键配置（.env）

## 关键配置（.env）

```env
ONEBOT_WS_URL=ws://127.0.0.1:3001
ONEBOT_ACCESS_TOKEN=***
HERMES_CMD=hermes
HERMES_HOST=127.0.0.1
HERMES_PORT=8643
HERMES_BASE_URL=http://127.0.0.1:8643/v1
HERMES_API_KEY=***
MANAGE_HERMES_PROCESS=false
HERMES_STARTUP_TIMEOUT=30

DEFAULT_PROFILE=default
ALLOWED_PROFILES=default,senpai,coder,study,research

ADMINS=123456789
REQUIRE_MENTION=true
KEYWORDS=hermes,赫尔墨斯,小助手

# 健康检查
HEALTH_SERVER_ENABLED=true
HEALTH_HOST=127.0.0.1
HEALTH_PORT=8303

# 自动健康恢复（仅在 MANAGE_HERMES_PROCESS=true 时生效）
HEARTBEAT_ENABLED=true
HEARTBEAT_INTERVAL=30
HEARTBEAT_FAILURE_THRESHOLD=3

# 媒体处理
MEDIA_ENABLED=true
MEDIA_DIR=./data/media
ARTIFACT_DIR=./data/artifacts
MAX_UPLOAD_SIZE_MB=50
MAX_ARTIFACT_SIZE_MB=100

# 配置热重载
ENV_RELOAD_ENABLED=true
ENV_RELOAD_INTERVAL=3
```

说明：
- 推荐 `MANAGE_HERMES_PROCESS=false`：Hermes 由你手动托管，bridge 只调 API。
- 完整配置项请参考 `.env.example` 文件。

## 命令说明

### bridge 处理命令

- `/ping`：检查 Bridge / NapCat / Hermes 连通性
- `/new`、`/reset`：开启当前 QQ 会话的新 generation
- `/profile list`
- `/profile use <name>`（管理员）
- `/profile restart`（管理员）
- `/reloadenv`（管理员）

## 会话连续性规则

```text
私聊: napcat:<profile>:u<user_id>:v<generation>
群聊: napcat:<profile>:g<group_id>:v<generation>
```

同一会话 + 同一 profile + 同一 generation 会复用同一条 Hermes 对话链。
`/new` 与 `/reset` 只影响当前 QQ 会话。

## Windows 兼容说明

本项目可在 Linux/WSL 与 Windows 运行，兼容建议如下：

1. 推荐部署方式
   - 首选：WSL 内运行 NapCat + Hermes + bridge（最稳定）
   - 次选：Windows 原生 Python 运行 bridge，Hermes/NapCat 保持同机可达
   - Windows 可直接从 `.env.windows.example` 复制生成 `.env`

2. 子进程命令兼容
   - `HERMES_CMD` 支持 Windows 路径（例如 `C:\\Users\\me\\AppData\\Local\\Programs\\hermes\\hermes.exe`）
   - 已针对 Windows 命令分词做兼容处理

3. 文件 URI 兼容
   - 已兼容 `file:///C:/...` 与 UNC 路径（`file://server/share/...`）转换

4. 信号处理
   - Windows 可能不支持 `add_signal_handler`，项目已做降级处理

## 自检与测试

```bash
python3 -m compileall -q src tests main.py
python3 -m unittest discover -s tests -v
```

一键工程化检查：

```bash
bash scripts/check.sh
```

Windows PowerShell：

```powershell
./scripts/check.ps1
```

若缺依赖请先安装 `requirements.txt`。

## 常见问题

1. `/ping` 显示 Hermes FAIL
   - 检查 Hermes 网关是否启动
   - 检查 `HERMES_BASE_URL`、`HERMES_API_KEY`

2. `/profile use` 不生效
   - 确认你是管理员 (`ADMINS`)
   - 若 `MANAGE_HERMES_PROCESS=false`，bridge 不会自动切换外部进程

3. 文件无法发送
   - 确认文件位于 `ARTIFACT_DIR`
   - 确认扩展名/大小未超出配置限制

4. 健康检查服务无法访问
   - 确认 `HEALTH_SERVER_ENABLED=true`
   - 检查 `HEALTH_HOST` 和 `HEALTH_PORT` 配置
   - 确认端口未被占用

5. Hermes Gateway 频繁重启
   - 检查 `HEARTBEAT_INTERVAL` 和 `HEARTBEAT_FAILURE_THRESHOLD` 配置
   - 确认 `MANAGE_HERMES_PROCESS=true`
   - 查看日志中的心跳检测记录

6. 配置热重载不生效
   - 确认 `ENV_RELOAD_ENABLED=true`
   - 检查 `.env` 文件权限
   - 部分配置（如 OneBot 地址）需要重启 bridge 才能生效
