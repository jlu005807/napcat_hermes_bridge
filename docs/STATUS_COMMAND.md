# `/status` 状态命令说明

`/status` 用于查看当前 bridge 的完整运行状态，方便排查 profile、model、Hermes gateway、OneBot 连接和配置问题。

## 1. 返回内容

新版 `/status` 会按模块展示：

```text
Hermes
OneBot / NapCat
会话与权限
触发规则
运行配置
媒体 / Artifact
.env 热重载
```

## 2. Hermes 状态

示例：

```text
Hermes：
- profile：senpai
- model：zai:glm-5
- conversation：qq-main-senpai-v0
- gateway_managed：true
- gateway_running：true
- hermes_base_url：http://127.0.0.1:8643/v1
- model_switch_enabled：true
- configured_models：claude-sonnet-4, zai:glm-5, custom:qwen-2.5
```

重点看：

```text
profile             当前 Hermes profile
model               当前 profile 下正在使用的 model
conversation        当前会话名
gateway_running     Hermes gateway 子进程是否仍在运行
configured_models   当前 profile 在 .env 中配置的可用模型
```

## 3. OneBot / NapCat 状态

示例：

```text
OneBot / NapCat：
- ws_url：ws://127.0.0.1:3001
- ws_connected：true
- session_open：true
- self_id：1789598645
- pending_actions：0
- running_handler_tasks：0
```

重点看：

```text
ws_connected            WebSocket 是否连接
self_id                 NapCat 当前登录 QQ
pending_actions         正在等待 OneBot action 响应的请求数
running_handler_tasks   正在处理中的 QQ 消息任务数
```

## 4. 权限与触发状态

如果 `admins_count=0`，说明没有管理员，管理命令无法执行。

```text
allowed_users：未限制 / 开启
allowed_groups：未限制 / 开启
```

如果白名单开启但你没在名单里，对应私聊或群聊会被忽略。

## 5. 媒体与 Artifact 状态

`[[send_file:path]]` 和 `[[send_image:path]]` 只能发送 `artifact_dir` 内的文件。

## 6. 和 `/ping` 的区别

```text
/ping    看链路是否连通
/status  看当前配置和运行状态
```

建议排查顺序：

```text
1. /ping
2. /status
3. /model
4. /profile
```
