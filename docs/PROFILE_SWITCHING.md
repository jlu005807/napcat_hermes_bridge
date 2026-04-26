# Hermes Profile 切换说明

## 1. 两种 agent 类型

本项目区分两类 Hermes agent：

```text
default agent
具名 profile
```

---

## 2. default agent

Hermes 默认 agent 指的是不加 `-p` 参数时使用的配置。

启动命令：

```bash
hermes gateway
```

默认 agent 通常对应：

```text
~/.hermes/config.yaml
~/.hermes/.env
~/.hermes/SOUL.md
~/.hermes/skills/
~/.hermes/memories/
```

在 bridge 中用：

```env
DEFAULT_PROFILE=default
```

表示默认连接它。

---

## 3. 具名 profile

具名 profile 使用：

```bash
hermes -p coder gateway
```

对应目录通常是：

```text
~/.hermes/profiles/coder/
```

里面有自己的：

```text
config.yaml
.env
SOUL.md
skills/
memories/
sessions/
```

---

## 4. 为什么 default 不能写成 `hermes -p default gateway`

因为 Hermes 默认 agent 并不是一个名为 `default` 的 profile 目录。

本项目把 `default` 作为约定名称：

```text
/profile use default
```

实际执行：

```bash
hermes gateway
```

而不是：

```bash
hermes -p default gateway
```

---

## 5. 切换命令

查看当前 profile：

```text
/profile
```

查看可用 profile：

```text
/profile list
```

切换到 coder：

```text
/profile use coder
```

切换回默认 agent：

```text
/profile use default
```

重启当前 profile：

```text
/profile restart
```

---

## 6. 谁可以切换 profile

只有 `.env` 中的管理员可以切换：

```env
ADMINS=123456789
```

普通用户执行：

```text
/profile use coder
```

会被拒绝。

---

## 7. 配置 profile 白名单

```env
ALLOWED_PROFILES=default,qqbot,coder,study,research
```

只能切换到白名单中的 profile。

如果发送：

```text
/profile use unknown
```

bridge 会拒绝。

---

## 8. conversation 如何隔离

每个 profile 有自己的 conversation 名称：

```text
qq-main-default-v0
qq-main-coder-v0
qq-main-study-v0
```

执行：

```text
/new
```

会为当前 profile 开启新会话：

```text
qq-main-coder-v1
```

---

## 9. model 名称

对于默认 agent，bridge 使用：

```env
DEFAULT_PROFILE_MODEL=hermes-agent
```

对于具名 profile，默认使用 profile 名作为 model：

```text
profile=coder -> model=coder
```

注意：  
真实底层大模型由当前 profile 的 `config.yaml` 决定。  
这里的 `model` 字段主要用于和 Hermes API Server 的模型 ID 对齐。

---

## 10. 切换失败常见原因

```text
1. profile 不在 ALLOWED_PROFILES
2. profile 目录不存在
3. Hermes 启动失败
4. HERMES_PORT 被占用
5. HERMES_API_KEY 不匹配
6. 当前正在处理消息，暂时不能切换
```

建议用：

```text
/status
/ping
```

辅助排查。
