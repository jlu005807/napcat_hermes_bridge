"""
napcat_hermes_bridge 程序入口。

启动流程：
1. 读取 .env 配置。
2. 读取本地状态 data/state.json。
3. 启动当前 Hermes profile 的 gateway。
4. 连接 NapCat / OneBot WebSocket。
5. 持续监听 QQ 消息并转发给 Hermes。

稳定性修复：
- Ctrl+C / SIGTERM 会立即取消 run_once task。
- run_once 内部任何阶段失败，都会清理已经启动的资源。
"""

from __future__ import annotations

import asyncio
import signal

from bridge.config import load_config
from bridge.config_reloader import ConfigReloader
from bridge.health_server import HealthServer, start_health_server
from bridge.hermes_client import HermesClient
from bridge.onebot_client import OneBotClient
from bridge.profile_manager import HermesProfileManager
from bridge.router import MessageRouter
from bridge.state import StateStore


async def run_once() -> None:
    """运行一次 bridge；如果断线或异常，交给 main 自动重连。"""
    config = load_config()

    if not config.hermes_api_key:
        raise RuntimeError("HERMES_API_KEY 未配置，请复制 .env.example 为 .env 后填写。")

    onebot: OneBotClient | None = None
    profile_manager: HermesProfileManager | None = None
    config_reloader: ConfigReloader | None = None
    health_server: HealthServer | None = None

    try:
        state = StateStore()
        await state.load()

        profile_manager = HermesProfileManager(config, state)
        await profile_manager.init()

        config_reloader = ConfigReloader(
            config=config,
            after_reload=profile_manager.on_config_reloaded,
        )
        await config_reloader.start()

        onebot = OneBotClient(
            ws_url=config.onebot_ws_url,
            access_token=config.onebot_access_token,
        )

        hermes = HermesClient(
            config=config,
            profile_manager=profile_manager,
        )

        router = MessageRouter(
            config=config,
            onebot=onebot,
            hermes=hermes,
            profile_manager=profile_manager,
            config_reloader=config_reloader,
        )

        health_server = await start_health_server(config, profile_manager)

        await onebot.connect()
        await onebot.listen(router.handle)

    finally:
        # 释放顺序：OneBot -> HealthServer -> ConfigReloader -> Hermes
        if onebot:
            await onebot.close()
        if health_server:
            await health_server.stop()
        if config_reloader:
            await config_reloader.stop()
        if profile_manager:
            await profile_manager.stop()


async def _cancel_and_wait(task: asyncio.Task) -> None:
    """取消任务并等待其完成清理。"""
    if task.done():
        return
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


async def main() -> None:
    """主循环：自动重连，并支持快速退出。"""
    stop_event = asyncio.Event()

    def _request_stop() -> None:
        stop_event.set()

    loop = asyncio.get_running_loop()
    try:
        loop.add_signal_handler(signal.SIGINT, _request_stop)
        loop.add_signal_handler(signal.SIGTERM, _request_stop)
    except NotImplementedError:
        # Windows 可能不支持 add_signal_handler
        pass

    while not stop_event.is_set():
        run_task = asyncio.create_task(run_once())
        stop_task = asyncio.create_task(stop_event.wait())

        done, _ = await asyncio.wait(
            {run_task, stop_task},
            return_when=asyncio.FIRST_COMPLETED,
        )

        if stop_task in done:
            await _cancel_and_wait(run_task)
            break

        stop_task.cancel()
        await asyncio.gather(stop_task, return_exceptions=True)

        try:
            await run_task
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if stop_event.is_set():
                break
            print(f"[Bridge] disconnected or crashed: {exc}")
            print("[Bridge] reconnecting in 5 seconds...")
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=5)
            except asyncio.TimeoutError:
                pass


if __name__ == "__main__":
    asyncio.run(main())
