# 图片/文件输入输出说明

## 1. 用户上传图片/文件

用户在 QQ 中发送图片或文件后，bridge 会尝试保存到：

```text
data/media/incoming/
```

然后在 prompt 中告诉 Hermes：

```text
本地路径：/absolute/path/data/media/incoming/xxx.png
```

这一步只是把文件交给 Hermes。  
Hermes 是否能读取、理解图片或解析文件，取决于当前 profile 的模型和工具能力。

## 2. Hermes 返回图片

Hermes 应该把图片保存到：

```text
data/artifacts/
```

然后回复：

```text
[[send_image:result.png]]
```

也可以是子目录：

```text
[[send_image:images/result.png]]
```

## 3. Hermes 返回文件

Hermes 应该把文件保存到：

```text
data/artifacts/
```

然后回复：

```text
[[send_file:report.pdf]]
```

## 4. 安全策略

bridge 会拒绝：

```text
[[send_file:/home/ozy/.hermes/.env]]
[[send_file:../../.env]]
[[send_file:id_rsa]]
```

原因：

```text
1. 文件不在 ARTIFACT_DIR
2. 发生路径穿越
3. 文件名疑似敏感
```

## 5. 推荐写进 SOUL.md 的规则

```text
你现在通过 QQ 与用户交流。

如果需要返回文件，请：
1. 把文件写入 ARTIFACT_DIR 目录；
2. 在最终回复中写 [[send_file:相对路径]]。

如果需要返回图片，请：
1. 把图片写入 ARTIFACT_DIR 目录；
2. 在最终回复中写 [[send_image:相对路径]]。

不要要求 bridge 发送 ARTIFACT_DIR 之外的文件。
```
