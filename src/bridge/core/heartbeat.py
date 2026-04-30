"""
自动健康恢复模块。

周期性检查 Hermes Gateway 是否存活。
如果连续多次检查失败且 bridge 管理 Hermes 进程，自动重启当前 profile。

与 OneBot 重连策略一致：健康检查只重启 Hermes，不影响 OneBot 连接。
"""

from __future__ import annotations

import asyncio
import logging

import httpx

logger = logging.getLogger(__name__)


class HermesHeartbeat:
    """Hermes Gateway 健康心跳监视器。"""

    def __init__(
        self,
        *,
        base_url: str,
        check_interval: int,
        failure_threshold: int,
        restart_callback,
        api_key: str = "",
    ):
        self.base_url = base_url.rstrip("/")
        self.health_url = f"{self.base_url}/models"
        self.check_interval = check_interval
        self.failure_threshold = failure_threshold
        self.api_key = api_key

        # restart_callback 是一个 async callable，负责重启当前 profile
        self.restart_callback = restart_callback

        self._consecutive_failures = 0
        self._task: asyncio.Task | None = None
        self._stop_event = asyncio.Event()

    async def start(self) -> None:
        if self._task is not None:
            return
        self._stop_event.clear()
        self._consecutive_failures = 0
        self._task = asyncio.create_task(self._loop())
        logger.info(
            "[Heartbeat] started: interval=%ds threshold=%d url=%s",
            self.check_interval,
            self.failure_threshold,
            self.health_url,
        )

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                await asyncio.wait_for(
                    self._stop_event.wait(),
                    timeout=self.check_interval,
                )
                break  # stop_event triggered
            except asyncio.TimeoutError:
                pass  # normal: continue to health check

            await self._check_once()

    async def _check_once(self) -> None:
        try:
            headers = {}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"

            async with httpx.AsyncClient(timeout=5) as client:
                resp = await client.get(self.health_url, headers=headers)

            if resp.status_code == 200:
                if self._consecutive_failures > 0:
                    logger.info(
                        "[Heartbeat] recovered after %d failure(s)",
                        self._consecutive_failures,
                    )
                self._consecutive_failures = 0
            elif resp.status_code in {401, 403}:
                logger.warning(
                    "[Heartbeat] auth failed HTTP %d; check HERMES_API_KEY",
                    resp.status_code,
                )
                self._consecutive_failures = 0
            else:
                self._consecutive_failures += 1
                logger.warning(
                    "[Heartbeat] HTTP %d (failure %d/%d)",
                    resp.status_code,
                    self._consecutive_failures,
                    self.failure_threshold,
                )
        except (httpx.TimeoutException, httpx.ConnectError) as exc:
            self._consecutive_failures += 1
            logger.warning(
                "[Heartbeat] connection failed: %s (failure %d/%d)",
                exc,
                self._consecutive_failures,
                self.failure_threshold,
            )
        except Exception as exc:
            self._consecutive_failures += 1
            logger.warning(
                "[Heartbeat] unexpected error: %s (failure %d/%d)",
                exc,
                self._consecutive_failures,
                self.failure_threshold,
            )

        if self._consecutive_failures >= self.failure_threshold:
            logger.error(
                "[Heartbeat] %d consecutive failures — triggering restart",
                self._consecutive_failures,
            )
            await self._trigger_restart()

    async def _trigger_restart(self) -> None:
        """触发 profile 重启，重置失败计数。"""
        self._consecutive_failures = 0
        try:
            await self.restart_callback()
        except Exception as exc:
            logger.error("[Heartbeat] restart callback failed: %s", exc)
