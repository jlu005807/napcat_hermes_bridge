# `/model` 模型切换说明

## 1. 命令作用

`/model` 用于在当前 Hermes profile 内切换请求模型。

```text
/profile use senpai  = 切换 Hermes profile
/model deepseek-chat = 在当前 profile 内切换 model 字段
```

## 2. 查看可用模型

```text
/model
/model list
```

## 3. 切换模型

管理员发送：

```text
/model deepseek-chat
```

普通用户只能查看，不能切换。

## 4. 配置每个 profile 的模型列表

在 `.env` 中配置：

```env
MODEL_SWITCH_ENABLED=true
MODEL_OPTIONS_DEFAULT=hermes-agent
MODEL_OPTIONS_SENPAI=deepseek-chat,deepseek-reasoner,qwen-plus
MODEL_OPTIONS_CODER=qwen-coder,deepseek-coder
```

命名规则：

```text
MODEL_OPTIONS_<PROFILE_NAME>
```

profile 名会转换为大写，非字母数字会转成下划线。

## 5. 重要限制

`/model` 切换的是 bridge 请求 Hermes `/v1/responses` 时传入的 `model` 字段。它是否真的改变底层 LLM，取决于 Hermes 当前 profile/API 是否支持这个模型名。

如果 Hermes 当前 profile 忽略 `model` 字段，那么 `/model` 只能改变请求字段，不能改变底层模型。
