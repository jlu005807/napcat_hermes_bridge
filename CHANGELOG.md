# Changelog

## 0.5.4-final-polish

最终整理版本。

主要能力：

```text
1. NapCat / OneBot v11 接入 Hermes
2. 支持 profile 切换
3. 支持 /model 模型切换
4. 支持 /status 精简状态
5. 支持 /ping 分层连通检查
6. 支持图片/文件输入输出
7. OneBot 断线不会重启 Hermes gateway
8. profile 切换使用 gateway stop + gateway run --replace
```

## 0.5.x

- 增加 `/model`。
- 支持 Hermes 风格 Model 语法。
- 精简 `/status` 返回。
- 管理命令只允许管理员执行，非管理员发送时按普通对话处理。

## 0.4.x

- 修复 Hermes gateway 生命周期问题。
- 修复 profile 切换时 `Gateway already running` 问题。
- 增加 gateway stop / run --replace。
- 增加 .env 热重载。

## 0.3.x

- 增加图片/文件上传处理。
- 增加 `[[send_image:path]]` 和 `[[send_file:path]]`。
- 增加 artifact 安全边界。

## 0.2.x

- 增加 Hermes default agent 与具名 profile 切换。

## 0.1.x

- 初始版本，完成 QQ 文本消息到 Hermes 的桥接。
