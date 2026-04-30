"""
OneBot WebSocket 客户端。

职责：
1. 连接 NapCat 的 OneBot v11 WebSocket。
2. 接收 QQ 消息事件。
3. 通过 OneBot action 发送私聊/群聊消息。

稳定性设计：
- OneBot 断开时只重连 OneBot，不应该影响 Hermes gateway。
- call_api 的 send_str 失败也会清理 pending。
- listen 创建的 handler task 会被集中管理。
- close 时会取消尚未完成的 handler task。
"""

from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

import aiohttp


class OneBotClient:
    """OneBot v11 WebSocket 客户端。"""

    def __init__(self, ws_url: str, access_token: str = ""):
        self.ws_url = ws_url
        self.access_token = access_token

        self.session: aiohttp.ClientSession | None = None
        self.ws: aiohttp.ClientWebSocketResponse | None = None

        # 保存 action 请求的 echo -> Future，用于等待 API 响应
        self.pending: dict[str, asyncio.Future] = {}

        # 保存正在处理的消息任务，方便断线/退出时统一取消
        self.handler_tasks: set[asyncio.Task] = set()

        # 机器人自身 QQ 号，可通过 get_login_info 获取
        self.self_id: str = ""

    async def connect(self) -> None:
        """连接 NapCat WebSocket。"""
        headers = {}

        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"

        self.session = aiohttp.ClientSession()
        self.ws = await self.session.ws_connect(self.ws_url, headers=headers)

        print(f"[OneBot] connected: {self.ws_url}")
        print("[OneBot] waiting for first event to learn self_id...")

    async def close(self) -> None:
        """关闭 WebSocket、HTTP session，并取消未完成的消息任务。"""
        for task in list(self.handler_tasks):
            if not task.done():
                task.cancel()

        if self.handler_tasks:
            await asyncio.gather(*self.handler_tasks, return_exceptions=True)
            self.handler_tasks.clear()

        for future in list(self.pending.values()):
            if not future.done():
                future.set_exception(RuntimeError("OneBot client closed"))

        self.pending.clear()

        if self.ws and not self.ws.closed:
            await self.ws.close()

        if self.session and not self.session.closed:
            await self.session.close()

    async def call_api(
        self,
        action: str,
        params: dict[str, Any],
        timeout: int = 15,
    ) -> Any:
        """调用 OneBot action API。"""
        if not self.ws:
            raise RuntimeError("OneBot WebSocket not connected")

        echo = uuid.uuid4().hex
        payload = {
            "action": action,
            "params": params,
            "echo": echo,
        }

        loop = asyncio.get_running_loop()
        future = loop.create_future()
        self.pending[echo] = future

        try:
            await self.ws.send_str(json.dumps(payload, ensure_ascii=False))
            return await asyncio.wait_for(future, timeout=timeout)
        except asyncio.TimeoutError as exc:
            raise TimeoutError(f"OneBot action timeout: action={action}, echo={echo}") from exc
        finally:
            self.pending.pop(echo, None)

    async def get_login_info(self) -> Any:
        """获取当前登录 QQ 的信息。"""
        return await self.call_api("get_login_info", {}, timeout=10)

    async def ping(self) -> tuple[bool, str]:
        """
        检查 bridge -> NapCat action API 是否可用。

        收到 /ping 命令本身，说明 QQ -> NapCat -> bridge 已经通了；
        这里额外调用 get_login_info，检查 bridge 是否能主动调用 NapCat action。
        """
        try:
            info = await self.get_login_info()

            if isinstance(info, dict):
                user_id = info.get("user_id")
                nickname = info.get("nickname") or info.get("user_name")

                if user_id:
                    if nickname:
                        return True, f"OneBot action 可用，登录 QQ：{user_id}（{nickname}）"
                    return True, f"OneBot action 可用，登录 QQ：{user_id}"

            return True, "OneBot action 可用，但未获取到登录 QQ 信息"

        except Exception as exc:
            return False, f"OneBot action 调用失败：{exc}"

    async def send_private_msg(self, user_id: str, message: str) -> Any:
        """发送私聊消息。"""
        return await self.call_api(
            "send_private_msg",
            {
                "user_id": int(user_id),
                "message": [{"type": "text", "data": {"text": message}}],
            },
        )

    async def send_group_msg(self, group_id: str, message: str) -> Any:
        """发送群聊消息。"""
        return await self.call_api(
            "send_group_msg",
            {
                "group_id": int(group_id),
                "message": [{"type": "text", "data": {"text": message}}],
            },
        )

    async def send_segments_private_msg(
        self,
        user_id: str,
        message: list[dict[str, Any]],
    ) -> Any:
        """发送私聊消息段，例如图片消息段。"""
        return await self.call_api(
            "send_private_msg",
            {
                "user_id": int(user_id),
                "message": message,
            },
        )

    async def send_segments_group_msg(
        self,
        group_id: str,
        message: list[dict[str, Any]],
    ) -> Any:
        """发送群聊消息段，例如图片消息段。"""
        return await self.call_api(
            "send_group_msg",
            {
                "group_id": int(group_id),
                "message": message,
            },
        )

    async def send_segments_reply(
        self,
        event: dict[str, Any],
        message: list[dict[str, Any]],
    ) -> None:
        """根据消息事件类型自动发送消息段。"""
        message_type = event.get("message_type")

        if message_type == "private":
            await self.send_segments_private_msg(str(event["user_id"]), message)

        elif message_type == "group":
            await self.send_segments_group_msg(str(event["group_id"]), message)

    async def upload_group_file(
        self,
        group_id: str,
        file_path: str,
        name: str,
        folder: str = "/",
    ) -> Any:
        """上传群文件。NapCat / OneBot 扩展 API。"""
        return await self.call_api(
            "upload_group_file",
            {
                "group_id": int(group_id),
                "file": file_path,
                "name": name,
                "folder": folder,
            },
            timeout=120,
        )

    async def upload_private_file(
        self,
        user_id: str,
        file_path: str,
        name: str,
    ) -> Any:
        """上传私聊文件。NapCat / OneBot 扩展 API。"""
        return await self.call_api(
            "upload_private_file",
            {
                "user_id": int(user_id),
                "file": file_path,
                "name": name,
            },
            timeout=120,
        )

    async def send_reply(self, event: dict[str, Any], message: str) -> None:
        """根据消息事件类型自动回复私聊或群聊。"""
        message_type = event.get("message_type")

        if message_type == "private":
            await self.send_private_msg(str(event["user_id"]), message)

        elif message_type == "group":
            await self.send_group_msg(str(event["group_id"]), message)

    def _track_handler_task(self, task: asyncio.Task) -> None:
        """记录消息处理 task，并在完成后移除。"""
        self.handler_tasks.add(task)

        def _cleanup(done_task: asyncio.Task) -> None:
            self.handler_tasks.discard(done_task)

            try:
                exc = done_task.exception()
            except asyncio.CancelledError:
                return

            if exc:
                print(f"[OneBot] handler task failed: {exc}")

        task.add_done_callback(_cleanup)

    def get_status_snapshot(self) -> dict[str, str | int | bool]:
        """返回 OneBot 连接状态快照。"""
        ws_connected = bool(self.ws and not self.ws.closed)
        session_open = bool(self.session and not self.session.closed)

        return {
            "ws_url": self.ws_url,
            "ws_connected": ws_connected,
            "session_open": session_open,
            "self_id": self.self_id,
            "pending_actions": len(self.pending),
            "running_handler_tasks": sum(1 for task in self.handler_tasks if not task.done()),
        }

    async def listen(self, handler: Callable[[dict[str, Any]], Awaitable[None]]) -> None:
        """
        监听 OneBot 事件。

        handler 只处理 post_type=message 的消息事件。
        action API 的响应会通过 echo 分发给 pending Future。
        """
        if not self.ws:
            raise RuntimeError("OneBot WebSocket not connected")

        async for msg in self.ws:
            if msg.type == aiohttp.WSMsgType.TEXT:
                try:
                    data = json.loads(msg.data)
                except Exception:
                    print(f"[OneBot] invalid json: {msg.data}")
                    continue

                if data.get("self_id") and not self.self_id:
                    self.self_id = str(data["self_id"])
                    print(f"[OneBot] self_id: {self.self_id}")

                echo = data.get("echo")
                if echo and echo in self.pending:
                    future = self.pending[echo]
                    if not future.done():
                        if data.get("status") == "ok":
                            future.set_result(data.get("data"))
                        else:
                            future.set_exception(RuntimeError(data))
                    continue

                if data.get("post_type") == "message":
                    task = asyncio.create_task(handler(data))
                    self._track_handler_task(task)
                continue

            if msg.type in {
                aiohttp.WSMsgType.CLOSE,
                aiohttp.WSMsgType.CLOSED,
                aiohttp.WSMsgType.ERROR,
            }:
                print(
                    "[OneBot] websocket closed: "
                    f"type={msg.type}, data={msg.data}, extra={msg.extra}"
                )
                break

        if self.ws:
            print(f"[OneBot] listen loop ended: close_code={self.ws.close_code}")
