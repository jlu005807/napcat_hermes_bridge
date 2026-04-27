"""
消息路由模块。

职责：
1. 判断消息是否应该触发机器人。
2. 处理 /ping、/help、/profile 等命令。
3. 把普通消息转发给 Hermes。
4. 把 Hermes 回复发回 QQ。
"""

from __future__ import annotations

import asyncio
from typing import Any

from bridge.media.artifact_parser import parse_artifact_directives
from bridge.media.artifact_sender import ArtifactSender
from bridge.config.config import Config
from bridge.config.reloader import ConfigReloader
from bridge.utils.formatter import clean_reply, split_long_text
from bridge.clients.hermes import HermesClient
from bridge.media.manager import MediaManager
from bridge.core.message_parser import extract_text, is_at_bot, is_command, parse_command
from bridge.core.model_spec import format_model_help
from bridge.clients.onebot import OneBotClient
from bridge.core.profile_manager import HermesProfileManager


class MessageRouter:
    """QQ 消息路由器。"""

    def __init__(
        self,
        config: Config,
        onebot: OneBotClient,
        hermes: HermesClient,
        profile_manager: HermesProfileManager,
        config_reloader: ConfigReloader,
    ):
        self.config = config
        self.onebot = onebot
        self.hermes = hermes
        self.profile_manager = profile_manager
        self.config_reloader = config_reloader

        # 用户上传图片/文件处理器
        self.media_manager = MediaManager(config, onebot)

        # Hermes artifact 输出发送器
        self.artifact_sender = ArtifactSender(config, onebot)

        # 大部分命令只允许管理员执行。
        # 非管理员发送这些命令时，不回复“无权限”，而是把文本当作普通对话交给 Hermes。
        self.admin_only_commands = {
            "profile",
            "new",
            "reloadenv",
            "model",
        }

        # 当前版本先使用全局处理锁，避免多个 QQ 消息同时打到同一个 Hermes conversation
        self.ask_lock = asyncio.Lock()

    async def handle(self, event: dict[str, Any]) -> None:
        """处理单条 OneBot 消息事件。"""
        message_type = event.get("message_type")

        if message_type not in {"private", "group"}:
            return

        if message_type == "private" and not self.config.private_chat_enabled:
            return

        if message_type == "group" and not self.config.group_chat_enabled:
            return

        user_id = str(event.get("user_id", ""))
        group_id = str(event.get("group_id", ""))

        if not self._allowed(user_id, group_id, message_type):
            return

        # 如果配置里没写 BOT_QQ，就使用 OneBot get_login_info 获取到的 self_id
        bot_qq = self.config.bot_qq or self.onebot.self_id

        raw_message = event.get("message")
        text = extract_text(raw_message, bot_qq)

        # 群聊必须满足触发规则：@机器人 / 关键词 / 关闭 require_mention。
        # 先做触发判断，避免未触发的群消息导致媒体下载。
        if message_type == "group" and not self._triggered(event, text, bot_qq):
            return

        # 命令优先处理，不进入 Hermes，也不下载媒体。
        # 例如：/ping + 图片，只执行 /ping，避免无意义保存图片。
        if is_command(text):
            handled = await self._handle_command(event, text, user_id)
            if handled:
                return

        # 普通消息才收集用户上传的图片/文件。
        media_items = await self.media_manager.collect_from_event(event)
        media_prompt = self.media_manager.build_media_prompt(media_items)

        if not text and not media_items:
            return

        await self._ask_hermes(event, text, media_prompt)

    def _allowed(self, user_id: str, group_id: str, message_type: str) -> bool:
        """权限判断。"""
        if user_id in self.config.blocked_users:
            return False

        # 管理员默认允许私聊触发
        if self._is_admin(user_id):
            return True

        if self.config.allowed_users and user_id not in self.config.allowed_users:
            return False

        if message_type == "group":
            if self.config.allowed_groups and group_id not in self.config.allowed_groups:
                return False

        return True

    def _is_admin(self, user_id: str) -> bool:
        """判断用户是否管理员。"""
        return user_id in self.config.admins

    def _triggered(self, event: dict[str, Any], text: str, bot_qq: str) -> bool:
        """群聊触发判断。

        只有三种情况会触发：
        1. @ 机器人；
        2. 文本包含关键词；
        3. REQUIRE_MENTION=false。
        """
        raw_message = event.get("message")

        if is_at_bot(raw_message, bot_qq):
            return True

        lowered = text.lower()
        for keyword in self.config.keywords:
            if keyword.lower() in lowered:
                return True

        # 如果关闭 require_mention，则群里所有消息都触发
        if not self.config.require_mention:
            return True

        return False

    async def _handle_command(self, event: dict[str, Any], text: str, user_id: str) -> bool:
        """处理命令消息。"""
        cmd, args = parse_command(text)

        # 管理命令只允许管理员执行。
        # 非管理员发送 /profile、/model 等内容时，返回 False，
        # 外层会把它当作普通聊天文本发送给 Hermes。
        if cmd in self.admin_only_commands and not self._is_admin(user_id):
            return False

        if cmd == "ping":
            await self._handle_ping(event)
            return True

        if cmd == "help":
            await self._send_help(event)
            return True

        if cmd == "status":
            await self._send_status(event)
            return True

        if cmd == "new":
            await self._handle_new_conversation(event, user_id)
            return True

        if cmd == "profile":
            await self._handle_profile_command(event, args, user_id)
            return True

        if cmd == "reloadenv":
            await self._handle_reloadenv(event, user_id)
            return True

        if cmd == "model":
            await self._handle_model_command(event, args, user_id)
            return True

        return False

    async def _handle_ping(self, event: dict[str, Any]) -> None:
        """
        分层连通性检查。

        /ping 能进入这个函数，说明：
        QQ -> NapCat -> bridge 这一段已经成功。

        接下来额外检查：
        1. bridge -> NapCat action API
        2. bridge -> Hermes API Server
        """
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

        if not hermes_ok:
            lines.extend(
                [
                    "",
                    "Hermes 检查建议：",
                    "1. 确认 Hermes gateway 是否启动",
                    "2. 确认当前 profile 是否存在",
                    "3. 检查 HERMES_PORT 是否正确",
                    "4. 检查 HERMES_API_KEY 是否匹配 API_SERVER_KEY",
                    "5. 检查端口是否被其他进程占用",
                ]
            )

        if not napcat_ok:
            lines.extend(
                [
                    "",
                    "NapCat 检查建议：",
                    "1. 确认 NapCat OneBot WebSocket 已开启",
                    "2. 检查 ONEBOT_ACCESS_TOKEN 是否正确",
                    "3. 检查 NapCat 是否仍然登录 QQ",
                    "4. 检查 OneBot 是否允许 action 调用",
                ]
            )

        await self.onebot.send_reply(event, "\n".join(lines))


    async def _handle_reloadenv(self, event: dict[str, Any], user_id: str) -> None:
        """手动重载 .env，仅管理员可用。"""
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
            lines.extend(["", "提示："])
            lines.extend(f"- {item}" for item in result.warnings)

        await self.onebot.send_reply(event, "\n".join(lines))


    async def _send_help(self, event: dict[str, Any]) -> None:
        """发送帮助信息。"""
        current = self.profile_manager.get_current_profile()

        text = "\n".join(
            [
                f"{self.config.bot_name} 可用命令：",
                "/ping - 分层连通性测试：Bridge / NapCat / Hermes",
                "/help - 查看帮助",
                "/status - 查看当前系统状态、profile 和 model",
                "/new - 为当前 profile 开启新会话，仅管理员可用",
                "/profile - 查看当前 Hermes profile",
                "/profile list - 查看可切换 profile",
                "/profile use <name> - 切换 Hermes profile，仅管理员可用",
                "/profile restart - 重启当前 Hermes profile，仅管理员可用",
                "/model - 显示当前 Model 和可用选项，仅管理员可用",
                "/model list - 查看 Hermes 可用模型列表",
                "/model <模型名> - 切换当前 profile 的 Model，仅管理员可用",
                "/model reset - 恢复当前 profile 的默认 Model，仅管理员可用",
                "/reloadenv - 手动重载 .env，仅管理员可用",
                "",
                f"当前 profile：{current}",
                "群聊中默认需要 @机器人 或包含关键词才会触发。",
                "Hermes 可通过 [[send_image:path]] / [[send_file:path]] 发送 artifact。",
            ]
        )

        await self.onebot.send_reply(event, text)

    async def _send_status(self, event: dict[str, Any]) -> None:
        """发送精简运行状态。

        只返回排查最常用的信息：
        - 系统整体是否正常；
        - 当前 profile；
        - 当前 model；
        - 当前 conversation；
        - Hermes gateway 是否运行；
        - OneBot 是否连接。
        """
        status = self.profile_manager.get_status()
        conversation = self.profile_manager.get_conversation_name()
        model = self.profile_manager.get_model_name()
        onebot_status = self.onebot.get_status_snapshot()

        hermes_ok = bool(status.process_running or not status.managed)
        onebot_ok = bool(onebot_status["ws_connected"])
        system_ok = hermes_ok and onebot_ok

        lines = [
            "📊 当前状态",
            "",
            f"系统状态：{'✅ 正常' if system_ok else '⚠️ 异常'}",
            "",
            "Hermes：",
            f"- profile：{status.current_profile}",
            f"- model：{model}",
            f"- conversation：{conversation}",
            f"- gateway_running：{status.process_running}",
            "",
            "OneBot / NapCat：",
            f"- connected：{onebot_status['ws_connected']}",
            f"- self_id：{onebot_status['self_id'] or '未知'}",
        ]

        if not system_ok:
            lines.extend(
                [
                    "",
                    "建议：",
                    "1. 先执行 /ping 查看分层连通性",
                    "2. Hermes 异常时可尝试 /profile restart",
                    "3. OneBot 异常时检查 NapCat WebSocket",
                ]
            )

        await self.onebot.send_reply(event, "\n".join(lines))

    async def _handle_new_conversation(self, event: dict[str, Any], user_id: str) -> None:
        """处理 /new，新建当前 profile 的全局会话。"""
        if not self._is_admin(user_id):
            await self.onebot.send_reply(event, "只有管理员可以重置 Hermes 会话。")
            return

        if self.ask_lock.locked():
            await self.onebot.send_reply(event, "当前正在处理消息，请稍后再重置会话。")
            return

        result = await self.profile_manager.new_conversation()
        await self.onebot.send_reply(event, result)

    async def _handle_model_command(
        self,
        event: dict[str, Any],
        args: list[str],
        user_id: str,
    ) -> None:
        """处理 /model 命令。

        /model
            从 Hermes /v1/models 获取可用模型，显示当前模型和可选列表

        /model <model>
            用 Hermes /v1/models 验证模型名，通过后切换当前 profile 的模型
        """
        profile = self.profile_manager.get_current_profile()
        active_model = self.profile_manager.get_active_model(profile)

        if not args or args[0].lower() in {"list", "ls", "help"}:
            # ---- 查看模型列表 ----
            lines = [
                f"当前 profile：{profile}",
                f"当前 Model：{active_model}",
                "",
            ]

            try:
                remote_models = await self.hermes.list_models()
                if remote_models:
                    lines.append("Hermes /v1/models 可用模型：")
                    lines.extend(f"- {item}" for item in remote_models)
                else:
                    lines.append("Hermes /v1/models 返回空列表")
            except Exception as exc:
                lines.append(f"读取 Hermes /v1/models 失败：{exc}")

            lines.extend(["", format_model_help()])
            await self.onebot.send_reply(event, "\n".join(lines))
            return

        # ---- 切换模型 ----
        if not self.config.model_switch_enabled:
            await self.onebot.send_reply(
                event, "当前 MODEL_SWITCH_ENABLED=false，模型切换已禁用。"
            )
            return

        model = args[0].strip()

        # /model reset — 恢复当前 profile 的默认模型
        if model.lower() in {"reset", "default"}:
            try:
                result = await self.profile_manager.reset_model()
                # 清除缓存，下次 /model 会重新拉取
                self.hermes.invalidate_model_cache()
                await self.onebot.send_reply(event, result)
            except Exception as exc:
                await self.onebot.send_reply(event, f"恢复默认模型失败：{exc}")
            return

        # 用 Hermes /v1/models 验证模型是否存在
        try:
            remote_models = await self.hermes.list_models()
        except Exception as exc:
            await self.onebot.send_reply(
                event, f"无法连接 Hermes 验证模型：{exc}"
            )
            return

        if remote_models and model not in remote_models:
            await self.onebot.send_reply(
                event,
                f"模型 {model} 不在 Hermes 可用列表中。\n"
                f"可用模型：{', '.join(remote_models)}"
            )
            return

        try:
            result = await self.profile_manager.switch_model(model)
            await self.onebot.send_reply(event, result)
        except Exception as exc:
            await self.onebot.send_reply(event, f"切换模型失败：{exc}")


    async def _handle_profile_command(
        self,
        event: dict[str, Any],
        args: list[str],
        user_id: str,
    ) -> None:
        """处理 /profile 相关命令。"""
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

    async def _ask_hermes(self, event: dict[str, Any], text: str, media_prompt: str = "") -> None:
        """把普通消息转发给 Hermes，并回复 QQ。"""
        if self.ask_lock.locked() and self.config.reject_when_busy:
            await self.onebot.send_reply(event, "我正在处理上一条消息，稍等一下。")
            return

        async with self.ask_lock:
            try:
                prompt = self._build_prompt(event, text, media_prompt)
                raw_reply = await self.hermes.ask(prompt)

                # 先解析 artifact 指令，再清洗普通文本
                text_reply, directives = parse_artifact_directives(raw_reply)
                reply = clean_reply(text_reply)

                # 先发送普通文本，再发送图片/文件 artifact
                if reply:
                    chunks = split_long_text(reply, self.config.max_reply_length)

                    for index, chunk in enumerate(chunks):
                        await self.onebot.send_reply(event, chunk)

                        # 多段消息之间稍微等一下，减少 QQ 风控和刷屏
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
        """把媒体说明包装成 prompt 片段。"""
        if not media_prompt:
            return ""
        return f"{media_prompt}\n\n"

    def _build_prompt(self, event: dict[str, Any], text: str, media_prompt: str = "") -> str:
        """
        构造传给 Hermes 的提示词。

        注意：人格、长期行为规则仍然应该写在当前 Hermes profile 的 SOUL.md。
        这里仅补充 QQ 场景上下文。
        """
        message_type = event.get("message_type")
        user_id = str(event.get("user_id", ""))
        group_id = str(event.get("group_id", ""))

        sender = event.get("sender", {}) or {}
        nickname = sender.get("card") or sender.get("nickname") or user_id

        current_profile = self.profile_manager.get_current_profile()

        if message_type == "group":
            return (
                f"当前 Hermes profile：{current_profile}\n"
                f"你现在通过 QQ 群聊与用户交流。\n"
                f"群号：{group_id}\n"
                f"发送者：{nickname}({user_id})\n"
                f"请优先使用中文，回答简洁自然，适合 QQ 聊天场景。\n\n"
                f"{self._media_prompt_block(media_prompt)}"
                f"用户消息：{text or '[用户只上传了图片/文件，没有附加文字]'}"
            )

        return (
            f"当前 Hermes profile：{current_profile}\n"
            f"你现在通过 QQ 私聊与用户交流。\n"
            f"发送者：{nickname}({user_id})\n"
            f"请优先使用中文，回答简洁自然，适合 QQ 聊天场景。\n\n"
            f"{self._media_prompt_block(media_prompt)}"
            f"用户消息：{text or '[用户只上传了图片/文件，没有附加文字]'}"
        )
