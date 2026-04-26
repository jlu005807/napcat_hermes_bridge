# napcat_hermes_bridge

一个使用 **Python** 实现的 NapCat / OneBot v11 到 Hermes Agent 的桥接项目。

它可以把 QQ 个人号收到的私聊或群聊消息转发给 Hermes，并把 Hermes 的回复发送回 QQ。

本项目重点支持：

- NapCat OneBot v11 WebSocket 接入
- Hermes `/v1/responses` API 调用
- 单 Hermes gateway 固定端口运行
- QQ 命令切换 Hermes profile
- 不同 profile 使用不同 `config.yaml`、`.env`、`SOUL.md`、skills 和 memories
- 中文注释，方便学习和二次开发
- 安全 `.gitignore`，避免提交密钥和运行状态

---

## 1. 工作原理

整体链路：

```text
QQ 个人号
  ↓
NapCat / OneBot v11
  ↓ WebSocket
napcat_hermes_bridge
  ↓ HTTP
当前 Hermes profile 的 gateway
  ↓
Hermes Agent
  ↓
QQ 回复
```

项目不是直接读取 Hermes 的配置文件，而是连接一个正在运行的 Hermes API Server。

如果开启 `MANAGE_HERMES_PROCESS=true`，bridge 会自动管理 Hermes 进程：

```text
启动 bridge
  ↓
自动执行 hermes gateway，也就是连接 Hermes 默认 agent
  ↓
QQ 中发送 /profile use coder
  ↓
停止默认 agent gateway
  ↓
启动 hermes -p coder gateway
```

这样你不需要同时启动多个 Hermes profile，只需要通过 QQ 命令切换当前 profile。

---

## 2. 项目结构

```text
napcat_hermes_bridge/
├── main.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── bridge/
│   ├── config.py           # 读取 .env 配置
│   ├── state.py            # 保存当前 profile 和 conversation 版本
│   ├── onebot_client.py    # 连接 NapCat OneBot WebSocket
│   ├── hermes_client.py    # 调用 Hermes /v1/responses
│   ├── profile_manager.py  # 启动、停止、切换 Hermes profile
│   ├── message_parser.py   # 解析 OneBot 消息段
│   ├── formatter.py        # 清洗 Markdown，适配 QQ
│   ├── health_server.py    # 健康检查服务
│   └── router.py           # 消息触发、命令处理、转发 Hermes
└── data/
    └── .gitkeep
```

---

## 3. 安装依赖

建议 Python 版本：

```bash
python --version
```

推荐 Python 3.10+。

安装依赖：

```bash
pip install -r requirements.txt
```

或者使用虚拟环境：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows PowerShell：

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---


## 3.1 Hermes 默认 agent 与具名 profile

Hermes 本身有一个默认 agent，也就是不加 `-p` 时启动的配置：

```bash
hermes gateway
```

本项目中约定：

```env
DEFAULT_PROFILE=default
```

表示连接 Hermes 默认 agent。

当当前 profile 是 `default` 时，bridge 会启动：

```bash
hermes gateway
```

不会启动：

```bash
hermes -p default gateway
```

而当切换到具名 profile，例如 `coder` 时，bridge 才会启动：

```bash
hermes -p coder gateway
```

因此：

```text
default = Hermes 默认 agent
coder / study / research = Hermes 具名 profile
```

如果你的 Hermes 默认 agent 在 API 中暴露的模型名不是 `hermes-agent`，可以修改：

```env
DEFAULT_PROFILE_MODEL=hermes-agent
```


## 4. 准备 Hermes profile

假设你使用 Hermes 默认 agent，并额外准备这些具名 profile：

```text
default    # Hermes 默认 agent，不需要 hermes profile create default
coder
study
research
```

每个 profile 都有自己的：

```text
config.yaml
.env
SOUL.md
skills/
memories/
sessions/
```

示例：

```bash
# default 是 Hermes 默认 agent，不需要创建
hermes profile create coder
hermes profile create study
hermes profile create research
```

编辑不同 profile 的人设：

```bash
# 默认 agent 的 SOUL.md 通常在 Hermes 默认 home 下
nano ~/.hermes/SOUL.md

# 具名 profile 的 SOUL.md 在 profiles 目录下
nano ~/.hermes/profiles/coder/SOUL.md
nano ~/.hermes/profiles/study/SOUL.md
```

编辑不同 profile 的模型配置：

```bash
# 默认 agent 的配置
nano ~/.hermes/config.yaml

# 具名 profile 的配置
nano ~/.hermes/profiles/coder/config.yaml
```

注意：  
真正的底层模型、工具、skills、人格都由当前 Hermes profile 决定。  
bridge 只负责把 QQ 消息转给当前 profile 的 API Server。

---

## 5. 配置 NapCat

在 NapCat 中开启 OneBot v11 正向 WebSocket。

推荐配置：

