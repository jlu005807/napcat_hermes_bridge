# napcat_hermes_bridge

## 文档导航

建议按下面顺序阅读：

```text
README.md                         # 项目总览与基础使用
docs/QUICKSTART.md                # 最短路径跑通项目
docs/ARCHITECTURE.md              # 项目架构与消息链路
docs/LIFECYCLE.md                # Hermes gateway 与 OneBot 重连生命周期
docs/GATEWAY_CLI.md              # Hermes gateway run --replace / stop 说明
docs/MODEL_COMMAND.md            # /model 模型切换命令说明
docs/STATUS_COMMAND.md           # /status 状态命令说明
docs/CONFIGURATION.md             # .env 配置项完整说明
docs/ENV_RELOAD.md                 # .env 热重载说明
docs/NAPCAT_SETUP.md              # NapCat / OneBot 配置说明
docs/WSL_ALL_IN_ONE.md            # WSL 全部本地运行说明
docs/PROFILE_SWITCHING.md         # Hermes default agent 与 profile 切换
docs/MEDIA_AND_ARTIFACTS.md       # 图片/文件输入输出说明
docs/SECURITY.md                  # 安全边界与敏感文件防护
docs/TROUBLESHOOTING.md           # 常见问题排查
docs/PING.md                      # /ping 分层连通性检查
docs/DEV_NOTES.md                 # 开发与扩展说明
docs/CODE_STYLE.md                # 代码风格说明
docs/MAINTENANCE.md               # 维护说明
docs/RELEASE_CHECKLIST.md         # 发布检查清单
CHANGELOG.md                      # 版本变更记录
```

如果你只是想先跑通，优先看：

```text
1. docs/QUICKSTART.md
2. docs/NAPCAT_SETUP.md
3. docs/PROFILE_SWITCHING.md
4. docs/TROUBLESHOOTING.md
```


一个使用 **Python** 实现的 NapCat / OneBot v11 到 Hermes Agent 的桥接项目。

它可以把 QQ 个人号收到的私聊或群聊消息转发给 Hermes，并把 Hermes 的回复发送回 QQ。

本项目重点支持：

- NapCat OneBot v11 WebSocket 接入
- Hermes `/v1/responses` API 调用
- 单 Hermes gateway 固定端口运行
- QQ 命令切换 Hermes profile
- 不同 profile 使用不同 `config.yaml`、`.env`、`SOUL.md`、skills 和 memories
- 用户上传图片/文件后保存到 `data/media/incoming` 并传给 Hermes
- Hermes artifact 输出：`[[send_image:path]]` / `[[send_file:path]]`
- 中文注释，方便学习和二次开发
- 安全 `.gitignore`，避免提交密钥和运行状态

---



## 最终版说明

当前最终版重点面向：

```text
NapCat 在 WSL
Hermes 在 WSL
napcat_hermes_bridge 在 WSL
```

核心能力：

```text
1. QQ 文本消息接入 Hermes
2. Hermes default agent 与具名 profile 切换
3. /model 在当前 profile 内切换 Model
4. /status 查看精简系统状态
5. /ping 做 Bridge / NapCat / Hermes 分层连通检查
6. 用户上传图片/文件保存到 data/media/incoming
7. Hermes 通过 [[send_image:path]] / [[send_file:path]] 返回 artifact
8. OneBot 断线重连不会重启 Hermes gateway
9. 切换 profile 时使用 gateway stop + gateway run --replace
```

推荐 `.env` 核心配置：

```env
ONEBOT_WS_URL=ws://127.0.0.1:3001

HERMES_HOST=127.0.0.1
HERMES_PORT=8643
HERMES_BASE_URL=http://127.0.0.1:8643/v1

BOT_QQ=1789598645
ADMINS=1289406660
```


## 当前版本边界

当前版本重点是一个稳定、安全、易理解的 QQ 到 Hermes 桥接层。

已经支持：

