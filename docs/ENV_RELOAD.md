# `.env` 热重载说明

本项目支持 `.env` 热重载。

热重载可以让你在不重启 bridge 的情况下修改部分配置，例如：

```text
关键词
群白名单
用户白名单
黑名单
管理员
回复长度
媒体目录
artifact 目录
允许切换的 profile
```

---

## 1. 配置项

```env
ENV_FILE=.env
ENV_RELOAD_ENABLED=true
ENV_RELOAD_INTERVAL=3
```

### `ENV_FILE`

指定配置文件路径。

默认：

```env
ENV_FILE=.env
```

### `ENV_RELOAD_ENABLED`

是否启用后台热重载。

```env
ENV_RELOAD_ENABLED=true
```

### `ENV_RELOAD_INTERVAL`

检查 `.env` 文件变化的间隔，单位秒。

```env
ENV_RELOAD_INTERVAL=3
```

---

## 2. 自动热重载

当 `.env` 文件被保存后，bridge 会在几秒内自动检测到变化并重载。

日志示例：

```text
[ConfigReloader] hot reloaded fields: keywords, allowed_groups
```

---

## 3. 手动热重载

管理员可以在 QQ 中发送：

```text
/reloadenv
```

成功时返回：

```text
✅ .env 已重载

配置文件：.env
变化字段：
- keywords
- allowed_groups
```

---

## 4. 哪些配置可以立即生效

通常可以立即生效：

```text
ADMINS
ALLOWED_USERS
ALLOWED_GROUPS
BLOCKED_USERS
REQUIRE_MENTION
KEYWORDS
PRIVATE_CHAT_ENABLED
GROUP_CHAT_ENABLED
MAX_REPLY_LENGTH
SEND_INTERVAL_MS
REQUEST_TIMEOUT
REJECT_WHEN_BUSY
MEDIA_ENABLED
MEDIA_DIR
ARTIFACT_DIR
MAX_UPLOAD_SIZE_MB
MAX_ARTIFACT_SIZE_MB
ALLOWED_*_EXTENSIONS
ALLOWED_PROFILES
DEFAULT_PROFILE_MODEL
HERMES_CONVERSATION_PREFIX
```

---

## 5. 哪些配置需要重启或重新连接

下面配置虽然会被读取，但已经建立的连接或已经启动的进程不会自动改变：

```text
ONEBOT_WS_URL
ONEBOT_ACCESS_TOKEN
HERMES_CMD
HERMES_HOST
HERMES_PORT
HERMES_BASE_URL
HERMES_API_KEY
MANAGE_HERMES_PROCESS
```

如果修改了 Hermes 相关配置，可以执行：

```text
/profile restart
```

如果修改了 OneBot WebSocket 地址或 token，建议重启 bridge。

---

## 6. DEFAULT_PROFILE 的特殊说明

修改：

```env
DEFAULT_PROFILE=...
```

不会自动切换当前 profile。

你需要手动执行：

```text
/profile use <name>
```

例如：

```text
/profile use default
/profile use coder
```

---

## 7. 热重载的实现原则

项目中的所有模块共享同一个 `Config` 对象。

热重载时：

```text
1. 重新读取 .env
2. 生成新的 Config
3. 把新 Config 的字段原地写回旧 Config
4. 后续消息处理自动读取新值
```

这样避免了重建所有对象。
