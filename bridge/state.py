"""
状态持久化模块。

这里保存两类状态：
1. 当前正在使用的 Hermes profile。
2. 每个 profile 的 conversation 版本号，用于 /new 重置会话。
"""

from __future__ import annotations

import json
from pathlib import Path


class StateStore:
    """简单 JSON 状态存储。"""

    def __init__(self, path: str = "data/state.json"):
        self.path = Path(path)
        self.data: dict = {
            "current_profile": None,
            "conversation_versions": {},
            "active_models": {},
        }

    async def load(self) -> None:
        """读取状态文件。文件不存在时自动创建。"""
        self.path.parent.mkdir(parents=True, exist_ok=True)

        if not self.path.exists():
            await self.save()
            return

        try:
            self.data = json.loads(self.path.read_text("utf-8"))
        except Exception:
            # 状态文件损坏时，不让程序直接崩溃，而是重新初始化
            self.data = {
                "current_profile": None,
                "conversation_versions": {},
                "active_models": {},
            }
            await self.save()

    async def save(self) -> None:
        """写入状态文件。"""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(self.data, ensure_ascii=False, indent=2),
            "utf-8",
        )

    def get_current_profile(self, default_profile: str) -> str:
        """获取当前 profile。"""
        return self.data.get("current_profile") or default_profile

    async def set_current_profile(self, profile: str) -> None:
        """设置当前 profile。"""
        self.data["current_profile"] = profile
        await self.save()

    def get_conversation_version(self, profile: str) -> int:
        """获取某个 profile 的 conversation 版本号。"""
        versions = self.data.setdefault("conversation_versions", {})
        return int(versions.get(profile, 0))

    def get_conversation_name(self, prefix: str, profile: str) -> str:
        """生成 Hermes conversation 名称。"""
        version = self.get_conversation_version(profile)
        return f"{prefix}-{profile}-v{version}"

    async def bump_conversation(self, profile: str) -> int:
        """递增 conversation 版本号，相当于开启新会话。"""
        versions = self.data.setdefault("conversation_versions", {})
        new_version = int(versions.get(profile, 0)) + 1
        versions[profile] = new_version
        await self.save()
        return new_version


    def get_active_model(self, profile: str) -> str | None:
        """获取某个 profile 当前选中的模型。"""
        models = self.data.setdefault("active_models", {})
        value = models.get(profile)
        return str(value) if value else None

    async def set_active_model(self, profile: str, model: str) -> None:
        """设置某个 profile 当前选中的模型。"""
        models = self.data.setdefault("active_models", {})
        models[profile] = model
        await self.save()

    async def clear_active_model(self, profile: str) -> None:
        """清除某个 profile 当前选中的模型。"""
        models = self.data.setdefault("active_models", {})
        models.pop(profile, None)
        await self.save()
