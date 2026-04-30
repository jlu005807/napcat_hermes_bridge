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

## 项目结构

```text
napcat_hermes_bridge/
├── main.py
├── src/
│   ├── app.py
│   └── bridge/
│       ├── clients/
│       ├── config/
│       ├── core/
│       ├── media/
│       ├── server/
│       └── utils/
├── tests/
├── requirements.txt
├── .env.example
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

```env
ONEBOT_WS_URL=ws://127.0.0.1:3001
ONEBOT_ACCESS_TOKEN=

HERMES_CMD=hermes
HERMES_HOST=127.0.0.1
HERMES_PORT=8643
HERMES_BASE_URL=http://127.0.0.1:8643/v1
HERMES_API_KEY=

MANAGE_HERMES_PROCESS=false
HERMES_STARTUP_TIMEOUT=30

DEFAULT_PROFILE=default
ALLOWED_PROFILES=default,senpai,coder,study,research

ADMINS=123456789
REQUIRE_MENTION=true
KEYWORDS=hermes,赫尔墨斯,小助手
```

说明：
- 推荐 `MANAGE_HERMES_PROCESS=false`：Hermes 由你手动托管，bridge 只调 API。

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
