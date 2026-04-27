# 最终检查记录

版本：0.4.6-final-check

## 检查内容

```text
1. Python AST 语法解析
2. py_compile 编译检查
3. main.py 生命周期逻辑
4. profile_manager.py gateway stop/run --replace 逻辑
5. OneBot pending/task 清理逻辑
6. artifact 安全边界
7. zip 打包内容
```

## 结论

当前版本未发现阻塞性语法错误。

核心生命周期设计：

```text
Hermes gateway：全局生命周期
OneBot WebSocket：可断线重连生命周期
```

切换 profile 时：

```text
1. 先调用 hermes gateway stop 或 hermes -p <profile> gateway stop
2. 再调用 hermes gateway run --replace 或 hermes -p <profile> gateway run --replace
3. 等待 /v1/models 返回 200
```

## 本轮维护修正

```text
1. gateway 启动后增加 0.5 秒缓冲；
2. wait_ready 中检查 gateway 子进程是否提前退出；
3. 清理 main.py 未使用参数；
4. 更新版本和变更记录。
```

## 本地最终回归建议

```text
1. python main.py
2. /ping
3. /status
4. /profile use senpai
5. /profile use default
6. 停止 NapCat，确认 Hermes gateway 不重启
7. Ctrl+C，确认 Hermes gateway 被 stop
```
