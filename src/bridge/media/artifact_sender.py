"""
Artifact 发送模块。

负责执行 Hermes 输出的：

[[send_image:path]]
[[send_file:path]]

安全原则：
1. 只允许发送 ARTIFACT_DIR 目录下的文件。
2. 禁止路径穿越。
3. 禁止发送敏感文件名。
4. 限制文件扩展名和大小。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from bridge.clients.onebot import OneBotClient
from bridge.config.config import Config
from bridge.media.artifact_parser import ArtifactDirective
from bridge.utils.security import safe_join, validate_existing_file


class ArtifactSender:
    """发送 Hermes artifact 到 QQ。"""

    def __init__(self, config: Config, onebot: OneBotClient):
        self.config = config
        self.onebot = onebot
        self.artifact_dir = Path(config.artifact_dir).resolve()
        self.artifact_dir.mkdir(parents=True, exist_ok=True)

    def _refresh_dirs(self) -> None:
        """根据最新 Config 刷新 artifact 目录。

        这样 ARTIFACT_DIR 热重载后，send_image/send_file 会立即使用新目录。
        """
        new_artifact_dir = Path(self.config.artifact_dir).resolve()
        if new_artifact_dir != self.artifact_dir:
            self.artifact_dir = new_artifact_dir

        self.artifact_dir.mkdir(parents=True, exist_ok=True)

    async def send_directives(
        self,
        event: dict[str, Any],
        directives: list[ArtifactDirective],
    ) -> list[str]:
        """
        执行 artifact 指令。

        返回发送结果文本，用于在 QQ 中提示成功/失败。
        """
        self._refresh_dirs()

        results: list[str] = []

        for directive in directives:
            try:
                if directive.kind == "send_image":
                    await self.send_image(event, directive.path)
                    results.append(f"✅ 已发送图片：{Path(directive.path).name}")

                elif directive.kind == "send_file":
                    await self.send_file(event, directive.path)
                    results.append(f"✅ 已发送文件：{Path(directive.path).name}")

                else:
                    results.append(f"⚠️ 未知 artifact 指令：{directive.kind}")

            except Exception as exc:
                results.append(
                    f"❌ artifact 发送失败：{directive.kind}:{directive.path}，" f"原因：{exc}"
                )

        return results

    async def send_image(self, event: dict[str, Any], path_text: str) -> None:
        """发送图片消息。"""
        path = safe_join(self.artifact_dir, path_text)
        path = validate_existing_file(
            path=path,
            allowed_exts=self.config.allowed_image_extensions,
            max_size_mb=self.config.max_artifact_size_mb,
        )

        message = [
            {
                "type": "image",
                "data": {
                    "file": f"file://{path}",
                },
            }
        ]

        await self.onebot.send_segments_reply(event, message)

    async def send_file(self, event: dict[str, Any], path_text: str) -> None:
        """发送文件。群聊用 upload_group_file，私聊用 upload_private_file。"""
        path = safe_join(self.artifact_dir, path_text)
        path = validate_existing_file(
            path=path,
            allowed_exts=self.config.allowed_file_extensions,
            max_size_mb=self.config.max_artifact_size_mb,
        )

        message_type = event.get("message_type")
        name = path.name

        if message_type == "group":
            await self.onebot.upload_group_file(
                group_id=str(event["group_id"]),
                file_path=str(path),
                name=name,
            )

        elif message_type == "private":
            await self.onebot.upload_private_file(
                user_id=str(event["user_id"]),
                file_path=str(path),
                name=name,
            )

        else:
            raise ValueError(f"不支持的消息类型：{message_type}")
