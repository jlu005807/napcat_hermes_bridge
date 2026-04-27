"""
Hermes API 客户端。

bridge 不直接读取 Hermes 的 config.yaml / SOUL.md。
真正的模型、人设、工具、skills 都由当前 Hermes profile 决定。

bridge 只做：
QQ 文本 -> POST /v1/responses -> Hermes 回复文本
"""

from __future__ import annotations

from typing import Any

import httpx

from bridge.config.config import Config
from bridge.core.profile_manager import HermesProfileManager


class HermesClient:
    """调用 Hermes /v1/responses 的客户端。"""

    def __init__(self, config: Config, profile_manager: HermesProfileManager):
        self.config = config
        self.profile_manager = profile_manager

    async def ping(self) -> tuple[bool, str]:
        """
        检查 bridge -> Hermes API Server 是否可用。

        这里使用 /v1/models 做健康检查：
        - 不会调用真实模型
        - 不会污染 Hermes conversation
        - 可以检查 API Server 和 API Key 是否正常
        """
        url = f"{self.config.hermes_base_url}/models"

        current_profile = self.profile_manager.get_current_profile()
        conversation = self.profile_manager.get_conversation_name()

        headers = {
            "Authorization": f"Bearer {self.config.hermes_api_key}",
        }

        try:
            async with httpx.AsyncClient(timeout=5) as client:
                resp = await client.get(url, headers=headers)

            if resp.status_code in {401, 403}:
                return False, f"HTTP {resp.status_code}，Hermes API Key 可能不匹配"

            if resp.status_code >= 400:
                return False, f"HTTP {resp.status_code}: {resp.text[:300]}"

            return True, f"profile={current_profile}，conversation={conversation}"

        except Exception as exc:
            return False, f"连接失败：{exc}"


    async def list_models(self) -> list[str]:
        """从 Hermes /v1/models 读取服务端暴露的模型列表。"""
        url = f"{self.config.hermes_base_url}/models"
        headers = {
            "Authorization": f"Bearer {self.config.hermes_api_key}",
        }

        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(url, headers=headers)

        if resp.status_code >= 400:
            raise RuntimeError(f"Hermes HTTP {resp.status_code}: {resp.text}")

        data = resp.json()
        items = data.get("data", [])
        result: list[str] = []

        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict) and item.get("id"):
                    result.append(str(item["id"]))
                elif isinstance(item, str):
                    result.append(item)

        return result

    async def ask(self, prompt: str) -> str:
        """向当前 Hermes profile 发送问题。"""
        url = f"{self.config.hermes_base_url}/responses"

        current_profile = self.profile_manager.get_current_profile()
        model = self.profile_manager.get_model_name()
        conversation = self.profile_manager.get_conversation_name()

        headers = {
            "Authorization": f"Bearer {self.config.hermes_api_key}",
            "Content-Type": "application/json",
        }

        # conversation + store=True：
        # 让 Hermes API Server 维护多轮上下文。
        body = {
            "model": model,
            "input": prompt,
            "conversation": conversation,
            "store": True,
        }

        print(
            f"[HermesClient] profile={current_profile}, model={model}, "
            f"conversation={conversation}"
        )

        async with httpx.AsyncClient(timeout=self.config.request_timeout) as client:
            resp = await client.post(url, headers=headers, json=body)

        if resp.status_code >= 400:
            raise RuntimeError(f"Hermes HTTP {resp.status_code}: {resp.text}")

        return self._extract_text(resp.json())

    def _extract_text(self, data: dict[str, Any]) -> str:
        """
        尽量兼容常见 Responses API 返回格式。

        优先级：
        1. output_text
        2. output[].content[].text
        3. choices[].message.content
        """
        output_text = data.get("output_text")
        if isinstance(output_text, str) and output_text.strip():
            return output_text.strip()

        texts: list[str] = []

        output = data.get("output", [])
        if isinstance(output, list):
            for item in output:
                if not isinstance(item, dict):
                    continue

                content = item.get("content", [])
                if not isinstance(content, list):
                    continue

                for c in content:
                    if isinstance(c, dict):
                        text = c.get("text")
                        if text:
                            texts.append(str(text))

        if texts:
            return "\n".join(texts).strip()

        # 兼容 Chat Completions 风格
        choices = data.get("choices", [])
        if isinstance(choices, list):
            for choice in choices:
                if not isinstance(choice, dict):
                    continue

                message = choice.get("message", {})
                if isinstance(message, dict):
                    content = message.get("content")
                    if content:
                        texts.append(str(content))

        return "\n".join(texts).strip()
