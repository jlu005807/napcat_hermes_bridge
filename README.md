# napcat_hermes_bridge

一个基于 Python 的 QQ 个人号到 Hermes Agent 的桥接项目。

核心源码位于 `src/`，根目录 `main.py` 仅作为启动入口。

项目用于把 NapCat / OneBot v11 收到的 QQ 消息转发给 Hermes，并把 Hermes 的回复发送回 QQ。  
适合在 WSL / Linux 环境中运行，推荐 NapCat、Hermes、bridge 都部署在同一个 WSL 环境内。

---

## 当前功能

```text
1. QQ 私聊 / 群聊消息接入 Hermes
2. 支持 Hermes default agent 和具名 profile 切换
3. 支持按 QQ 私聊 / 群聊维持稳定 Hermes conversation，不因 bridge 重启或定时健康检查重复开会话
4. 支持 /ping 分层检查 Bridge / NapCat / Hermes 连通性
5. 支持 /reloadenv 热重载 .env
6. 支持 /model 会话内切换模型（bridge 映射为 Hermes API model 字段 + 本地存偏好）
7. 支持 .env 热重载
8. 支持用户上传图片/文件，保存到 data/media/incoming
9. 支持 Hermes 通过 [[send_image:path]] 返回图片
10. 支持 Hermes 通过 [[send_file:path]] 返回文件
11. 支持 artifact 安全校验，防止发送 .env、key、pem 等敏感文件
12. OneBot 断线重连不会重启 Hermes gateway
13. 切换 profile 时使用 gateway run --replace，无需先 stop
14. 支持自定义 prompt 上下文模板（PROMPT_CONTEXT_PREFIX）
15. 自动健康恢复：Hermes Gateway 崩溃后自动重启（HEARTBEAT_*）
16. 支持 Hermes API Key 鉴权（HERMES_API_KEY -> Authorization Bearer）
17. MessageRouter 内置 message_id 去重 + 机器人自消息过滤，降低回环导致的会话翻倍
18. 非托管模式（MANAGE_HERMES_PROCESS=false）下 bridge 不会 stop 外部 Hermes 进程
19. 支持 /new 与 /reset 开启当前 QQ 会话的新 Hermes conversation generation
```

---

## 项目结构

```text
napcat_hermes_bridge/
├── main.py                         # 根目录启动入口，转发到 src/app.py
├── src/
│   ├── app.py                      # 程序主入口
│   └── bridge/
│       ├── config/                 # 配置读取与热重载
│       │   ├── config.py
│       │   └── reloader.py
│       ├── clients/                # 外部服务客户端
│       │   ├── onebot.py           # NapCat / OneBot WebSocket 客户端
│       │   └── hermes.py           # Hermes API 客户端
│       ├── core/                   # 核心业务流程
│       │   ├── router.py           # QQ 消息路由与命令处理
│       │   ├── profile_manager.py  # Hermes profile 启停与切换
│       │   ├── state.py            # 本地状态持久化
│       │   ├── message_parser.py   # OneBot 消息段解析
│       │   └── model_spec.py       # /model 参数解析
│       ├── media/                  # 图片/文件输入输出
│       │   ├── manager.py          # 用户上传文件处理
│       │   ├── artifact_parser.py  # 解析 [[send_image:path]] / [[send_file:path]]
│       │   └── artifact_sender.py  # 安全发送 artifact
│       ├── utils/                  # 通用工具
│       │   ├── formatter.py
│       │   └── security.py
│       └── server/
│           └── health.py           # 健康检查 HTTP 服务
├── requirements.txt
├── .env.example
├── pyproject.toml
├── VERSION
├── CHANGELOG.md
└── data/
    ├── media/incoming/
    └── artifacts/
```

---

## 快速开始

### 1. 安装依赖

```bash
cd napcat_hermes_bridge

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. 启动 NapCat

推荐 NapCat 和本项目都运行在 WSL 中。

NapCat OneBot v11 建议配置：

```text
Host: 127.0.0.1
Port: 3001
messagePostFormat: array
Token: 留空或自行设置
```

如果设置了 Token，需要和 `.env` 的 `ONEBOT_ACCESS_TOKEN` 保持一致。

注意：如果 NapCat 同时启用了 `httpServers` 和 `websocketServers`，请优先使用 `websocketServers` 对应的 token。两者不一致会导致 bridge 连接后立刻鉴权失败并反复重连。

### 3. 配置 `.env`

```bash
cp .env.example .env
nano .env
```

核心配置示例：

```env
ONEBOT_WS_URL=ws://127.0.0.1:3001
ONEBOT_ACCESS_TOKEN=***

HERMES_CMD=hermes
HERMES_HOST=127.0.0.1
HERMES_PORT=8643
HERMES_BASE_URL=http://127.0.0.1:8643/v1
HERMES_API_KEY=***   # 与 Hermes 侧 API_SERVER_KEY 保持一致
MANAGE_HERMES_PROCESS=false

DEFAULT_PROFILE=default
ALLOWED_PROFILES=default,senpai,coder,study,research
DEFAULT_PROFILE_MODEL=hermes-agent

BOT_QQ=1789598645
ADMINS=1289406660

REQUIRE_MENTION=true
KEYWORDS=hermes,赫尔墨斯,小助手