```text
协议：OneBot v11
连接方式：正向 WebSocket
Host：127.0.0.1
Port：3001
messagePostFormat：array
Token：可留空，也可以设置
```

重点：

```text
messagePostFormat 必须建议设置为 array
```

因为 bridge 需要通过 OneBot 消息段判断群聊中是否 @ 机器人。

如果你在 NapCat 设置了 token，那么 `.env` 里的 `ONEBOT_ACCESS_TOKEN` 必须一致。

---

## 6. 配置 bridge

复制示例配置：

```bash
cp .env.example .env
```

编辑：

```bash
nano .env
```

最小配置示例：

```env
ONEBOT_WS_URL=ws://127.0.0.1:3001
ONEBOT_ACCESS_TOKEN=

HERMES_CMD=hermes
HERMES_HOST=127.0.0.1
HERMES_PORT=8643
HERMES_BASE_URL=http://127.0.0.1:8643/v1
HERMES_API_KEY=change-me-local-dev
MANAGE_HERMES_PROCESS=true

DEFAULT_PROFILE=default
ALLOWED_PROFILES=default,qqbot,coder,study,research

BOT_QQ=你的机器人QQ号
ADMINS=你的QQ号

REQUIRE_MENTION=true
KEYWORDS=hermes,赫尔墨斯,小助手
```

关键配置说明：

| 配置项 | 说明 |
|---|---|
| `ONEBOT_WS_URL` | NapCat OneBot WebSocket 地址 |
| `HERMES_CMD` | Hermes 命令路径 |
| `HERMES_PORT` | Hermes gateway 固定端口 |
| `HERMES_API_KEY` | Hermes API Server Key |
| `DEFAULT_PROFILE` | 默认启动的 Hermes profile |
| `ALLOWED_PROFILES` | 允许 QQ 命令切换的 profile |
| `ADMINS` | 管理员 QQ 号，只有管理员可以切换 profile |
| `REQUIRE_MENTION` | 群聊是否必须 @ 或关键词触发 |
| `KEYWORDS` | 群聊关键词触发列表 |

---

## 7. 启动

```bash
python main.py
```

启动成功后，你应该看到类似日志：

```text
[HermesProfile] starting profile: default
[HermesProfile] profile ready: default
[Health] http://127.0.0.1:8303/health
[OneBot] connected: ws://127.0.0.1:3001
```

健康检查：

```bash
curl http://127.0.0.1:8303/health
```

---

## 8. QQ 命令

私聊或群聊中可以使用：

```text
/ping
```

返回分层连通性检查结果。

完全连通时示例：

```text
✅ 完全连通

Bridge: ✅ OK - 已收到 QQ 消息
NapCat: ✅ OK - OneBot action 可用，登录 QQ：123456789
Hermes: ✅ OK - profile=default，conversation=qq-main-default-v0

Hermes 地址：http://127.0.0.1:8643/v1
```

如果 NapCat 和 bridge 已经连通，但 Hermes 不可用，会返回类似：

```text
⚠️ 部分连通

Bridge: ✅ OK - 已收到 QQ 消息
NapCat: ✅ OK - OneBot action 可用，登录 QQ：123456789
Hermes: ❌ FAIL - 连接失败：无法访问 http://127.0.0.1:8643/v1/models
```

这表示 QQ -> NapCat -> bridge 正常，但 bridge -> Hermes 失败。

查看帮助：

```text
/help
```

查看状态：

```text
/status
```

查看当前 Hermes profile：

```text
/profile
```

查看可切换 profile：

```text
/profile list
```

切换 profile，仅管理员可用：

```text
/profile use coder
```

重启当前 profile，仅管理员可用：

```text
/profile restart
```

为当前 profile 开启新会话，仅管理员可用：

```text
/new
```

---


## 8.1 `/ping` 分层连通性说明

`/ping` 不是简单返回 `pong`，而是检查三段链路：

```text
QQ -> NapCat -> bridge
bridge -> NapCat action API
bridge -> Hermes API Server
```

### 完全连通

```text
✅ 完全连通

Bridge: ✅ OK - 已收到 QQ 消息
NapCat: ✅ OK - OneBot action 可用，登录 QQ：123456789
Hermes: ✅ OK - profile=default，conversation=qq-main-default-v0
```

表示：

```text
QQ -> NapCat -> bridge -> Hermes
```

全部正常。

### Hermes 不可用

```text
⚠️ 部分连通

Bridge: ✅ OK - 已收到 QQ 消息
NapCat: ✅ OK - OneBot action 可用，登录 QQ：123456789
Hermes: ❌ FAIL - 连接失败：...
```

表示：

```text
QQ -> NapCat -> bridge
```

正常，但是：

```text
bridge -> Hermes
```

失败。

优先检查：

```text
1. Hermes gateway 是否启动
2. 当前 profile 是否存在
3. HERMES_PORT 是否正确
4. HERMES_API_KEY 是否匹配 API_SERVER_KEY
5. 端口是否被其他进程占用
```

### NapCat action 异常

