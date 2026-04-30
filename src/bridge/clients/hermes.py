"""
Hermes API 客户端。

通过 POST /v1/responses 与 Hermes API Server 通信。
使用 previous_response_id 维持会话连续性：
- 首次请求不带 previous_response_id，Hermes 返回新 response 的 id
- 后续请求带上上次的 id，Hermes 在同一会话内延续上下文

注意：API Server 并不会走 Gateway 平台命令分发（base.py/run.py）。
像 /model、/new 这类命令需要 bridge 映射为 API 等价行为。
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

        self._client: httpx.AsyncClient | None = None

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(
                    connect=5.0,
                    read=self.config.request_timeout,
                    write=30.0,
                    pool=5.0,
                ),
                limits=httpx.Limits(max_keepalive_connections=5, max_connections=20),
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.config.hermes_api_key:
            headers["Authorization"] = f"Bearer {self.config.hermes_api_key}"
        return headers

    async def ping(self) -> tuple[bool, str]:
        """检查 bridge -> Hermes API Server 是否可用。"""
        url = f"{self.config.hermes_base_url}/models"
        try:
            client = await self._ensure_client()
            resp = await client.get(url, headers=self._headers())
            if resp.status_code in {401, 403}:
                return False, f"HTTP {resp.status_code}，Hermes API Server 鉴权失败"
            if resp.status_code >= 400:
                return False, f"HTTP {resp.status_code}: {resp.text[:300]}"
            return True, ""
        except Exception as exc:
            return False, f"连接失败：{exc}"

    async def get_gateway_model(self) -> str | None:
        """读取 API Server 广告的当前网关模型。"""
        url = f"{self.config.hermes_base_url}/capabilities"
        try:
            client = await self._ensure_client()
            resp = await client.get(url, headers=self._headers())
            if resp.status_code >= 400:
                return None
            data = resp.json()
            model = data.get("model")
            return str(model).strip() if model else None
        except Exception:
            return None

    async def ask(
        self,
        prompt: str,
        *,
        previous_response_id: str | None = None,
        conversation: str | None = None,
        model: str | None = None,
    ) -> tuple[str, str | None]:
        """向 Hermes 发送消息，返回 (文本回复, 新 response_id)。

        优先传入 conversation，让 Hermes API Server 在服务端维护
        conversation -> latest response_id -> session_id 链路；这比 bridge
        自己只保存 previous_response_id 更接近 gateway 的原生会话模型，也能
        避免 bridge 重启/状态不同步后反复创建新 Hermes session。
        传入 model 可覆盖默认的 API model 字段。
        """
        url = f"{self.config.hermes_base_url}/responses"
        api_model = model or self.config.default_profile_model

        body: dict[str, Any] = {
            "model": api_model,
            "input": prompt,
            "store": True,
        }
        if conversation:
            body["conversation"] = conversation
        elif previous_response_id:
            body["previous_response_id"] = previous_response_id

        current_profile = self.profile_manager.get_current_profile()
        print(
            f"[HermesClient] profile={current_profile}, requested_model={api_model}, "
            f"conversation={conversation or 'None'}, "
            f"prev_id={'...' + previous_response_id[-12:] if previous_response_id else 'None'}"
        )

        client = await self._ensure_client()
        resp = await client.post(url, headers=self._headers(), json=body)

        if resp.status_code >= 400:
            raise RuntimeError(f"Hermes HTTP {resp.status_code}: {resp.text}")

        data = resp.json()
        text = self._extract_text(data)
        response_id = str(data.get("id") or "") or None
        return text, response_id

    def _extract_text(self, data: dict[str, Any]) -> str:
        """兼容常见 Responses API 返回格式。"""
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
