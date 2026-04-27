# Hermes Gateway CLI 说明

## 1. 为什么不能只 terminate subprocess

Hermes gateway CLI 会维护自己的 gateway PID。

如果只在 Python 中执行：

```text
process.terminate()
```

有时 Hermes 内部仍然认为 gateway 正在运行。

切换 profile 时就可能出现：

```text
Gateway already running (PID xxx).
Use 'hermes gateway restart' to replace it,
or 'hermes gateway stop' to kill it first.
Or use 'hermes gateway run --replace' to auto-replace.
```

## 2. 当前项目的修复方式

启动 gateway 时使用：

```bash
hermes gateway run --replace
```

具名 profile：

```bash
hermes -p senpai gateway run --replace
```

停止 gateway 时使用：

```bash
hermes gateway stop
```

具名 profile：

```bash
hermes -p senpai gateway stop
```

## 3. 切换 profile 的流程

例如从 default 切换到 senpai：

```text
1. hermes gateway stop
2. hermes -p senpai gateway run --replace
3. 等待 /v1/models ready
4. 更新 current_profile=senpai
```

如果 senpai 启动失败：

```text
1. hermes -p senpai gateway stop
2. hermes gateway run --replace
3. 回滚到 default
```

## 4. 预期日志

切换到 senpai 时应该看到：

```text
[HermesProfile] stop command: hermes gateway stop
[HermesProfile] command: hermes -p senpai gateway run --replace
[HermesProfile] profile ready: senpai
```

不应该再看到：

```text
Gateway already running (PID xxx)
```
