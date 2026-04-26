# 故障排查

## 1. `/ping` 显示 Hermes FAIL

示例：

```text
Bridge: ✅ OK
NapCat: ✅ OK
Hermes: ❌ FAIL
```

说明：

```text
QQ -> NapCat -> bridge
```

正常，但是：

```text
bridge -> Hermes
```

失败。

检查：

```text
1. Hermes gateway 是否启动
2. HERMES_BASE_URL 是否正确
3. HERMES_PORT 是否被占用
4. HERMES_API_KEY 是否匹配
5. 当前 profile 是否启动失败
```

手动测试：

```bash
curl http://127.0.0.1:8643/v1/models \
  -H "Authorization: Bearer change-me-local-dev"
```

---

## 2. `/ping` 显示 NapCat FAIL

说明 bridge 收到 QQ 消息，但主动调用 NapCat action 失败。

检查：

```text
1. ONEBOT_ACCESS_TOKEN 是否正确
2. NapCat 是否仍然登录 QQ
3. OneBot WebSocket 是否开启
4. token 是否和 NapCat 一致
```

---

## 3. 启动时报 `HERMES_API_KEY 未配置`

复制 `.env.example`：

```bash
cp .env.example .env
```

然后填写：

```env
HERMES_API_KEY=change-me-local-dev
```

---

## 4. Hermes gateway 启动超时

可能原因：

```text
1. HERMES_CMD 不正确
2. profile 不存在
3. 端口被占用
4. Hermes 配置错误
5. API key 或 API server 配置异常
```

检查端口：

```bash
lsof -i :8643
```

手动启动默认 agent：

```bash
hermes gateway
```

手动启动具名 profile：

```bash
hermes -p coder gateway
```

---

## 5. 群聊 @ 机器人没有反应

检查：

```text
1. GROUP_CHAT_ENABLED=true
2. REQUIRE_MENTION=true 时是否真的 @ 了机器人
3. BOT_QQ 是否正确
4. NapCat messagePostFormat 是否为 array
5. 群号是否被 ALLOWED_GROUPS 限制
6. 用户是否在 BLOCKED_USERS
```

---

## 6. 私聊没有反应

检查：

```text
1. PRIVATE_CHAT_ENABLED=true
2. 用户是否被 ALLOWED_USERS 限制
3. 用户是否在 BLOCKED_USERS
4. bridge 日志是否收到消息
```

---

## 7. `/profile use coder` 失败

检查：

```text
1. 发送者 QQ 是否在 ADMINS
2. coder 是否在 ALLOWED_PROFILES
3. Hermes profile coder 是否存在
4. 当前是否正在处理消息
5. Hermes 启动日志是否有报错
```

---

## 8. `[[send_image:path]]` 没有发图

检查：

```text
1. 图片是否在 ARTIFACT_DIR 内
2. path 是否相对 ARTIFACT_DIR
3. 扩展名是否在 ALLOWED_IMAGE_EXTENSIONS
4. 文件大小是否超过 MAX_ARTIFACT_SIZE_MB
5. OneBot 是否支持图片消息段发送
```

正确示例：

```text
data/artifacts/result.png
[[send_image:result.png]]
```

错误示例：

```text
[[send_image:/home/ozy/result.png]]
[[send_image:../../result.png]]
```

---

## 9. `[[send_file:path]]` 上传失败

检查：

```text
1. 文件是否在 ARTIFACT_DIR 内
2. 扩展名是否允许
3. 文件是否过大
4. NapCat 是否支持 upload_group_file / upload_private_file
5. 当前消息类型是群聊还是私聊
```

---

## 10. 用户上传文件后 Hermes 无法读取

bridge 只是保存文件并把本地路径传给 Hermes。

Hermes 是否能读取取决于：

```text
1. 当前 profile 是否有文件读取工具
2. Hermes 的工作目录和权限
3. 模型是否支持图片/多模态
4. 文件格式是否能被当前工具解析
```

---

## 11. 看到 `reasoning_content must be passed back`

这是某些 reasoning / thinking 模型和客户端上下文协议不兼容导致的。

临时处理：

```text
1. 关闭该模型的 thinking mode
2. 换普通非 thinking 模型
3. 换一个适配 Hermes 的 profile
```

这属于 Hermes profile 的模型配置问题，不是 bridge 的 OneBot 问题。

---

## 12. 看到 `Unsupported parameter: temperature`

说明某个模型或 provider 不支持 `temperature` 参数。

处理：

```text
1. 检查 Hermes profile 的 config.yaml
2. 删除 auxiliary/memory 相关 temperature
3. 换稳定的辅助模型
4. 更新 Hermes
```

---

## 13. QQ 风控建议

```text
1. REQUIRE_MENTION=true
2. SEND_INTERVAL_MS 不要太低
3. MAX_REPLY_LENGTH 不要太大
4. 先只接一个测试群
5. 不要频繁发送大文件
```


## 14. 修改 `.env` 后没有生效

先确认：

```env
ENV_RELOAD_ENABLED=true
```

也可以手动执行：

```text
/reloadenv
```

如果修改的是下面配置，可能需要重启连接或重启 Hermes profile：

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

Hermes 相关配置可以尝试：

```text
/profile restart
```

OneBot 连接地址或 token 修改后，建议重启 bridge。
