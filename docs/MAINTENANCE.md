# 维护说明

这份文档用于后续维护项目时快速检查。

---

## 1. 修改代码前

建议先阅读：

```text
docs/ARCHITECTURE.md
docs/CODE_STYLE.md
docs/SECURITY.md
```

确认你要改的是哪一层：

```text
OneBot 通信       -> bridge/onebot_client.py
消息触发和命令    -> bridge/router.py
Hermes 调用       -> bridge/hermes_client.py
Profile 管理      -> bridge/profile_manager.py
媒体输入          -> bridge/media_manager.py
Artifact 输出     -> bridge/artifact_sender.py
安全校验          -> bridge/security.py
配置和热重载      -> bridge/config.py / bridge/config_reloader.py
```

---

## 2. 修改后检查

推荐执行：

```bash
python -m compileall .
```

如果安装了开发工具：

```bash
ruff check .
black --check .
```

---

## 3. 打包前清理

不要把这些内容打进 zip：

```text
__pycache__/
*.pyc
.env
data/state.json
data/media/*
data/artifacts/*
logs/*
```

本项目 `.gitignore` 已经忽略这些内容。  
打包前可以手动检查：

```bash
find . -name "__pycache__"
find . -name "*.pyc"
```

---

## 4. 运行稳定性检查

启动后建议依次测试：

```text
/ping
/status
/profile
/profile list
/reloadenv
```

然后测试：

```text
普通私聊
群聊 @ 触发
关键词触发
上传图片
上传文件
[[send_image:path]]
[[send_file:path]]
```

---

## 5. 断线重连检查

可以临时关闭 NapCat WebSocket，再重新开启。  
bridge 应该自动进入重连循环。

注意观察：

```text
1. Hermes 子进程是否被清理
2. 健康检查端口是否释放
3. 重连后 /ping 是否恢复正常
```

---

## 6. 安全检查

重点确认：

```text
1. .env 不在 Git 中
2. artifact 只能发送 ARTIFACT_DIR 下的文件
3. 敏感文件名会被拒绝
4. 管理员命令只允许 ADMINS 执行
5. 群聊默认 REQUIRE_MENTION=true
```

---

## 7. 常见非功能性优化方向

这些优化不会改变用户侧能力：

```text
1. 增加更多日志上下文
2. 整理注释和类型标注
3. 拆分过长函数
4. 补充文档示例
5. 增加测试用例
6. 优化异常信息
```


## 8. 本轮稳定性修复记录

0.4.2 主要修复：

```text
1. Ctrl+C / SIGTERM 可立即退出
2. profile 切换失败自动回滚
3. Hermes ready 检查严格区分 200 和 401/403
4. OneBot pending future 不再泄露
5. OneBot handler task 可统一取消
6. 媒体下载改为流式下载
7. 下载失败或校验失败会删除临时文件
8. 上传文件名加入短 UUID 防覆盖
9. 命令消息优先处理，避免无意义保存媒体
10. .gitignore 正确保留嵌套 .gitkeep
```


## 9. Hermes 与 OneBot 生命周期边界

维护时必须保持下面的边界：

```text
Hermes gateway 是全局资源
OneBot WebSocket 是可重连资源
```

不要在 OneBot 断线重连时停止 Hermes gateway。

正确：

```text
OneBot 断开 -> 关闭 OneBotClient -> 5 秒后重连 OneBot
```

错误：

```text
OneBot 断开 -> 停止 Hermes -> 重新启动 Hermes
```

否则会导致用户看到项目反复重置、gateway 反复启动。


## 10. OneBot 重连延迟规则

OneBot 连接断开后必须延迟重连。

需要同时覆盖：

```text
1. 异常断开
2. 正常关闭
```

正确行为：

```text
OneBot 断开 -> 关闭 OneBotClient -> 等待 5 秒 -> 重连 OneBot
```

错误行为：

```text
OneBot 正常关闭 -> 立即 while 循环 -> 快速重连刷屏
```

Hermes gateway 不应该因为 OneBot 断开而重启。
