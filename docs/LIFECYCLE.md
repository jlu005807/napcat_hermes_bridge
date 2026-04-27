# 生命周期说明

本项目的关键设计是：Hermes gateway 和 OneBot WebSocket 使用不同生命周期。

---

## 1. 为什么之前会反复重启 gateway

旧设计中：

```text
run_once()
  -> 启动 Hermes gateway
  -> 连接 OneBot
  -> OneBot 断开
  -> finally 停止 Hermes gateway
  -> main 重新 run_once()
  -> 再次启动 Hermes gateway
```

因此只要 NapCat WebSocket 有断线、心跳断开、重连，Hermes gateway 就会被停止再启动。

这会表现为：

```text
项目总是重置
Hermes gateway 反复启动
conversation/profile 状态看起来被刷新
```

---

## 2. 新设计

新设计中：

```text
run_bridge()
  -> 启动 Hermes gateway
  -> 启动 config reloader
  -> 启动 health server
  -> while running:
       连接 OneBot
       OneBot 断开后只关闭 OneBotClient
       等待 5 秒重新连接 OneBot
  -> 程序退出时才停止 Hermes gateway
```

所以：

```text
OneBot 断线重连 ≠ Hermes gateway 重启
```

---

## 3. Hermes gateway 什么时候会重启

只有这些情况会影响 Hermes gateway：

```text
1. bridge 启动
2. bridge 退出
3. /profile use <name>
4. /profile restart
```

---

## 4. OneBot 什么时候会重连

这些情况只会重连 OneBot，不影响 Hermes：

```text
1. NapCat 重启
2. WebSocket 断开
3. Windows / WSL 网络短暂波动
4. OneBot 连接被关闭
```

日志应该类似：

```text
[OneBot] disconnected or crashed: ...
[OneBot] reconnecting in 5 seconds; Hermes gateway will stay running...
```

而不应该看到 Hermes gateway 被停止重启。

---

## 5. WSL 场景建议

如果 NapCat 在 Windows，bridge 在 WSL，WSL 到 Windows 的网络偶尔断开比较常见。

因此必须保持：

```text
OneBot 重连不重启 Hermes
```

否则每次网络闪断都会导致 Hermes gateway 重启。


## 6. 正常关闭也会延迟重连

OneBot WebSocket 有两种断开方式：

```text
1. 异常断开：抛出异常
2. 正常关闭：listen() 正常返回
```

两种情况都需要等待 5 秒再重连。

否则如果 NapCat 处于不可用状态但连接被快速关闭，bridge 可能出现快速重连刷屏。

最终版已经统一处理：

```text
OneBot 异常断开 -> 等 5 秒 -> 重连 OneBot
OneBot 正常关闭 -> 等 5 秒 -> 重连 OneBot
```

两者都不会重启 Hermes gateway。
