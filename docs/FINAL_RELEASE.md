# 最终发布说明

版本：0.5.4-final-polish

## 1. 推荐部署方式

当前项目推荐部署在同一个 WSL 环境中：

```text
WSL：NapCat
WSL：Hermes
WSL：napcat_hermes_bridge
```

这样路径和网络最简单：

```env
ONEBOT_WS_URL=ws://127.0.0.1:3001
HERMES_BASE_URL=http://127.0.0.1:8643/v1
```

---

## 2. 核心命令

```text
/ping                  分层连通性检查
/status                精简运行状态
/profile               查看当前 profile
/profile list          查看可用 profile
/profile use <name>    切换 profile，仅管理员
/profile restart       重启当前 profile，仅管理员
/model                 查看当前 Model
/model <model>         切换当前 profile 的 Model，仅管理员
/reloadenv             手动重载 .env，仅管理员
/new                   新建 conversation，仅管理员
```

---

## 3. 管理命令权限

以下命令只允许管理员执行：

```text
/profile
/model
/new
/reloadenv
```

非管理员发送这些命令时，不会得到“无权限”提示，而是会被当成普通聊天内容交给 Hermes。

---

## 4. Profile 与 Model

```text
/profile use senpai
```

切换整个 Hermes profile。

```text
/model zai:glm-5
```

在当前 profile 内切换请求 Hermes 的 Model 字段。

支持：

```text
/model claude-sonnet-4
/model zai:glm-5
/model custom:qwen-2.5
/model custom
/model custom:local:qwen-2.5
```

---

## 5. Gateway 生命周期

Hermes gateway 和 OneBot WebSocket 生命周期已经解耦：

```text
OneBot 断线 -> 只重连 OneBot
Hermes gateway -> 保持运行
```

只有这些情况会重启 Hermes gateway：

```text
1. bridge 启动
2. bridge 退出
3. /profile use <name>
4. /profile restart
```

切换 profile 时使用：

```bash
hermes gateway stop
hermes -p <profile> gateway run --replace
```

---

## 6. /status 返回内容

`/status` 只返回精简状态：

```text
系统状态
当前 profile
当前 model
当前 conversation
Hermes gateway 是否运行
OneBot 是否连接
NapCat self_id
```

如果要看分层连通性，用：

```text
/ping
```

---

## 7. Artifact 安全边界

Hermes 可以通过下面指令返回文件：

```text
[[send_image:path]]
[[send_file:path]]
```

但只能发送 `ARTIFACT_DIR` 下的文件，默认：

```text
data/artifacts/
```

拒绝：

```text
[[send_file:../../.env]]
[[send_file:/home/user/.hermes/.env]]
```

---

## 8. 最终检查结果

本版本打包前已检查：

```text
Python AST 语法检查
py_compile 编译检查
关键生命周期逻辑
gateway stop/run --replace 逻辑
/model 命令逻辑
/status 精简状态逻辑
非管理员命令转普通对话逻辑
打包内容安全
```

打包不包含：

```text
.env
__pycache__
*.pyc
logs
运行数据
用户上传文件
```
