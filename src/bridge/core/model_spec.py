"""
Hermes 风格 Model 规格解析。

支持语法：

/model                              # 显示当前 Model 和可用选项
/model claude-sonnet-4              # 切换 Model，自动识别 Provider
/model zai:glm-5                    # 切换 Provider 和 Model
/model custom:qwen-2.5              # 使用 custom Provider 的 qwen-2.5
/model custom                       # 切换到 custom，并自动检测/使用默认 Model
/model custom:local:qwen-2.5        # 支持多段模型名，Provider=custom，Model=local:qwen-2.5

本模块只负责解析和格式化，不直接修改 Hermes 配置。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelSpec:
    """一个可切换的模型规格。"""

    raw: str
    provider: str | None
    model: str | None

    @property
    def request_model(self) -> str:
        """返回发送给 Hermes /v1/responses 的 model 字段。"""
        return self.raw

    @property
    def display(self) -> str:
        """用于 QQ 展示的文本。"""
        if self.provider and self.model:
            return f"{self.provider}:{self.model}"
        if self.provider and not self.model:
            return self.provider
        return self.raw


def parse_model_spec(text: str) -> ModelSpec:
    """解析 /model 后面的模型参数。"""
    value = (text or "").strip()

    if not value:
        raise ValueError("模型名不能为空。")

    if ":" not in value:
        # 例如 claude-sonnet-4 或 custom
        # provider 交给 Hermes 侧自动识别。
        return ModelSpec(raw=value, provider=None, model=value)

    provider, model = value.split(":", 1)
    provider = provider.strip()
    model = model.strip()

    if not provider:
        raise ValueError("Provider 不能为空。")
    if not model:
        raise ValueError("Model 不能为空。")

    return ModelSpec(raw=f"{provider}:{model}", provider=provider, model=model)


def normalize_model_name(text: str) -> str:
    """规范化模型名，用作比较和持久化。"""
    return parse_model_spec(text).request_model


def format_model_help() -> str:
    """返回 /model 语法帮助。"""
    return "\n".join(
        [
            "用法：",
            "/model                              查看当前 Model 和可用选项",
            "/model claude-sonnet-4              切换 Model，自动识别 Provider",
            "/model zai:glm-5                    切换 Provider 和 Model",
            "/model custom:qwen-2.5              使用 custom Provider 的 Model",
            "/model custom                       使用 custom 自动检测/默认 Model",
            "/model custom:local:qwen-2.5        Provider=custom，Model=local:qwen-2.5",
        ]
    )
