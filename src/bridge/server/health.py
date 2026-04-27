"""
健康检查 HTTP 服务。

用于快速确认 bridge 是否在运行：
curl http://127.0.0.1:8303/health

注意：
之前的实现只启动服务，没有显式释放 runner。
当 OneBot WebSocket 断线后 main 会重连，如果健康服务不释放端口，
下一次 run_once 可能出现端口占用。
"""

from __future__ import annotations

from aiohttp import web

from bridge.config.config import Config
from bridge.core.profile_manager import HermesProfileManager


class HealthServer:
    """可启动、可关闭的健康检查服务。"""

    def __init__(self, config: Config, profile_manager: HermesProfileManager):
        self.config = config
        self.profile_manager = profile_manager
        self.runner: web.AppRunner | None = None
        self.site: web.TCPSite | None = None

    async def start(self) -> None:
        """启动健康检查服务。"""
        if not self.config.health_server_enabled:
            return

        app = web.Application()
        app.router.add_get("/health", self._health)

        self.runner = web.AppRunner(app)
        await self.runner.setup()

        self.site = web.TCPSite(
            self.runner,
            self.config.health_host,
            self.config.health_port,
        )
        await self.site.start()

        print(f"[Health] http://{self.config.health_host}:{self.config.health_port}/health")

    async def stop(self) -> None:
        """停止健康检查服务并释放端口。"""
        if self.runner:
            await self.runner.cleanup()
            self.runner = None
            self.site = None

    async def _health(self, request: web.Request) -> web.Response:
        """返回当前 bridge 状态。"""
        status = self.profile_manager.get_status()

        return web.json_response(
            {
                "status": "ok",
                "service": "napcat_hermes_bridge",
                "profile": status.current_profile,
                "managed": status.managed,
                "hermes_process_running": status.process_running,
                "conversation": self.profile_manager.get_conversation_name(),
                "media_enabled": self.config.media_enabled,
                "media_dir": self.config.media_dir,
                "artifact_dir": self.config.artifact_dir,
                "env_file": self.config.env_file,
                "env_reload_enabled": self.config.env_reload_enabled,
                "env_reload_interval": self.config.env_reload_interval,
            }
        )


async def start_health_server(
    config: Config,
    profile_manager: HermesProfileManager,
) -> HealthServer | None:
    """兼容旧调用方式：创建并启动健康检查服务。

    返回 HealthServer 实例，调用方需要在 finally 中执行 stop()。
    """
    if not config.health_server_enabled:
        return None

    server = HealthServer(config, profile_manager)
    await server.start()
    return server
