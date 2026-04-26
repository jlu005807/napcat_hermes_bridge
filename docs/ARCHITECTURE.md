# 项目架构

## 1. 总体架构

```text
QQ 个人号
  ↓
NapCat / OneBot v11
  ↓ WebSocket
OneBotClient
  ↓
MessageRouter
  ↓
HermesClient
  ↓ HTTP
Hermes API Server /v1/responses
  ↓
当前 Hermes profile
```

如果 Hermes 回复中包含 artifact 指令：

```text
[[send_image:path]]
[[send_file:path]]
```

则会进入：

```text
ArtifactParser -> ArtifactSender -> OneBotClient -> QQ
```

如果用户上传图片/文件：

```text
OneBot 消息段 -> MediaManager -> data/media/incoming -> prompt 本地路径 -> Hermes
```

---

## 2. 模块职责

### `main.py`

程序入口。

负责：

```text
1. 加载配置
2. 加载状态
3. 初始化 HermesProfileManager
4. 初始化 OneBotClient
5. 初始化 HermesClient
6. 初始化 MessageRouter
7. 启动健康检查服务
8. 进入 OneBot 监听循环
```

---

### `bridge/config.py`

读取 `.env` 并生成 `Config` 对象。

所有配置都集中在这里。

---

### `bridge/state.py`

保存运行状态。

当前保存：

```text
1. current_profile
2. conversation_versions
```

状态文件：

```text
data/state.json
```

---

### `bridge/profile_manager.py`

管理 Hermes profile。

负责：

```text
1. 启动 Hermes gateway
2. 停止 Hermes gateway
3. 切换 Hermes profile
4. 生成 model 名称
5. 生成 conversation 名称
```

特殊逻辑：

```text
profile=default -> hermes gateway
profile=coder   -> hermes -p coder gateway
```

---

### `bridge/onebot_client.py`

连接 NapCat / OneBot WebSocket。

负责：

```text
1. 接收 QQ 消息事件
2. 调用 OneBot action API
3. 发送私聊文本
4. 发送群聊文本
5. 发送图片消息段
6. 上传群文件
7. 上传私聊文件
```

---

### `bridge/router.py`

消息路由核心。

负责：

```text
1. 判断私聊/群聊是否启用
2. 权限检查
3. 群聊触发判断
4. 命令处理
5. 调用 Hermes
6. 发送 Hermes 文本回复
7. 处理 artifact 指令
```

---

### `bridge/hermes_client.py`

Hermes API 客户端。

主要请求：

```text
POST /v1/responses
GET  /v1/models
```

其中 `/v1/models` 用于 `/ping` 检查，不会污染 conversation。

---

### `bridge/message_parser.py`

解析 OneBot 消息段。

支持：

```text
text
at
image
record
video
file
reply
forward
```

---

### `bridge/media_manager.py`

处理用户上传图片/文件。

负责：

```text
1. 从 OneBot 消息段中提取 image/file
2. 尝试通过 url 下载
3. 尝试通过 file:// 复制
4. 尝试调用 get_image / get_file
5. 保存到 data/media/incoming
6. 生成传给 Hermes 的媒体说明文本
```

---

### `bridge/artifact_parser.py`

解析 Hermes 回复中的 artifact 指令。

支持：

```text
[[send_image:path]]
[[send_file:path]]
```

---

### `bridge/artifact_sender.py`

执行 artifact 发送。

负责：

```text
1. 校验路径必须在 ARTIFACT_DIR 内
2. 校验扩展名
3. 校验文件大小
4. 禁止敏感文件名
5. 图片使用 OneBot image 消息段发送
6. 文件使用 upload_group_file / upload_private_file 上传
```

---

### `bridge/security.py`

安全工具模块。

负责：

```text
1. 防路径穿越
2. 防发送 ARTIFACT_DIR 之外的文件
3. 防敏感文件名
4. 校验扩展名
5. 校验文件大小
6. 清理文件名
```

---

### `bridge/formatter.py`

清理 Hermes 文本回复。

主要处理：

```text
Markdown 代码块
Markdown 链接
标题
粗体
多余空行
```

---

### `bridge/health_server.py`

健康检查服务。

访问：

```bash
curl http://127.0.0.1:8303/health
```

返回当前状态。

---

## 3. 文本消息流程

```text
用户 QQ 消息
  ↓
NapCat 上报 OneBot message event
  ↓
OneBotClient.listen()
  ↓
MessageRouter.handle()
  ↓
权限检查 / 触发检查 / 命令检查
  ↓
HermesClient.ask()
  ↓
Hermes /v1/responses
  ↓
Formatter.clean_reply()
  ↓
OneBotClient.send_reply()
```

---

## 4. 图片/文件上传流程

```text
用户发送图片/文件
  ↓
NapCat 上报 image/file 消息段
  ↓
MediaManager.collect_from_event()
  ↓
下载或复制到 data/media/incoming
  ↓
MediaManager.build_media_prompt()
  ↓
把本地路径放进 prompt
  ↓
Hermes 根据 profile 能力处理
```

---

## 5. Artifact 输出流程

```text
Hermes 回复：
[[send_image:result.png]]
[[send_file:report.pdf]]
  ↓
ArtifactParser.parse_artifact_directives()
  ↓
移除指令，保留普通文本
  ↓
ArtifactSender.send_directives()
  ↓
Security 校验
  ↓
OneBot 发送图片或上传文件
```

---

## 6. Profile 切换流程

```text
QQ: /profile use coder
  ↓
Router 判断是否管理员
  ↓
ProfileManager.switch("coder")
  ↓
停止当前 Hermes gateway
  ↓
启动 hermes -p coder gateway
  ↓
等待 /v1/models 就绪
  ↓
更新 data/state.json
```

切换回默认 agent：

```text
QQ: /profile use default
  ↓
启动 hermes gateway
```
