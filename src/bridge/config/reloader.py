"""
.env 热重载模块。

热重载设计：
1. 后台定时检查 .env 文件 mtime。
2. 文件变化后重新读取 Config。
3. 把新配置原地应用到旧 Config 对象。
4. 对需要重启才能生效的配置给出提示。

注意：
- 权限、关键词、回复长度、媒体目录等运行时配置可以立即生效。
- OneBot WebSocket 地址/token 已经建立连接，修改后通常需要重启 bridge。
- Hermes 端口/API Key 对已启动的 Hermes 子进程不会自动重启，需要 /profile restart。
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable

from bridge.config.config import Config, apply_config_update, load_config


RESTART_SUGGESTED_FIELDS = {
    "onebot_ws_url",
    "onebot_access_token",
    "hermes_cmd",
    "hermes_host",
    "hermes_port",
    "hermes_base_url",
    "hermes_api_key",
    "manage_hermes_process",
    "health_host",
    "health_port",
    "health_server_enabled",
    "env_file",
}


@dataclass
class ReloadResult:
    """一次配置重载的结果。"""

    ok: bool
    changed_fields: list[str]
    warnings: list[str]
    error: str = ""


class ConfigReloader:
    """负责监听 .env 文件变化并执行热重载。"""

    def __init__(
        self,
        config: Config,
        after_reload: Callable[[list[str]], Awaitable[list[str]]] | None = None,
    ):
        self.config = config
        self.after_reload = after_reload

        self._task: asyncio.Task | None = None
        self._stopped = asyncio.Event()
        self._last_mtime: float | None = None

    async def start(self) -> None:
        """启动后台热重载任务。"""
        self._last_mtime = self._get_env_mtime()

        if not self.config.env_reload_enabled:
            print("[ConfigReloader] ENV_RELOAD_ENABLED=false，未启动热重载")
            return

        self._task = asyncio.create_task(self._watch_loop())
        print(
            f"[ConfigReloader] watching {self.config.env_file}, "
            f"interval={self.config.env_reload_interval}s"
        )

    async def stop(self) -> None:
        """停止后台热重载任务。"""
        self._stopped.set()

        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

    async def reload_now(self) -> ReloadResult:
        """立即重载 .env。用于 /reloadenv 命令。"""
        try:
            new_config = load_config(self.config.env_file)
            changed = apply_config_update(self.config, new_config)

            warnings = self._build_warnings(changed)

            if self.after_reload:
                callback_warnings = await self.after_reload(changed)
                warnings.extend(callback_warnings)

            self._last_mtime = self._get_env_mtime()

            if changed:
                print(f"[ConfigReloader] reloaded, changed={changed}")
            else:
                print("[ConfigReloader] reloaded, no changes")

            return ReloadResult(
                ok=True,
                changed_fields=changed,
                warnings=warnings,
            )

        except Exception as exc:
            print(f"[ConfigReloader] reload failed: {exc}")
            return ReloadResult(
                ok=False,
                changed_fields=[],
                warnings=[],
                error=str(exc),
            )

    async def _watch_loop(self) -> None:
        """后台监听 .env mtime。"""
        while not self._stopped.is_set():
            try:
                await asyncio.wait_for(
                    self._stopped.wait(),
                    timeout=max(1, self.config.env_reload_interval),
                )
            except asyncio.TimeoutError:
                pass

            if self._stopped.is_set():
                return

            # 如果热重载被动态关闭，下次循环会跳过检查
            if not self.config.env_reload_enabled:
                continue

            current_mtime = self._get_env_mtime()
            if current_mtime is None:
                continue

            if self._last_mtime is None:
                self._last_mtime = current_mtime
                continue

            if current_mtime > self._last_mtime:
                # 等一点点，避免编辑器还没写完文件就读取
                await asyncio.sleep(0.2)
                result = await self.reload_now()
                if result.ok and result.changed_fields:
                    print(
                        "[ConfigReloader] hot reloaded fields: "
                        + ", ".join(result.changed_fields)
                    )

    def _get_env_mtime(self) -> float | None:
        """获取 .env 文件修改时间。"""
        path = Path(self.config.env_file)
        if not path.exists():
            return None
        return path.stat().st_mtime

    def _build_warnings(self, changed: list[str]) -> list[str]:
        """根据变化字段生成提醒。"""
        warnings: list[str] = []

        restart_fields = sorted(set(changed) & RESTART_SUGGESTED_FIELDS)
        if restart_fields:
            warnings.append(
                "以下配置已更新，但可能需要重启连接或执行 /profile restart 才能完全生效："
                + ", ".join(restart_fields)
            )

        if "default_profile" in changed:
            warnings.append(
                "DEFAULT_PROFILE 已更新，但不会自动切换当前 profile；如需切换请使用 /profile use <name>。"
            )

        return warnings
