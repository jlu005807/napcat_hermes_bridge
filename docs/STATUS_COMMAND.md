# `/status` 状态命令说明

`/status` 用于查看当前系统的精简运行状态。

新版 `/status` 不再返回完整环境配置，只保留最常用的排查信息。

## 返回示例

```text
📊 当前状态

系统状态：✅ 正常

Hermes：
- profile：default
- model：hermes-agent
- conversation：qq-main-default-v0
- gateway_running：true

OneBot / NapCat：
- connected：true
- self_id：1789598645
```

## 字段说明

```text
系统状态          Hermes 与 OneBot 是否都正常
profile           当前 Hermes profile
model             当前 profile 下正在使用的 Model
conversation      当前 Hermes conversation
gateway_running   Hermes gateway 子进程是否运行
connected         OneBot WebSocket 是否连接
self_id           NapCat 当前登录 QQ
```

## 和 `/ping` 的区别

```text
/status  看当前系统状态摘要
/ping    做 Bridge / NapCat / Hermes 分层连通检查
```

建议排查顺序：

```text
1. /status
2. /ping
3. /model
4. /profile
```
