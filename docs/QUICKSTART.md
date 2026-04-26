# 快速启动

这份文档只关注“最快跑通”。

目标链路：

```text
QQ -> NapCat / OneBot -> napcat_hermes_bridge -> Hermes -> QQ
```

---

## 1. 准备环境

建议：

```text
Python 3.10+
NapCat 已登录 QQ
Hermes 已安装并能正常启动
```

检查 Python：

```bash
python --version
```

检查 Hermes：

```bash
hermes --version
```

---

## 2. 安装依赖

进入项目目录：

```bash
cd napcat_hermes_bridge
```

安装依赖：

```bash
pip install -r requirements.txt
```

推荐使用虚拟环境：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows PowerShell：

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## 3. 配置 `.env`

复制示例配置：

```bash
cp .env.example .env
```

编辑：

```bash
nano .env
```

最小需要关注这些配置：

```env
ONEBOT_WS_URL=ws://127.0.0.1:3001
ONEBOT_ACCESS_TOKEN=

HERMES_CMD=hermes
HERMES_HOST=127.0.0.1
HERMES_PORT=8643
HERMES_BASE_URL=http://127.0.0.1:8643/v1
HERMES_API_KEY=change-me-local-dev

DEFAULT_PROFILE=default
ALLOWED_PROFILES=default,qqbot,coder,study,research
DEFAULT_PROFILE_MODEL=hermes-agent

BOT_QQ=你的机器人QQ号
ADMINS=你的QQ号
```

说明：

```text
DEFAULT_PROFILE=default
```

表示默认连接 Hermes 默认 agent，启动命令是：

```bash
hermes gateway
```

不是：

```bash
hermes -p default gateway
```

---

## 4. 配置 NapCat

NapCat 中开启 OneBot v11 正向 WebSocket。

推荐：

```text
Host: 127.0.0.1
Port: 3001
messagePostFormat: array
token: 和 ONEBOT_ACCESS_TOKEN 保持一致；没有就留空
```

`messagePostFormat=array` 很重要，否则 bridge 很难准确判断群聊中是否 @ 机器人。

---

## 5. 启动 bridge

```bash
python main.py
```

正常日志类似：

```text
[HermesProfile] starting profile: default
[HermesProfile] command: hermes gateway
[HermesProfile] profile ready: default
[Health] http://127.0.0.1:8303/health
[OneBot] connected: ws://127.0.0.1:3001
```

---

## 6. 测试连通

在 QQ 私聊或群聊中发送：

```text
/ping
```

完全连通时应看到：

```text
✅ 完全连通

Bridge: ✅ OK - 已收到 QQ 消息
NapCat: ✅ OK - OneBot action 可用，登录 QQ：...
Hermes: ✅ OK - profile=default，conversation=qq-main-default-v0
```

如果 Hermes 不通，会看到：

```text
⚠️ 部分连通

Bridge: ✅ OK - 已收到 QQ 消息
NapCat: ✅ OK - OneBot action 可用
Hermes: ❌ FAIL - ...
```

---

## 7. 测试普通聊天

私聊：

```text
你好
```

群聊默认需要 @ 或关键词：

```text
@机器人 你好
```

或者：

```text
小助手 你好
```

---

## 8. 测试 profile 切换

查看当前 profile：

```text
/profile
```

查看可用 profile：

```text
/profile list
```

切换：

```text
/profile use coder
```

切回默认 agent：

```text
/profile use default
```

---

## 9. 测试文件输出

把测试文件放入：

```text
data/artifacts/test.txt
```

然后让 Hermes 回复：

```text
[[send_file:test.txt]]
```

bridge 会尝试上传文件到当前 QQ 会话。

---

## 10. 测试图片输出

把测试图片放入：

```text
data/artifacts/test.png
```

然后让 Hermes 回复：

```text
[[send_image:test.png]]
```

bridge 会通过 OneBot 图片消息段发送图片。

---

## 11. 下一步阅读

跑通后建议继续看：

```text
docs/CONFIGURATION.md
docs/PROFILE_SWITCHING.md
docs/MEDIA_AND_ARTIFACTS.md
docs/SECURITY.md
docs/TROUBLESHOOTING.md
```
