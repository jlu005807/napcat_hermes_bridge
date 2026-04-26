# 代码风格说明

本项目以“易读、方便学习、方便修改”为目标。

---

## 1. Python 版本

推荐：

```text
Python 3.10+
```

---

## 2. 格式化工具

项目提供 `pyproject.toml`，推荐使用：

```bash
black .
ruff check .
```

安装：

```bash
pip install black ruff
```

---

## 3. 代码组织原则

每个模块职责尽量单一：

```text
config.py            配置读取
config_reloader.py   .env 热重载
onebot_client.py     OneBot WebSocket 和 action API
router.py            消息触发、命令、主流程
hermes_client.py     Hermes API 请求
profile_manager.py   Hermes profile 启停切换
media_manager.py     用户上传图片/文件
artifact_sender.py   Hermes 输出图片/文件
security.py          路径和文件安全校验
```

---

## 4. 注释风格

本项目使用中文注释，重点解释：

```text
1. 为什么这样设计
2. 安全边界在哪里
3. 哪些配置热重载后立即生效
4. 哪些行为依赖 NapCat / Hermes
```

不追求每一行都注释，而是注释关键逻辑。

---

## 5. 异常处理原则

和外部系统交互时不要让异常直接终止整个 bridge。

外部系统包括：

```text
NapCat
Hermes
文件系统
网络下载
```

用户可见错误尽量给出可排查信息，例如：

```text
Hermes API Key 可能不匹配
当前 profile 不在 ALLOWED_PROFILES
文件不在 ARTIFACT_DIR 内
```

---

## 6. 安全原则

任何由 Hermes 输出触发的文件发送都必须经过安全校验。

永远不要直接相信：

```text
[[send_file:path]]
[[send_image:path]]
```

必须检查：

```text
1. 是否位于 ARTIFACT_DIR
2. 是否路径穿越
3. 是否敏感文件名
4. 扩展名是否允许
5. 大小是否超限
```
