# `/model` 模型切换说明

## 1. 命令作用

`/model` 用于在不切换 Hermes profile 的情况下，切换当前会话请求 Hermes 时使用的 Model 字段。

它对应 Hermes 会话中的模型切换习惯：

```text
/model                              # 显示当前 Model 和可用选项
/model claude-sonnet-4              # 切换 Model，自动识别 Provider
/model zai:glm-5                    # 切换 Provider 和 Model
/model custom:qwen-2.5              # 使用自定义端点上的 Model
/model custom                       # 从自定义端点自动检测 Model
/model custom:local:qwen-2.5        # Provider=custom，Model=local:qwen-2.5
```

---

## 2. 和 `/profile` 的区别

```text
/profile use senpai
```

切换的是整个 Hermes profile，包括：

```text
config.yaml
SOUL.md
skills
memories
sessions
```

而：

```text
/model zai:glm-5
```

只切换当前 profile 下请求 Hermes `/v1/responses` 时使用的 `model` 字段。

---

## 3. 查看当前 Model

QQ 中发送：

```text
/model
```

返回示例：

```text
当前 profile：senpai
当前 Model：zai:glm-5

可切换 Model：
- claude-sonnet-4
- zai:glm-5
- custom:qwen-2.5
- custom
- custom:local:qwen-2.5
```

---

## 4. 切换 Model

管理员发送：

```text
/model claude-sonnet-4
```

或：

```text
/model zai:glm-5
```

或：

```text
/model custom:local:qwen-2.5
```

切换结果会保存到：

```text
data/state.json
```

不同 profile 拥有独立的当前 Model。

---

## 5. 配置每个 profile 的可用模型

在 `.env` 中配置：

```env
MODEL_SWITCH_ENABLED=true

MODEL_OPTIONS_DEFAULT=hermes-agent,claude-sonnet-4,zai:glm-5,custom:qwen-2.5,custom,custom:local:qwen-2.5
MODEL_OPTIONS_SENPAI=claude-sonnet-4,zai:glm-5,custom:qwen-2.5,custom
MODEL_OPTIONS_CODER=qwen-coder,zai:glm-5,custom:local:qwen-2.5
```

命名规则：

```text
MODEL_OPTIONS_<PROFILE_NAME>
```

profile 名会转换为大写，非字母数字会转成下划线。

例如：

```text
senpai      -> MODEL_OPTIONS_SENPAI
code-agent  -> MODEL_OPTIONS_CODE_AGENT
my.bot      -> MODEL_OPTIONS_MY_BOT
```

---

## 6. 权限规则

`/model` 是管理命令，仅管理员可执行。

非管理员发送：

```text
/model zai:glm-5
```

不会执行模型切换，也不会回复“无权限”。  
这条消息会被当成普通聊天内容交给 Hermes。

---

## 7. 重要限制

`/model` 改变的是 bridge 请求 Hermes `/v1/responses` 的：

```json
{
  "model": "zai:glm-5"
}
```

它是否真正改变底层 LLM，取决于 Hermes 当前 profile/API 是否支持该 model 字符串。
