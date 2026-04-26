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


## 6. 完整示例

### 示例 A：用户上传图片，Hermes 分析

用户在 QQ 中发送一张图片，并附加文字：

```text
帮我看看这张图
```

bridge 会保存图片，例如：

```text
data/media/incoming/20260426_201233_image.jpg
```

然后传给 Hermes 的 prompt 中包含：

```text
用户上传了以下图片/文件，bridge 已保存到本地：
1. 类型：image
   原始文件名：image.jpg
   本地路径：/absolute/path/data/media/incoming/20260426_201233_image.jpg
```

如果当前 profile 有视觉或文件读取能力，Hermes 可以继续处理。

---

### 示例 B：Hermes 返回图片

Hermes 生成图片：

```text
data/artifacts/result.png
```

回复中包含：

```text
这是生成结果：
[[send_image:result.png]]
```

bridge 会：

```text
1. 发送文本：这是生成结果：
2. 发送图片：data/artifacts/result.png
3. 返回发送结果提示
```

---

### 示例 C：Hermes 返回文件

Hermes 生成报告：

```text
data/artifacts/report.pdf
```

回复：

```text
报告已生成：
[[send_file:report.pdf]]
```

群聊中会上传群文件。  
私聊中会上传私聊文件。

---

## 7. 推荐给 Hermes 的提示词

建议写入对应 profile 的 `SOUL.md`：

```text
你通过 QQ 与用户交流。

当用户上传图片或文件时，bridge 会把文件保存到本地，并在 prompt 中提供路径。
如果你具备读取文件或视觉能力，可以基于这些路径进行分析。

如果你需要返回图片：
1. 先把图片保存到 ARTIFACT_DIR 目录；
2. 然后在最终回复中写 [[send_image:相对路径]]。

如果你需要返回文件：
1. 先把文件保存到 ARTIFACT_DIR 目录；
2. 然后在最终回复中写 [[send_file:相对路径]]。

不要尝试发送 ARTIFACT_DIR 之外的文件。
不要发送 .env、auth.json、token、key、pem 等敏感文件。
```

---

## 8. 路径写法

推荐：

```text
[[send_file:report.pdf]]
[[send_file:reports/report.pdf]]
[[send_image:result.png]]
[[send_image:images/result.png]]
```

不推荐：

```text
[[send_file:/absolute/path/report.pdf]]
[[send_file:../../report.pdf]]
```

即使使用绝对路径，也必须位于 `ARTIFACT_DIR` 内，否则会被拒绝。