```text
⚠️ 部分连通

Bridge: ✅ OK - 已收到 QQ 消息
NapCat: ❌ FAIL - OneBot action 调用失败：...
Hermes: ✅ OK - profile=default，conversation=qq-main-default-v0
```

表示 bridge 能收到消息，但主动调用 NapCat action 出错。  
优先检查：

```text
1. ONEBOT_ACCESS_TOKEN 是否正确
2. NapCat 是否仍然登录 QQ
3. OneBot WebSocket 是否允许 action 调用
```


## 9. 群聊触发规则

默认：

```env
REQUIRE_MENTION=true
```

群聊中只有下面情况会触发：

```text
@机器人 你好
```

或者包含关键词：

```text
小助手 帮我解释一下观察者模式
```

关键词来自：

```env
KEYWORDS=hermes,赫尔墨斯,小助手
```

如果设置：

```env
REQUIRE_MENTION=false
```

群里所有消息都会触发，不推荐，容易刷屏和风控。

---

## 10. Profile 切换逻辑

假设当前是：

```text
default
```

QQ 里发送：

```text
/profile use coder
```

bridge 内部执行：

```text
1. 停止 hermes gateway，也就是默认 agent
2. 启动 hermes -p coder gateway
3. 等待 http://127.0.0.1:8643/v1/models 就绪
4. 后续 QQ 消息都进入 coder profile
```

不同 profile 的会话名不同：

```text
qq-main-default-v0
qq-main-coder-v0
qq-main-study-v0
```

执行：

```text
/new
```

会把当前 profile 的会话版本加一，例如：

```text
qq-main-coder-v1
```

---

## 11. 安全建议

### 不要提交 `.env`

`.env` 已经在 `.gitignore` 中忽略。  
里面可能包含：

```text
HERMES_API_KEY
ONEBOT_ACCESS_TOKEN
```

不要上传到 GitHub。

### 不要把 QQ / Hermes 端口暴露到公网

推荐：

```text
NapCat WebSocket：127.0.0.1
Hermes API Server：127.0.0.1
Health Server：127.0.0.1
```

如果必须公网访问，请务必加反向代理、鉴权、防火墙。

### 个人 QQ 号风控

建议：

```env
REQUIRE_MENTION=true
MAX_REPLY_LENGTH=1200
SEND_INTERVAL_MS=600
ALLOWED_GROUPS=你的测试群号
ADMINS=你的QQ号
```

不要一开始接入很多群。

---

## 12. 常见问题

### 1）连接不上 NapCat

日志：

```text
Cannot connect to host 127.0.0.1:3001
```

检查：

```text
1. NapCat 是否已经登录 QQ
2. OneBot WebSocket 是否开启
3. 端口是否是 3001
4. ONEBOT_WS_URL 是否正确
```

---

### 2）群里 @ 机器人没有反应

检查：

```text
1. NapCat 的 messagePostFormat 是否为 array
2. BOT_QQ 是否填写正确
3. 如果 BOT_QQ 留空，get_login_info 是否成功
4. 群号是否被 ALLOWED_GROUPS 限制
```

---

### 3）Hermes 启动超时

日志：

```text
Hermes gateway 启动超时
```

检查：

```text
1. HERMES_CMD 是否正确
2. profile 是否存在，例如 qqbot
3. HERMES_PORT 是否被占用
4. 手动执行 hermes -p qqbot gateway 是否成功
```

---

### 4）Hermes 返回 401 / 403

通常是 API Key 不匹配。

检查：

```text
1. .env 中 HERMES_API_KEY
2. Hermes gateway 启动时的 API_SERVER_KEY
3. 是否有其他 Hermes 进程占用了同一端口
```

---

### 5）/profile use coder 失败

检查：

```text
1. coder 是否在 ALLOWED_PROFILES 里
2. ~/.hermes/profiles/coder 是否存在
3. 当前用户 QQ 是否在 ADMINS 里
4. MANAGE_HERMES_PROCESS 是否为 true
```

---

## 13. 后续扩展方向

当前版本默认是全局单会话。

后续可以扩展：

```text
1. 每个群一个 conversation
2. 每个 QQ 用户一个 conversation
3. 群聊中 /mode global/group/user 切换会话模式
4. 图片消息下载并传给多模态模型
5. 语音转文字
6. 长回复转合并转发
7. SQLite 保存更多状态
8. Web 管理页面
9. systemd 服务部署
```

---

## 14. 代码阅读顺序

建议你按这个顺序看：

```text
main.py
bridge/config.py
bridge/onebot_client.py
bridge/router.py
bridge/hermes_client.py
bridge/profile_manager.py
bridge/message_parser.py
bridge/formatter.py
bridge/state.py
```

其中最关键的是：

```text
router.py          消息怎么触发、怎么转发
profile_manager.py Hermes profile 怎么切换
hermes_client.py   怎么调用 /v1/responses
onebot_client.py   怎么和 NapCat 通信
```
