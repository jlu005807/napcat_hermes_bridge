"""
OneBot 消息解析模块。

NapCat 建议把 messagePostFormat 设置为 array。
这样收到的 message 是 OneBot 消息段数组，方便判断 @、图片、文本等。
"""

from __future__ import annotations

from typing import Any


def extract_text(message: Any, bot_qq: str = "") -> str:
    """
    从 OneBot 消息中提取纯文本。

    - text 段：直接拼接
    - at 段：如果 @ 的是机器人自己，则过滤掉
    - 图片/语音/视频/文件：先用占位符表示
    """
    if isinstance(message, str):
        return message.strip()

    if not isinstance(message, list):
        return ""

    parts: list[str] = []

    for seg in message:
        if not isinstance(seg, dict):
            continue

        seg_type = seg.get("type")
        data = seg.get("data", {}) or {}

        if seg_type == "text":
            parts.append(str(data.get("text", "")))

        elif seg_type == "at":
            qq = str(data.get("qq", ""))
            if bot_qq and qq == bot_qq:
                # 群聊里 @机器人 只用于触发，不需要放进用户问题
                continue
            parts.append(f"@{qq}")

        elif seg_type == "image":
            parts.append("[图片]")

        elif seg_type == "record":
            parts.append("[语音]")

        elif seg_type == "video":
            parts.append("[视频]")

        elif seg_type == "file":
            parts.append("[文件]")

        elif seg_type == "reply":
            parts.append("[引用消息]")

        elif seg_type == "forward":
            parts.append("[合并转发]")

    return "".join(parts).strip()


def is_at_bot(message: Any, bot_qq: str) -> bool:
    """判断消息是否 @ 了机器人。"""
    if not bot_qq or not isinstance(message, list):
        return False

    for seg in message:
        if not isinstance(seg, dict):
            continue
        if seg.get("type") != "at":
            continue

        qq = str((seg.get("data") or {}).get("qq", ""))
        if qq == bot_qq:
            return True

    return False


def is_command(text: str) -> bool:
    """判断是否为命令。命令统一使用 / 开头。"""
    return text.strip().startswith("/")


def parse_command(text: str) -> tuple[str, list[str]]:
    """
    解析命令。

    示例：
    /profile use coder
    返回：
    ("profile", ["use", "coder"])
    """
    parts = text.strip().split()
    if not parts:
        return "", []

    cmd = parts[0]
    if cmd.startswith("/"):
        cmd = cmd[1:]

    return cmd.lower(), parts[1:]
