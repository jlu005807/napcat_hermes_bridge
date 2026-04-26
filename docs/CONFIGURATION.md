# 配置说明

## 0. `.env` 热重载配置

```env
ENV_FILE=.env
ENV_RELOAD_ENABLED=true
ENV_RELOAD_INTERVAL=3
```

### `ENV_FILE`

指定配置文件路径，默认是 `.env`。

### `ENV_RELOAD_ENABLED`

是否启用后台热重载。

### `ENV_RELOAD_INTERVAL`

检查 `.env` 文件变化的间隔，单位秒。

管理员也可以在 QQ 中发送：

```text
/reloadenv
```

手动重载配置。

更多说明见：

```text
docs/ENV_RELOAD.md
```


项目使用 `.env` 作为本地配置文件。

不要提交 `.env` 到 Git。  
仓库中只应该提交 `.env.example`。

---

## 1. NapCat / OneBot 配置

```env
ONEBOT_WS_URL=ws://127.0.0.1:3001
ONEBOT_ACCESS_TOKEN=
```

### `ONEBOT_WS_URL`

NapCat OneBot v11 正向 WebSocket 地址。

常见值：

```env
ONEBOT_WS_URL=ws://127.0.0.1:3001
```

### `ONEBOT_ACCESS_TOKEN`

如果 NapCat 设置了 token，这里必须一致。

如果 NapCat 没有设置 token，留空即可。

---

## 2. Hermes gateway 配置

```env
HERMES_CMD=hermes
HERMES_HOST=127.0.0.1
HERMES_PORT=8643
HERMES_BASE_URL=http://127.0.0.1:8643/v1
HERMES_API_KEY=change-me-local-dev
MANAGE_HERMES_PROCESS=true
HERMES_STARTUP_TIMEOUT=30
```

### `HERMES_CMD`

Hermes 命令。

如果系统 PATH 中能直接运行：

```bash
hermes
```

就保持：

```env
HERMES_CMD=hermes
```

如果不能，可以写绝对路径：

```env
HERMES_CMD=/home/ozy/.local/bin/hermes
```

### `HERMES_HOST` / `HERMES_PORT`

bridge 启动 Hermes gateway 时使用的固定监听地址。

推荐只监听本机：

```env
HERMES_HOST=127.0.0.1
HERMES_PORT=8643
```

### `HERMES_BASE_URL`

bridge 调用 Hermes API 的地址。

通常和上面的 host/port 对应：

```env
HERMES_BASE_URL=http://127.0.0.1:8643/v1
```

### `HERMES_API_KEY`

Hermes API Server Key。

bridge 会在启动 Hermes 子进程时设置：

```text
API_SERVER_KEY=<HERMES_API_KEY>
```

并在请求时带上：

```text
Authorization: Bearer <HERMES_API_KEY>
```

### `MANAGE_HERMES_PROCESS`

是否由 bridge 管理 Hermes 进程。

推荐：

```env
MANAGE_HERMES_PROCESS=true
```

含义：

```text
bridge 启动时自动启动 Hermes gateway
/profile use coder 时自动切换 profile
程序退出时停止 Hermes 子进程
```

如果设为 false：

```env
MANAGE_HERMES_PROCESS=false
```

则需要你自己手动启动 Hermes API Server，bridge 只调用 API，不负责切换进程。

---

## 3. Hermes Profile 配置

```env
DEFAULT_PROFILE=default
ALLOWED_PROFILES=default,qqbot,coder,study,research
DEFAULT_PROFILE_MODEL=hermes-agent
HERMES_CONVERSATION_PREFIX=qq-main
```

### `DEFAULT_PROFILE`

默认 profile。

推荐：

```env
DEFAULT_PROFILE=default
```

这里的 `default` 是特殊值，表示 Hermes 默认 agent。

当当前 profile 是 `default` 时，bridge 启动：

```bash
hermes gateway
```

不是：

```bash
hermes -p default gateway
```

### `ALLOWED_PROFILES`

允许 QQ 命令切换的 profile 白名单。

例如：

```env
ALLOWED_PROFILES=default,coder,study,research
```

用户只能切换到这里列出的 profile。

### `DEFAULT_PROFILE_MODEL`

Hermes 默认 agent 在 `/v1/responses` 中使用的 model 名。

默认：

```env
DEFAULT_PROFILE_MODEL=hermes-agent
```

如果你的 Hermes 默认 agent 暴露出的模型名不同，可以改这里。

### `HERMES_CONVERSATION_PREFIX`

conversation 名称前缀。

例如：