```text
1. QQ 文本消息转发给 Hermes
2. Hermes 文本回复转发回 QQ
3. Hermes default agent 与具名 profile 切换
4. /ping 分层检查 Bridge / NapCat / Hermes
5. 用户上传图片/文件保存到 data/media/incoming
6. Hermes 通过 [[send_image:path]] / [[send_file:path]] 返回 artifact
7. 路径、扩展名、文件大小、敏感文件名安全校验
8. .env 自动热重载和 /reloadenv 手动重载
9. 健康检查服务会在重连时释放端口，避免端口占用
10. OneBot 断线重连不会重启 Hermes gateway
11. OneBot 正常关闭和异常断开都会延迟重连，避免快速重连刷屏
12. Hermes gateway 启动使用 run --replace，切换 profile 前会调用 gateway stop
```

暂不包含：

```text
1. 每个 QQ 用户独立 conversation
2. 每个群独立 conversation
3. Web 管理后台
4. 图片内容自动视觉理解
5. 语音转文字
6. 数据库持久化
```

其中第 4 点要特别说明：  
bridge 会保存图片并把本地路径交给 Hermes，但能否真正“看懂图片”，取决于当前 Hermes profile 的模型和工具能力。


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
│   ├── media_manager.py    # 保存用户上传图片/文件
│   ├── artifact_parser.py  # 解析 [[send_image:path]] / [[send_file:path]]
│   ├── artifact_sender.py  # 安全发送图片/文件 artifact
│   ├── security.py         # 路径、扩展名、大小安全校验
│   ├── health_server.py    # 健康检查服务
│   └── router.py           # 消息触发、命令处理、转发 Hermes
└── data/
    ├── media/
    │   └── incoming/       # 用户上传图片/文件保存目录
    ├── artifacts/          # Hermes 生成后允许发送的文件目录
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
ENV_FILE=.env
ENV_RELOAD_ENABLED=true
ENV_RELOAD_INTERVAL=3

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

MEDIA_ENABLED=true
MEDIA_DIR=./data/media
ARTIFACT_DIR=./data/artifacts
MAX_UPLOAD_SIZE_MB=50
MAX_ARTIFACT_SIZE_MB=100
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
| `MEDIA_DIR` | 用户上传图片/文件保存目录 |
| `ARTIFACT_DIR` | Hermes 生成文件后允许发送的目录 |
| `MAX_UPLOAD_SIZE_MB` | 用户上传文件大小限制 |
| `MAX_ARTIFACT_SIZE_MB` | 机器人发送 artifact 大小限制 |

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

MEDIA_ENABLED=true
MEDIA_DIR=./data/media
ARTIFACT_DIR=./data/artifacts
MAX_UPLOAD_SIZE_MB=50
MAX_ARTIFACT_SIZE_MB=100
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


## 11. 图片/文件输入输出

本项目支持三种能力：

```text
1. 用户上传图片/文件后，bridge 保存到 data/media/incoming
2. bridge 把本地路径写入 prompt，交给 Hermes
3. Hermes 回复 [[send_image:path]] 或 [[send_file:path]]，bridge 发送图片/文件到 QQ
```

### 11.1 用户上传图片/文件

当用户在 QQ 中发送图片或文件时，bridge 会尽量从 OneBot 消息段中提取：

```text
image.url
image.file
file.url
file.file
file.file_id
```

并保存到：

```text
data/media/incoming/
```

然后传给 Hermes 的 prompt 会包含类似信息：

```text
用户上传了以下图片/文件，bridge 已保存到本地：
1. 类型：image
   原始文件名：xxx.jpg
   本地路径：/absolute/path/data/media/incoming/xxx.jpg
   来源：https://...
```

如果当前 Hermes profile 有读取本地文件或视觉能力，就可以根据路径处理。

### 11.2 Hermes 发送图片

Hermes 需要先把要发送的图片放到：

```text
data/artifacts/
```

然后在回复中输出：

```text
[[send_image:result.png]]
```

也支持子目录：

```text
[[send_image:images/result.png]]
```

bridge 会检查该路径必须位于 `ARTIFACT_DIR` 内，然后用 OneBot 图片消息段发送。

### 11.3 Hermes 发送文件

