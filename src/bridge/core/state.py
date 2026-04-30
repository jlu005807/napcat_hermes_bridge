"""
状态持久化模块。

保存：
1. 当前 Hermes profile
2. Per-conversation 的 previous_response_id（兼容 Responses API 链路）
3. Per-conversation 的 generation（用于稳定 conversation 名称与 /new）
4. Per-user 的 model 偏好
5. 运行时模型缓存（从 Hermes 回复中解析的最近已知模型）
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path


class StateStore:
    """简单 JSON 状态存储。"""

    def __init__(self, path: str = "data/state.json"):
        self.path = Path(path)
        self.data: dict = self._empty_state()

    @staticmethod
    def _empty_state() -> dict:
        return {
            "current_profile": None,
            "conversation_states": {},
            "conversation_generations": {},
            "user_models": {},
            "runtime_models": {},
        }

    def _normalize_loaded_state(self, loaded: dict) -> dict:
        """加载时向后兼容迁移旧格式。"""
        normalized = self._empty_state()
        if not isinstance(loaded, dict):
            return normalized

        normalized["current_profile"] = loaded.get("current_profile")

        # 新字段
        conversation_states = loaded.get("conversation_states")
        if isinstance(conversation_states, dict):
            normalized["conversation_states"] = conversation_states

        conversation_generations = loaded.get("conversation_generations")
        if isinstance(conversation_generations, dict):
            normalized["conversation_generations"] = conversation_generations

        runtime_models = loaded.get("runtime_models")
        if isinstance(runtime_models, dict):
            normalized["runtime_models"] = runtime_models

        user_models = loaded.get("user_models")
        if isinstance(user_models, dict):
            normalized["user_models"] = user_models

        # 旧字段不再迁移（api_models、active_models、conversation_versions 均废弃）
        return normalized

    async def load(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            await self.save()
            return
        try:
            loaded = json.loads(self.path.read_text("utf-8"))
            self.data = self._normalize_loaded_state(loaded)
        except Exception:
            self.data = self._empty_state()
            await self.save()

    async def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2),
            "utf-8",
        )

    # ---- profile ----

    def get_current_profile(self, default_profile: str) -> str:
        return self.data.get("current_profile") or default_profile

    async def set_current_profile(self, profile: str) -> None:
        self.data["current_profile"] = profile
        await self.save()

    # ---- conversation state (per user/group) ----

    def get_previous_response_id(self, conv_key: str) -> str | None:
        """获取某个 conversation 的上次 response_id。"""
        states = self.data.setdefault("conversation_states", {})
        value = states.get(conv_key)
        return str(value) if value else None

    async def set_previous_response_id(self, conv_key: str, response_id: str | None) -> None:
        """设置某个 conversation 的上次 response_id。"""
        states = self.data.setdefault("conversation_states", {})
        if response_id:
            states[conv_key] = response_id
        else:
            states.pop(conv_key, None)
        await self.save()

    async def clear_conversation(self, conv_key: str) -> None:
        """清除某个 conversation 状态（/new 命令）。"""
        states = self.data.setdefault("conversation_states", {})
        states.pop(conv_key, None)
        await self.save()

    def get_conversation_generation(self, conv_key: str) -> int:
        """获取某个 conversation 的代数，用于生成稳定 conversation 名称。"""
        generations = self.data.setdefault("conversation_generations", {})
        try:
            value = int(generations.get(conv_key, 0))
        except (TypeError, ValueError):
            value = 0
        if value < 0:
            return 0
        return value

    async def bump_conversation_generation(self, conv_key: str) -> int:
        """开启新 conversation 代数，返回新的 generation。"""
        generations = self.data.setdefault("conversation_generations", {})
        next_generation = self.get_conversation_generation(conv_key) + 1
        generations[conv_key] = next_generation
        states = self.data.setdefault("conversation_states", {})
        states.pop(conv_key, None)
        await self.save()
        return next_generation

    # ---- runtime model ----

    def get_runtime_model(self, profile: str) -> dict[str, str] | None:
        runtime_models = self.data.setdefault("runtime_models", {})
        value = runtime_models.get(profile)
        return value if isinstance(value, dict) else None

    async def set_runtime_model(
        self,
        profile: str,
        last_known: str,
        source: str,
        updated_at: str | None = None,
    ) -> None:
        runtime_models = self.data.setdefault("runtime_models", {})
        runtime_models[profile] = {
            "last_known": (last_known or "").strip(),
            "source": (source or "hermes_native").strip() or "hermes_native",
            "updated_at": updated_at or datetime.now(timezone.utc).isoformat(),
        }
        await self.save()

    # ---- per-user model preference ----

    def get_user_model(self, conv_key: str) -> str | None:
        """获取某个 conversation 的模型偏好。"""
        models = self.data.setdefault("user_models", {})
        value = models.get(conv_key)
        return str(value) if value else None

    async def set_user_model(self, conv_key: str, model: str | None) -> None:
        """设置或清除某个 conversation 的模型偏好。"""
        models = self.data.setdefault("user_models", {})
        if model:
            models[conv_key] = model
        else:
            models.pop(conv_key, None)
        await self.save()