```env
HERMES_CONVERSATION_PREFIX=qq-main
```

最终会生成：

```text
qq-main-default-v0
qq-main-coder-v0
```

执行 `/new` 后会变成：

```text
qq-main-default-v1
```

---

## 4. QQ 机器人配置

```env
BOT_QQ=
BOT_NAME=HermesQQ
ADMINS=123456789
ALLOWED_USERS=
ALLOWED_GROUPS=
BLOCKED_USERS=
```

### `BOT_QQ`

机器人 QQ 号。

可以手动填写：

```env
BOT_QQ=123456789
```

也可以留空，bridge 会尝试通过 OneBot `get_login_info` 获取。

### `BOT_NAME`

机器人显示名称，仅用于帮助文本和 prompt。

### `ADMINS`

管理员 QQ 号。

多个用英文逗号隔开：

```env
ADMINS=111111,222222
```

只有管理员可以执行：

```text
/profile use <name>
/profile restart
/new
```

### `ALLOWED_USERS`

用户白名单。

留空表示不限制私聊用户。

### `ALLOWED_GROUPS`

群白名单。

留空表示不限制群。

建议测试阶段先只允许一个测试群：

```env
ALLOWED_GROUPS=你的测试群号
```

### `BLOCKED_USERS`

黑名单用户。

命中后完全忽略。

---

## 5. 群聊触发配置

```env
REQUIRE_MENTION=true
KEYWORDS=hermes,赫尔墨斯,小助手
PRIVATE_CHAT_ENABLED=true
GROUP_CHAT_ENABLED=true
```

### `REQUIRE_MENTION`

推荐：

```env
REQUIRE_MENTION=true
```

含义：

```text
群聊必须 @机器人 或包含关键词才触发
```

如果设为 false，群里所有消息都会触发，不推荐。

### `KEYWORDS`

关键词触发列表。

例如：

```env
KEYWORDS=hermes,赫尔墨斯,小助手
```

群里发送：

```text
小助手 帮我解释一下观察者模式
```

即可触发。

---

## 6. 回复与请求配置

```env
MAX_REPLY_LENGTH=1200
SEND_INTERVAL_MS=600
REQUEST_TIMEOUT=180
REJECT_WHEN_BUSY=true
```

### `MAX_REPLY_LENGTH`

单条 QQ 回复最大长度。超过后自动分段。

### `SEND_INTERVAL_MS`

多段消息之间的发送间隔。

适当设置可以减少刷屏和风控。

### `REQUEST_TIMEOUT`

Hermes 请求超时。

### `REJECT_WHEN_BUSY`

当前已有消息正在处理时，是否拒绝新消息。

推荐：

```env
REJECT_WHEN_BUSY=true
```

---

## 7. 健康检查配置

```env
HEALTH_SERVER_ENABLED=true
HEALTH_HOST=127.0.0.1
HEALTH_PORT=8303
```

访问：

```bash
curl http://127.0.0.1:8303/health
```

可以看到当前 profile、conversation、media 目录等状态。

---

## 8. 图片/文件配置

```env
MEDIA_ENABLED=true
MEDIA_DIR=./data/media
ARTIFACT_DIR=./data/artifacts
MAX_UPLOAD_SIZE_MB=50
MAX_ARTIFACT_SIZE_MB=100
ALLOWED_UPLOAD_EXTENSIONS=.txt,.md,.pdf,.docx,.xlsx,.png,.jpg,.jpeg,.gif,.webp,.zip,.cpp,.c,.h,.hpp,.py,.json,.yaml,.yml,.csv
ALLOWED_IMAGE_EXTENSIONS=.png,.jpg,.jpeg,.gif,.webp
ALLOWED_FILE_EXTENSIONS=.txt,.md,.pdf,.docx,.xlsx,.zip,.png,.jpg,.jpeg,.gif,.webp,.cpp,.c,.h,.hpp,.py,.json,.yaml,.yml,.csv
```

### `MEDIA_DIR`

用户上传文件保存目录。

实际保存到：

```text
data/media/incoming/
```

### `ARTIFACT_DIR`

Hermes 生成文件后允许发送的目录。

只有这个目录下的文件能通过：

```text
[[send_image:path]]
[[send_file:path]]
```

发送给 QQ。

### `MAX_UPLOAD_SIZE_MB`

用户上传文件大小限制。

### `MAX_ARTIFACT_SIZE_MB`

机器人发送 artifact 文件大小限制。

### `ALLOWED_*_EXTENSIONS`

扩展名白名单。

不在白名单内的文件会被拒绝。
