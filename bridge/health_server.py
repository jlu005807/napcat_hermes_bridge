"""
健康检查 HTTP 服务。

用于快速确认 bridge 是否在运行：
curl http://127.0.0.1:8303/health
"""

from __future__ import annotations

from aiohttp import web

from bridge.config import Config
from bridge.profile_manager import HermesProfileManager


async def start_health_server(config: Config, profile_manager: HermesProfileManager) -> None:
    """启动一个轻量健康检查服务。"""
    if not config.health_server_enabled:
        return

    async def health(request: web.Request) -> web.Response:
        status = profile_manager.get_status()
        return web.json_response(
            {
                "status": "ok",
                "service": "napcat_hermes_bridge",
                "profile": status.current_profile,
                "managed": status.managed,
                "hermes_process_running": status.process_running,
                "conversation": profile_manager.get_conversation_name(),
                "media_enabled": config.media_enabled,
                "media_dir": config.media_dir,
                "artifact_dir": config.artifact_dir,
                "env_file": config.env_file,
                "env_reload_enabled": config.env_reload_enabled,
                "env_reload_interval": config.env_reload_interval,
            }
        )

    app = web.Application()
    app.router.add_get("/health", health)

    runner = web.AppRunner(app)
    await runner.setup()

    site = web.TCPSite(runner, config.health_host, config.health_port)
    await site.start()

    print(f"[Health] http://{config.health_host}:{config.health_port}/health")
