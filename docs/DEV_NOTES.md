# 开发说明

## 1. 为什么不直接读取 Hermes config.yaml？

因为 Hermes 的 profile 已经天然隔离了配置：

```text
~/.hermes/profiles/<profile>/config.yaml
~/.hermes/profiles/<profile>/SOUL.md
~/.hermes/profiles/<profile>/skills/
```

bridge 不应该重复实现 Hermes 的配置系统，只需要切换 profile 并调用 API。

## 2. 为什么默认只有一个 conversation？

这是第一版的简化设计，便于跑通闭环：

```text
QQ -> NapCat -> bridge -> Hermes -> QQ
```

后续可以在 `HermesProfileManager.get_conversation_name()` 或 `Router._build_prompt()` 里加入 group_id/user_id，实现：

```text
qq-main-<profile>-group-<group_id>
qq-main-<profile>-user-<user_id>
```

## 3. 为什么切换 profile 要重启 Hermes？

因为每个 profile 对应不同 Hermes Home、配置、SOUL.md、skills、memories。
如果不同时启动多个 gateway，那么最简单可靠的做法就是固定端口、重启进程。


## 4. default profile 约定

Hermes 默认 agent 不需要 `-p` 参数：

```bash
hermes gateway
```

因此本项目把 `default` 作为特殊 profile 名：

```env
DEFAULT_PROFILE=default
```

当 current_profile 是 `default`、`default-agent` 或 `default_agent` 时，启动命令是：

```bash
hermes gateway
```

当 current_profile 是 `coder` 时，启动命令才是：

```bash
hermes -p coder gateway
```

默认 agent 的请求模型名由 `.env` 中的 `DEFAULT_PROFILE_MODEL` 控制，默认值是：

```env
DEFAULT_PROFILE_MODEL=hermes-agent
```


## 5. 图片/文件能力

输入方向：

```text
QQ 图片/文件 -> MediaManager -> data/media/incoming -> prompt 本地路径 -> Hermes
```

输出方向：

```text
Hermes 回复 [[send_image:path]] / [[send_file:path]]
-> ArtifactParser
-> ArtifactSender
-> 路径安全校验
-> OneBot 发送图片或上传文件
```

安全边界：

```text
用户上传目录：MEDIA_DIR/incoming
允许发送目录：ARTIFACT_DIR
```

Hermes 只能要求发送 ARTIFACT_DIR 下的文件，不能发送系统任意路径。
