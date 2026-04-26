# NapCat / OneBot 配置说明

本项目通过 OneBot v11 WebSocket 与 NapCat 通信。

---

## 1. 推荐连接方式

推荐使用：

```text
OneBot v11 正向 WebSocket
```

NapCat 作为 WebSocket Server，bridge 作为 WebSocket Client。

---

## 2. 推荐配置

```text
Host: 127.0.0.1
Port: 3001
messagePostFormat: array
Token: 可选
```

对应 `.env`：

```env
ONEBOT_WS_URL=ws://127.0.0.1:3001
ONEBOT_ACCESS_TOKEN=
```

如果 NapCat 设置了 token：

```text
Token: abc123
```

则 `.env`：

```env
ONEBOT_ACCESS_TOKEN=abc123
```

---

## 3. 为什么必须推荐 `messagePostFormat=array`

群聊中判断是否 @ 机器人，需要读取 OneBot 消息段：

```json
[
  {
    "type": "at",
    "data": {
      "qq": "机器人QQ"
    }
  },
  {
    "type": "text",
    "data": {
      "text": "你好"
    }
  }
]
```

如果不是 array，消息可能变成字符串，bridge 就很难准确判断 @。

---

## 4. 如何确认 NapCat 正常

启动 bridge 后发送：

```text
/ping
```

如果看到：

```text
NapCat: ✅ OK - OneBot action 可用
```

说明：

```text
bridge -> NapCat action API
```

正常。

如果看到：

```text
NapCat: ❌ FAIL
```

检查：

```text
1. NapCat 是否登录 QQ
2. OneBot WebSocket 是否开启
3. ONEBOT_WS_URL 是否正确
4. ONEBOT_ACCESS_TOKEN 是否一致
5. messagePostFormat 是否为 array
```

---

## 5. 常见端口

项目默认：

```env
ONEBOT_WS_URL=ws://127.0.0.1:3001
```

但 NapCat 里你可以用其他端口，例如：

```env
ONEBOT_WS_URL=ws://127.0.0.1:64003
```

只要和 NapCat 配置一致即可。

---

## 6. 群聊没有响应怎么办

优先检查：

```text
1. GROUP_CHAT_ENABLED=true
2. 群号是否被 ALLOWED_GROUPS 限制
3. REQUIRE_MENTION=true 时，是否 @ 机器人或带关键词
4. BOT_QQ 是否正确
5. messagePostFormat 是否为 array
```

如果 `BOT_QQ` 留空，bridge 会尝试调用 `get_login_info` 获取机器人 QQ 号。  
如果获取失败，群聊 @ 判断可能不准确。

---

## 7. 文件上传相关

文件上传依赖 NapCat 对相关 OneBot 扩展 API 的支持：

```text
upload_group_file
upload_private_file
get_file
download_file
get_image
```

不同 NapCat 版本字段可能略有差异。  
当前 bridge 已做多种兼容，但如果某些版本文件下载失败，需要根据 NapCat 实际事件字段微调 `media_manager.py`。