MEDIA_ENABLED=true
MEDIA_DIR=./data/media
ARTIFACT_DIR=./data/artifacts
```

其中：

```text
BOT_QQ   = NapCat 登录的机器人 QQ
ADMINS   = 可以执行管理命令的 QQ
```

### 4. 启动 bridge

```bash
source .venv/bin/activate
python main.py
```

正常日志类似：

```text
[HermesProfile] starting profile: default
[HermesProfile] command: hermes gateway run --replace
[HermesProfile] profile ready: default
[ConfigReloader] watching .env, interval=3s
[Health] http://127.0.0.1:8303/health
[OneBot] connected: ws://127.0.0.1:3001
```

---

## 命令说明

### Bridge 特有命令

以下命令由 bridge 自行处理，不经过 Hermes：

```text
/ping
```

分层检查 Bridge / NapCat / Hermes 是否连通。

```text
/reloadenv
```

手动重载 `.env`（仅管理员）。

### 管理命令

以下命令只有管理员可以执行。  
非管理员发送这些命令时，会被当成普通对话交给 Hermes。

```text
/profile
/profile list
/profile use <profile>
/profile restart
```

查看、切换或重启 Hermes profile。

### Hermes 会话命令

当前 bridge 通过 Hermes API Server 的 `/v1/responses` 接入。这个接口支持 `conversation` 字段，
但不会进入 `gateway/platforms/base.py` / `gateway/run.py` 的平台命令分发层。
所以会影响 API 会话链的命令由 bridge 做等价映射：

```text
/status          - 查看当前运行状态和模型信息
/model           - 查看当前 QQ 会话模型偏好
/model <model>   - 设置后续请求的 API model 字段
/model reset     - 恢复默认 API model
/new             - 当前 QQ 会话开启新的 Hermes conversation generation
/reset           - 同 /new
```

支持示例：

```text
/model
/model zai:glm-5
/model claude-sonnet-4
/model custom:qwen-2.5
/model custom
/model custom:local:qwen-2.5
/new
/reset
```

会话连续性规则：

```text
QQ 私聊：conversation = napcat:<profile>:u<user_id>:v<generation>
QQ 群聊：conversation = napcat:<profile>:g<group_id>:v<generation>
```

同一个 QQ 会话、同一个 Hermes profile、同一个 generation 会复用同一条 Hermes Responses API 链。
`/new` 或 `/reset` 只递增 generation，不会重启 Hermes，也不会清空其他 QQ 会话。

---

## 图片和文件

用户上传图片或文件后，bridge 会保存到：

```text
data/media/incoming/
```

Hermes 如果要返回图片或文件，需要先把文件放到：

```text
data/artifacts/
```

然后在回复中使用：

```text
[[send_image:test.png]]
[[send_file:test.txt]]
```

安全限制：

```text
1. 只能发送 ARTIFACT_DIR 内的文件
2. 禁止路径穿越，例如 ../../.env
3. 禁止发送 .env、*.key、*.pem、auth.json 等敏感文件
4. 会检查文件扩展名和大小
```

---

## 测试流程

### 1. 基础连通测试

QQ 私聊机器人：

```text
/status
/ping
```

预期：

```text
/status 显示系统状态正常
/ping 显示 Bridge、NapCat、Hermes 均 OK
```

### 2. 普通聊天测试

```text
你好，介绍一下你是谁
```

预期 Hermes 正常回复。

### 3. Profile 测试

```text
/profile list
/profile use senpai
/profile use default
```

切换 profile 时日志应类似：

```text
[HermesProfile] command: hermes -p senpai gateway run --replace
[HermesProfile] profile ready: senpai
```

不应再出现：

```text
Gateway already running (PID xxx)
```

### 4. Model 测试

```text
/model zai:glm-5
/status
```

预期：

```text
1) /model 转发给 Hermes，agent 在会话内原生处理
2) /status 中 runtime_model 更新为最近检测到的模型
```

### 5. 文件发送测试

准备文件：

```bash
mkdir -p data/artifacts
echo "hello from bridge" > data/artifacts/test.txt
```

QQ 发送：

```text
请只回复：
[[send_file:test.txt]]
```

预期 QQ 收到 `test.txt`。

### 6. 图片发送测试

准备图片：

```bash
python - <<'PY'
from pathlib import Path
import base64

Path("data/artifacts").mkdir(parents=True, exist_ok=True)

png_base64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8"
    "/x8AAwMCAO+/p9sAAAAASUVORK5CYII="
)

Path("data/artifacts/test.png").write_bytes(base64.b64decode(png_base64))
print("created data/artifacts/test.png")
PY
```

QQ 发送：

```text
请只回复：
[[send_image:test.png]]
```

预期 QQ 收到图片。

### 7. OneBot 重连测试

停止 NapCat 或关闭 OneBot WebSocket。

预期 bridge 日志显示：

```text
[OneBot] reconnecting in 5 seconds; Hermes gateway will stay running...
```

不应该因为 OneBot 断开而重启 Hermes gateway。

---

## GitHub 上传

确认仓库状态：

```bash
git status
git log --oneline --decorate -5
```

推送到 GitHub：

```bash
git remote add origin git@github.com:jlu005807/<repo-name>.git
git branch -M main
git push -u origin main
```

---

## 注意事项

1. `.env` 不要提交到 GitHub。
2. 推荐 `MANAGE_HERMES_PROCESS=false`（Hermes 由你手动托管，bridge 只调用 API）。

3. 如果切换 profile 失败，且你使用的是托管模式（`MANAGE_HERMES_PROCESS=true`），可手动执行：

```bash
hermes gateway stop
hermes -p senpai gateway stop
```

4. 如果 `/ping` 中 Hermes 失败，检查：

```bash
curl http://127.0.0.1:8643/v1/models \
  -H "Authorization: Bearer your_hermes_api_key"
```

5. 如果 `/ping` 中 NapCat 失败，检查 NapCat OneBot WebSocket 和 Token。
