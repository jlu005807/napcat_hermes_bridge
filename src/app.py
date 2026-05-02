"""
napcat_hermes_bridge 程序入口。

核心生命周期设计：
1. Hermes gateway 在 bridge 进程生命周期内常驻。
2. NapCat / OneBot WebSocket 可以单独断线重连。
3. OneBot 重连时，不停止、不重启 Hermes gateway。
4. 只有程序退出、/profile use、/profile restart 才会停止或重启 Hermes。

这能避免“项目总是重置并重新开始网关”的问题。
"""

from __future__ import annotations

import asyncio
import signal

from bridge.clients.hermes import HermesClient
from bridge.clients.onebot import OneBotClient
from bridge.config.config import load_config
from bridge.config.reloader import ConfigReloader
from bridge.core.heartbeat import HermesHeartbeat
from bridge.core.profile_manager import HermesProfileManager
from bridge.core.router import MessageRouter, MessageDeduplicator
from bridge.core.state import StateStore
from bridge.server.health import HealthServer, start_health_server


async def run_onebot_connection(
    *,
    config,
    hermes: HermesClient,
    profile_manager: HermesProfileManager,
    config_reloader: ConfigReloader,
    stop_event: asyncio.Event,
    deduplicator: MessageDeduplicator,
) -> None:
    """运行一次 OneBot 连接。

    这个函数只负责 NapCat / OneBot WebSocket。
    如果 OneBot 断开，只关闭 OneBotClient；
    不会停止 Hermes gateway。
    """
    onebot = OneBotClient(
        ws_url=config.onebot_ws_url,
        access_token=config.onebot_access_token,
    )

    router = MessageRouter(
        config=config,
        onebot=onebot,
        hermes=hermes,
        profile_manager=profile_manager,
        config_reloader=config_reloader,
        deduplicator=deduplicator,
    )

    try:
        await onebot.connect()
        await onebot.listen(router.handle)
    finally:
        await onebot.close()


async def run_bridge(stop_event: asyncio.Event) -> None:
    """启动 bridge 主体。

    Hermes / config reloader / health server 只初始化一次。
    OneBot 连接在内部循环中单独重连。
    """
    config = load_config()

    profile_manager: HermesProfileManager | None = None
    config_reloader: ConfigReloader | None = None
    health_server: HealthServer | None = None
    heartbeat: HermesHeartbeat | None = None
    hermes: HermesClient | None = None
    deduplicator: MessageDeduplicator | None = None

    try:
        state = StateStore()
        await state.load()
        # 每次 bridge 进程启动清空旧的 previous_response_id，避免继承上次运行对话
        await state.clear_all_conversation_states()

        profile_manager = HermesProfileManager(config, state)
        await profile_manager.init()

        config_reloader = ConfigReloader(
            config=config,
            after_reload=profile_manager.on_config_reloaded,
        )
        await config_reloader.start()

        hermes = HermesClient(
            config=config,
            profile_manager=profile_manager,
        )

        health_server = await start_health_server(config, profile_manager)

        # 自动健康恢复：网关不可达时自动重启
        heartbeat_enabled = config.heartbeat_enabled and config.manage_hermes_process
        if heartbeat_enabled:
            heartbeat = HermesHeartbeat(
                base_url=config.hermes_base_url,
                check_interval=config.heartbeat_interval,
                failure_threshold=config.heartbeat_failure_threshold,
                restart_callback=profile_manager.restart_current_async,
                api_key=config.hermes_api_key,
            )
            await heartbeat.start()
        else:
            print(
                "[Heartbeat] disabled"
                if not config.heartbeat_enabled
                else "[Heartbeat] skipped (MANAGE_HERMES_PROCESS=false)"
            )

        # 消息去重器：在重连循环外创建一次，持久化到磁盘
        deduplicator = MessageDeduplicator()

        # OneBot 重连循环：只重连 OneBot，不重启 Hermes gateway。
        while not stop_event.is_set():
            try:
                await run_onebot_connection(
                    config=config,
                    hermes=hermes,
                    profile_manager=profile_manager,
                    config_reloader=config_reloader,
                    stop_event=stop_event,
                    deduplicator=deduplicator,
                )

                # WebSocket 可能是“正常关闭”，不会抛异常。
                # 这种情况下也要等待一段时间再重连，避免快速重连刷屏。
                if not stop_event.is_set():
                    print(
                        "[OneBot] connection closed; reconnecting in 5 seconds; "
                        "Hermes gateway will stay running..."
                    )
                    try:
                        await asyncio.wait_for(stop_event.wait(), timeout=5)
                    except asyncio.TimeoutError:
                        pass

            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if stop_event.is_set():
                    break

                print(f"[OneBot] disconnected or crashed: {exc}")
                print("[OneBot] reconnecting in 5 seconds; Hermes gateway will stay running...")

                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=5)
                except asyncio.TimeoutError:
                    pass

    finally:
        # 程序退出时才清理全局资源。
        if deduplicator:
            deduplicator.flush()

        if heartbeat:
            await heartbeat.stop()

        if health_server:
            await health_server.stop()

        if config_reloader:
            await config_reloader.stop()

        if hermes:
            await hermes.close()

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
    """入口主循环。"""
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

    bridge_task = asyncio.create_task(run_bridge(stop_event))
    stop_task = asyncio.create_task(stop_event.wait())

    done, _ = await asyncio.wait(
        {bridge_task, stop_task},
        return_when=asyncio.FIRST_COMPLETED,
    )

    if stop_task in done:
        await _cancel_and_wait(bridge_task)
        return

    stop_task.cancel()
    await asyncio.gather(stop_task, return_exceptions=True)

    # 如果 bridge_task 自己结束，抛出异常便于终端看到真实问题。
    await bridge_task


if __name__ == "__main__":
    asyncio.run(main())