Hermes 需要先把要发送的文件放到：

```text
data/artifacts/
```

然后在回复中输出：

```text
[[send_file:report.pdf]]
```

群聊中会调用：

```text
upload_group_file
```

私聊中会调用：

```text
upload_private_file
```

### 11.4 安全限制

为了防止敏感文件泄露，bridge 会限制：

```text
1. 只能发送 ARTIFACT_DIR 目录内的文件
2. 禁止 ../ 路径穿越
3. 禁止发送 .env、auth.json、*.key、*.pem 等敏感文件名
4. 限制扩展名
5. 限制文件大小
```

例如，下面这种会被拒绝：

```text
[[send_file:/home/ozy/.hermes/.env]]
[[send_file:../../.env]]
```

推荐让 Hermes profile 在 SOUL.md 中记住：

```text
如果需要给 QQ 用户返回文件，请先把文件保存到 ARTIFACT_DIR，然后回复 [[send_file:相对路径]]。
如果需要给 QQ 用户返回图片，请先把图片保存到 ARTIFACT_DIR，然后回复 [[send_image:相对路径]]。
```


## 12. 安全建议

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

## 13. 常见问题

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

## 14. 后续扩展方向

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

## 15. 代码阅读顺序

建议你按这个顺序看：

```text
main.py
bridge/config.py
bridge/onebot_client.py
bridge/router.py
bridge/hermes_client.py
bridge/profile_manager.py
bridge/media_manager.py
bridge/artifact_parser.py
bridge/artifact_sender.py
bridge/security.py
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


## 16. Artifact 常见问题

### 1）`[[send_image:path]]` 没有发送

检查：

```text
1. 文件是否真的存在于 ARTIFACT_DIR
2. path 是否是相对 ARTIFACT_DIR 的路径
3. 扩展名是否在 ALLOWED_IMAGE_EXTENSIONS 中
4. 文件是否超过 MAX_ARTIFACT_SIZE_MB
```

### 2）`[[send_file:path]]` 被拒绝

bridge 会拒绝：

```text
.env
auth.json
*.key
*.pem
../ 路径穿越
ARTIFACT_DIR 外的绝对路径
```

这是为了防止 Hermes 被提示注入后泄露本地密钥。

### 3）用户上传图片后 Hermes 看不到内容

当前 bridge 会保存图片并把路径传给 Hermes。  
是否能真正理解图片，取决于当前 Hermes profile 是否有视觉模型或读取本地文件的工具能力。


## `/status` 状态说明

新版 `/status` 只返回精简状态摘要：

```text
1. 系统整体状态
2. 当前 profile
3. 当前 model
4. 当前 conversation
5. Hermes gateway 是否运行
6. OneBot / NapCat 是否连接
```

如果要看分层连通性，请使用：

```text
/ping
```

详细说明见：

```text
docs/STATUS_COMMAND.md
```


## 最终回归测试清单

建议按下面顺序测试：

```text
1. 启动 NapCat，确认 OneBot WebSocket 监听 127.0.0.1:3001
2. 启动 bridge：python main.py
3. QQ 私聊 /status
4. QQ 私聊 /ping
5. 普通聊天测试
6. /profile list
7. /profile use senpai
8. /profile use default
9. /model
10. /model zai:glm-5
11. /reloadenv
12. 上传图片
13. 上传文件
14. [[send_file:test.txt]]
15. [[send_image:test.png]]
16. 停止 NapCat，确认 Hermes gateway 不重启
17. 重启 NapCat，确认 /ping 恢复
18. Ctrl+C 退出，确认 Hermes gateway 被 stop
```

重点观察日志中不应该在 OneBot 断开时反复出现：

```text
[HermesProfile] stopping profile: default
[HermesProfile] starting profile: default
```

切换 profile 时应该看到类似：

```text
[HermesProfile] stop command: hermes gateway stop
[HermesProfile] command: hermes -p senpai gateway run --replace
[HermesProfile] profile ready: senpai
```


```text
docs/FINAL_RELEASE.md           # 最终发布说明
```
