# WSL 全部本地运行说明

本项目推荐在你的当前场景中使用这种部署方式：

```text
WSL：NapCat
WSL：napcat_hermes_bridge
WSL：Hermes
```

也就是全部运行在同一个 WSL Linux 环境内。

---

## 1. 网络配置

因为三个服务都在 WSL 内，所以全部可以使用本机地址：

```env
ONEBOT_WS_URL=ws://127.0.0.1:3001

HERMES_HOST=127.0.0.1
HERMES_PORT=8643
HERMES_BASE_URL=http://127.0.0.1:8643/v1

HEALTH_HOST=127.0.0.1
HEALTH_PORT=8303
```

NapCat 的 OneBot WebSocket 推荐：

```text
Host: 127.0.0.1
Port: 3001
messagePostFormat: array
```

不需要使用 Windows 主机 IP，也不需要路径转换。

---

## 2. QQ 身份配置

如果 NapCat 登录的机器人 QQ 是：

```text
1789598645
```

管理员 QQ 是：

```text
1289406660
```

则 `.env`：

```env
BOT_QQ=1789598645
ADMINS=1289406660
```

---

## 3. Artifact 文件发送

因为 NapCat 和 bridge 都在 WSL 内，NapCat 可以直接读取 Linux 路径。

Hermes 生成文件后放到：

```text
data/artifacts/
```

然后回复：

```text
[[send_file:test.txt]]
[[send_image:test.png]]
```

bridge 会把文件路径传给 NapCat 发送。

---

## 4. 用户上传图片/文件

用户在 QQ 上传图片或文件后，bridge 会保存到：

```text
data/media/incoming/
```

Hermes 会在 prompt 中看到本地 Linux 路径。

---

## 5. 测试顺序

建议：

```text
1. 启动 NapCat
2. 启动 bridge：python main.py
3. QQ 私聊 /ping
4. QQ 私聊 /status
5. 测试普通聊天
6. 测试 /profile use default
7. 测试 /reloadenv
8. 测试上传图片/文件
9. 测试 [[send_file:test.txt]]
10. 测试 [[send_image:test.png]]
```

---

## 6. 生命周期说明

当前最终版已经修复生命周期问题：

```text
OneBot 断线重连不会重启 Hermes gateway
```

Hermes gateway 只会在这些情况下重启：

```text
1. bridge 启动
2. bridge 退出
3. /profile use <name>
4. /profile restart
```

如果看到 OneBot 断开，日志应该类似：

```text
[OneBot] disconnected or crashed: ...
[OneBot] reconnecting in 5 seconds; Hermes gateway will stay running...
```

不应该反复出现：

```text
[HermesProfile] stopping profile: default
[HermesProfile] starting profile: default
```
