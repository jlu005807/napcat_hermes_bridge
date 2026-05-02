"""
消息路由模块。

职责：
1. 判断消息是否应该触发机器人。
2. 处理 /ping、/help、/profile 等命令。
3. 把普通消息转发给 Hermes（维持 per-conversation 会话链）。
4. 把 Hermes 回复发回 QQ。
"""

from __future__ import annotations

import asyncio
import json
from collections import deque
from pathlib import Path
from typing import Any

from bridge.clients.hermes import HermesClient
from bridge.clients.onebot import OneBotClient
from bridge.config.config import Config
from bridge.config.reloader import ConfigReloader
from bridge.core.message_parser import extract_text, is_at_bot, is_command, parse_command
from bridge.core.profile_manager import HermesProfileManager
from bridge.media.artifact_parser import parse_artifact_directives
from bridge.media.artifact_sender import ArtifactSender
from bridge.media.manager import MediaManager
from bridge.utils.formatter import clean_reply, split_long_text


class MessageDeduplicator:
    """跨 OneBot 重连持久化的消息去重器。

    问题：OneBot WebSocket 断线重连时，NapCat 会重放最近的消息。
    如果去重集合只存在内存中，每次重连都会清空，导致重放消息被重复处理。
    解决：将最近的 message_id 持久化到磁盘，重连时加载恢复。
    """

    def __init__(self, path: str = "data/seen_messages.json", maxlen: int = 2048):
        self._path = Path(path)
        self._maxlen = maxlen
        self._ids: deque[str] = deque(maxlen=maxlen)
        self._set: set[str] = set()
        self._load()

    def _load(self) -> None:
        try:
            if not self._path.exists():
                return
            data = json.loads(self._path.read_text("utf-8"))
            if isinstance(data, list):
                for mid in data[-self._maxlen:]:
                    self._ids.append(mid)
                    self._set.add(mid)
        except Exception:
            pass  # corrupted file, start fresh

    def _save(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(
                json.dumps(list(self._ids), ensure_ascii=False), "utf-8"
            )
        except Exception:
            pass

    def is_seen(self, message_id: str | None) -> bool:
        """检查消息是否已处理过。返回 True 表示应跳过。"""
        if message_id is None:
            return False
        if message_id in self._set:
            return True
        # 新消息：记录并持久化
        if len(self._ids) == self._maxlen:
            old = self._ids[0]
            self._set.discard(old)
        self._ids.append(message_id)
        self._set.add(message_id)
        # 每 50 条消息持久化一次，避免频繁 IO
        if len(self._ids) % 50 == 0:
            self._save()
        return False

    def flush(self) -> None:
        """关闭前持久化。"""
        self._save()


class MessageRouter:
    """QQ 消息路由器。"""

    def __init__(
        self,
        config: Config,
        onebot: OneBotClient,
        hermes: HermesClient,
        profile_manager: HermesProfileManager,
        config_reloader: ConfigReloader,
        deduplicator: MessageDeduplicator | None = None,
    ):
        self.config = config
        self.onebot = onebot
        self.hermes = hermes
        self.profile_manager = profile_manager
        self.config_reloader = config_reloader

        self.media_manager = MediaManager(config, onebot)
        self.artifact_sender = ArtifactSender(config, onebot)

        # 管理命令只允许管理员执行。
        # 非管理员发送时返回 False，当作普通对话交给 Hermes。
        self.admin_only_commands = {
            "profile",
            "reloadenv",
        }

        # API Server 模式下，bridge 只对会影响会话链的命令做映射。
        self.gateway_native_commands = {"new", "reset", "help"}

        self.ask_lock = asyncio.Lock()

        # 消息去重：使用持久化的 deduplicator，跨重连保持状态
        self._dedup = deduplicator or MessageDeduplicator()

    async def handle(self, event: dict[str, Any]) -> None:
        message_type = event.get("message_type")
        if message_type not in {"private", "group"}:
            return
        if message_type == "private" and not self.config.private_chat_enabled:
            return
        if message_type == "group" and not self.config.group_chat_enabled:
            return

        user_id = str(event.get("user_id", ""))
        group_id = str(event.get("group_id", ""))

        # 过滤机器人自身消息，避免回环
        bot_qq = str(self.config.bot_qq or self.onebot.self_id or "")
        if bot_qq and user_id == bot_qq:
            return

        # 基于 message_id 去重，避免重复投递造成会话/消息翻倍
        message_id_raw = event.get("message_id")
        if message_id_raw is not None:
            message_id = str(message_id_raw)
            if self._dedup.is_seen(message_id):
                return

        if not self._allowed(user_id, group_id, message_type):
            return

        bot_qq = self.config.bot_qq or self.onebot.self_id
        raw_message = event.get("message")
        text = extract_text(raw_message, bot_qq)

        if message_type == "group" and not self._triggered(event, text, bot_qq):
            return

        if is_command(text):
            handled = await self._handle_command(event, text, user_id, group_id)
            if handled:
                return

        media_items = await self.media_manager.collect_from_event(event)
        media_prompt = self.media_manager.build_media_prompt(media_items)

        if not text and not media_items:
            return

        await self._ask_hermes(event, text, user_id, group_id, media_prompt)

    def _allowed(self, user_id: str, group_id: str, message_type: str) -> bool:
        if user_id in self.config.blocked_users:
            return False
        if self._is_admin(user_id):
            return True
        if self.config.allowed_users and user_id not in self.config.allowed_users:
            return False
        if message_type == "group":
            if self.config.allowed_groups and group_id not in self.config.allowed_groups:
                return False
        return True

    def _is_admin(self, user_id: str) -> bool:
        return user_id in self.config.admins

    def _triggered(self, event: dict[str, Any], text: str, bot_qq: str) -> bool:
        raw_message = event.get("message")
        if is_at_bot(raw_message, bot_qq):
            return True
        lowered = text.lower()
        for keyword in self.config.keywords:
            if keyword.lower() in lowered:
                return True
        if not self.config.require_mention:
            return True
        return False

    async def _handle_command(
        self, event: dict[str, Any], text: str, user_id: str, group_id: str
    ) -> bool:
        cmd, args = parse_command(text)

        if cmd in self.admin_only_commands and not self._is_admin(user_id):
            return False

        if cmd == "ping":
            await self._handle_ping(event)
            return True

        if cmd in {"new", "reset"}:
            await self._handle_new_command(event, user_id, group_id)
            return True

        if cmd == "profile":
            await self._handle_profile_command(event, args, user_id)
            return True

        if cmd == "reloadenv":
            await self._handle_reloadenv(event, user_id)
            return True

        # /help 等 Gateway 命令如果没有桥接侧等价实现，仍作为普通文本进入 Hermes。
        # 注意：API Server 不会执行 BasePlatformAdapter/GatewayRunner 的 slash command 分发。

        # 未知命令：作为普通文本交给 Hermes
        return False

    async def _handle_ping(self, event: dict[str, Any]) -> None:
        napcat_ok, napcat_msg = await self.onebot.ping()
        hermes_ok, hermes_msg = await self.hermes.ping()

        if napcat_ok and hermes_ok:
            title = "✅ 完全连通"
        else:
            title = "⚠️ 部分连通"

        lines = [
            title,
            "",
            "Bridge: ✅ OK - 已收到 QQ 消息",
            f"NapCat: {'✅ OK' if napcat_ok else '❌ FAIL'} - {napcat_msg}",
            f"Hermes: {'✅ OK' if hermes_ok else '❌ FAIL'} - {hermes_msg}",
            "",
            f"Hermes 地址：{self.config.hermes_base_url}",
        ]

        await self.onebot.send_reply(event, "\n".join(lines))

    async def _handle_reloadenv(self, event: dict[str, Any], user_id: str) -> None:
        if not self._is_admin(user_id):
            await self.onebot.send_reply(event, "只有管理员可以重载 .env。")
            return

        result = await self.config_reloader.reload_now()

        if not result.ok:
            await self.onebot.send_reply(event, f"❌ .env 重载失败：{result.error}")
            return

        if result.changed_fields:
            changed_text = "\n".join(f"- {name}" for name in result.changed_fields)
        else:
            changed_text = "无变化"

        lines = [
            "✅ .env 已重载",
            "",
            f"配置文件：{self.config.env_file}",
            "变化字段：",
            changed_text,
        ]

        if result.warnings:
            lines.extend(["\n提示："])
            lines.extend(f"- {item}" for item in result.warnings)

        await self.onebot.send_reply(event, "\n".join(lines))

    async def _handle_new_command(
        self,
        event: dict[str, Any],
        user_id: str,
        group_id: str,
    ) -> None:
        """处理 /new 与 /reset：开启一条新的 Hermes API conversation 链。"""
        if self.ask_lock.locked():
            await self.onebot.send_reply(event, "当前正在处理消息，请稍后再开启新会话。")
            return

        conv_key = HermesProfileManager.make_conversation_key(user_id, group_id)
        result = await self.profile_manager.new_conversation(conv_key)
        conversation = self.profile_manager.make_api_conversation_name(conv_key)
        await self.onebot.send_reply(event, f"{result}\nconversation: {conversation}")

    async def _handle_profile_command(
        self,
        event: dict[str, Any],
        args: list[str],
        user_id: str,
    ) -> None:
        if not args:
            current = self.profile_manager.get_current_profile()
            await self.onebot.send_reply(event, f"当前 Hermes profile：{current}")
            return

        sub = args[0].lower()

        if sub == "list":
            profiles = self.profile_manager.list_profiles()
            await self.onebot.send_reply(
                event,
                "可用 Hermes profile：\n" + "\n".join(f"- {p}" for p in profiles),
            )
            return

        if sub in {"use", "switch", "set"}:
            if not self._is_admin(user_id):
                await self.onebot.send_reply(event, "只有管理员可以切换 Hermes profile。")
                return

            if len(args) < 2:
                await self.onebot.send_reply(event, "用法：/profile use <profile_name>")
                return

            if self.ask_lock.locked():
                await self.onebot.send_reply(event, "当前正在处理消息，请稍后再切换 profile。")
                return

            target_profile = args[1]
            await self.onebot.send_reply(event, f"正在切换到 Hermes profile：{target_profile}")

            try:
                result = await self.profile_manager.switch(target_profile)
                await self.onebot.send_reply(event, result)
            except Exception as exc:
                await self.onebot.send_reply(event, f"切换失败：{exc}")

            return

        if sub == "restart":
            if not self._is_admin(user_id):
                await self.onebot.send_reply(event, "只有管理员可以重启 Hermes profile。")
                return

            if self.ask_lock.locked():
                await self.onebot.send_reply(event, "当前正在处理消息，请稍后再重启。")
                return

            await self.onebot.send_reply(event, "正在重启当前 Hermes profile...")

            try:
                result = await self.profile_manager.restart()
                await self.onebot.send_reply(event, result)
            except Exception as exc:
                await self.onebot.send_reply(event, f"重启失败：{exc}")

            return

        await self.onebot.send_reply(
            event,
            "未知 profile 命令。\n用法：/profile list 或 /profile use <name>",
        )

    async def _ask_hermes(
        self,
        event: dict[str, Any],
        text: str,
        user_id: str,
        group_id: str,
        media_prompt: str = "",
    ) -> None:
        if self.ask_lock.locked() and self.config.reject_when_busy:
            await self.onebot.send_reply(event, "我正在处理上一条消息，稍等一下。")
            return

        conv_key = HermesProfileManager.make_conversation_key(user_id, group_id)

        async with self.ask_lock:
            try:
                prompt = self._build_prompt(event, text, media_prompt)
                prev_id = self.profile_manager.state.get_previous_response_id(conv_key)
                conversation = self.profile_manager.make_api_conversation_name(conv_key)

                raw_reply, response_id = await self.hermes.ask(
                    prompt,
                    previous_response_id=prev_id,
                    conversation=conversation,
                )

                # 保存新的 response_id 以维持会话链
                if response_id:
                    await self.profile_manager.state.set_previous_response_id(conv_key, response_id)
                else:
                    print(
                        f"[Router] WARN: Hermes response missing response_id, "
                        f"conv_key={conv_key}, conversation={conversation}"
                    )

                text_reply, directives = parse_artifact_directives(raw_reply)
                reply = clean_reply(text_reply)

                if reply:
                    chunks = split_long_text(reply, self.config.max_reply_length)
                    for index, chunk in enumerate(chunks):
                        await self.onebot.send_reply(event, chunk)
                        if index < len(chunks) - 1 and self.config.send_interval_ms > 0:
                            await asyncio.sleep(self.config.send_interval_ms / 1000)

                if directives:
                    results = await self.artifact_sender.send_directives(event, directives)
                    if results:
                        await self.onebot.send_reply(event, "\n".join(results))

                if not reply and not directives:
                    await self.onebot.send_reply(event, "Hermes 没有返回有效文本。")

            except Exception as exc:
                await self.onebot.send_reply(event, f"调用 Hermes 失败：{exc}")

    def _media_prompt_block(self, media_prompt: str) -> str:
        if not media_prompt:
            return ""
        return f"{media_prompt}\n\n"

    def _build_prompt(self, event: dict[str, Any], text: str, media_prompt: str = "") -> str:
        message_type = event.get("message_type")
        user_id = str(event.get("user_id", ""))
        group_id = str(event.get("group_id", ""))

        sender = event.get("sender", {}) or {}
        nickname = sender.get("card") or sender.get("nickname") or user_id

        current_profile = self.profile_manager.get_current_profile()

        # 优先使用自定义前缀模板，否则使用默认模板
        if self.config.prompt_context_prefix:
            context = self.config.prompt_context_prefix.format(
                message_type=message_type or "",
                user_id=user_id,
                group_id=group_id,
                nickname=nickname,
                profile=current_profile,
            )
        elif message_type == "group":
            context = (
                f"你现在通过 QQ 群聊与用户交流。\n"
                f"群号：{group_id}\n"
                f"发送者：{nickname}({user_id})\n"
                f"请优先使用中文，回答简洁自然，适合 QQ 聊天场景。\n\n"
            )
        else:
            context = (
                f"你现在通过 QQ 私聊与用户交流。\n"
                f"发送者：{nickname}({user_id})\n"
                f"请优先使用中文，回答简洁自然，适合 QQ 聊天场景。\n\n"
            )

        return (
            f"{context}"
            f"{self._media_prompt_block(media_prompt)}"
            f"用户消息：{text or '[用户只上传了图片/文件，没有附加文字]'}"
        )
