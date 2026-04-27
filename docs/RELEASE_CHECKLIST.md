# 发布检查清单

发布 zip 前建议逐项检查。

## 1. 基础检查

```text
[ ] Python 文件语法检查通过
[ ] README.md 中下载/启动步骤仍然正确
[ ] .env.example 包含所有必要配置
[ ] .gitignore 没有误忽略关键源码
[ ] zip 中没有 .env
[ ] zip 中没有 __pycache__
[ ] zip 中没有 data/state.json
[ ] zip 中没有用户上传文件
```

## 2. 功能回归

```text
[ ] /ping 返回分层连通状态
[ ] /status 返回当前状态
[ ] /profile list 正常
[ ] /profile use default 正常
[ ] /profile use coder 正常
[ ] /reloadenv 正常
[ ] 普通文本聊天正常
[ ] 图片/文件上传路径能传给 Hermes
[ ] [[send_image:path]] 正常
[ ] [[send_file:path]] 正常
```

## 3. 安全回归

```text
[ ] [[send_file:../../.env]] 被拒绝
[ ] [[send_file:/home/user/.hermes/.env]] 被拒绝
[ ] 未在 ADMINS 的用户不能 /profile use
[ ] 群聊未 @ 且无关键词时不会触发
```

## 4. 稳定性回归

```text
[ ] NapCat 断线后 bridge 能进入重连
[ ] 重连后健康检查端口没有被占用
[ ] Hermes 启动失败时不会残留子进程
```


## 5. Model 与 Status 回归

```text
[ ] /model 可显示当前 Model 和可用选项
[ ] /model <模型名> 可由管理员切换
[ ] 非管理员发送 /model 会被当作普通对话
[ ] /status 只返回精简状态
[ ] /status 显示 profile、model、conversation
```
