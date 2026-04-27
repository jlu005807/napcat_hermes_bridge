"""
回复格式化模块。

Hermes 的输出可能带 Markdown，而 QQ 普通消息不适合复杂 Markdown。
这里做轻量清洗，避免出现大量 ```、标题符号、Markdown 链接等。
"""

from __future__ import annotations

import re


def clean_reply(text: str) -> str:
    """把 Hermes 回复清洗成更适合 QQ 阅读的纯文本。"""
    if not text:
        return ""

    text = str(text)

    # 去掉可能残留的 thinking 标签内容
    text = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE)

    # 去掉 Markdown 代码块围栏，保留代码内容本身
    text = re.sub(r"```[a-zA-Z0-9_-]*\n?", "", text)
    text = text.replace("```", "")

    # Markdown 图片和链接转普通文本
    text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r"图片：\2", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1（\2）", text)

    # 去掉标题、粗体、行内代码符号
    text = re.sub(r"^\s*#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)

    # 去掉表格过多的竖线空格，但不强行破坏内容
    text = re.sub(r"[ \t]+\n", "\n", text)

    # 压缩连续空行
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def split_long_text(text: str, max_len: int) -> list[str]:
    """
    把长文本切成多段。

    优先在空行/换行处分割；实在找不到合适位置，再硬切。
    """
    text = text.strip()
    if not text:
        return []

    if len(text) <= max_len:
        return [text]

    chunks: list[str] = []
    rest = text

    while len(rest) > max_len:
        # 优先找空行，其次找普通换行
        cut = rest.rfind("\n\n", 0, max_len)
        if cut < max_len // 2:
            cut = rest.rfind("\n", 0, max_len)
        if cut < max_len // 2:
            cut = max_len

        chunks.append(rest[:cut].strip())
        rest = rest[cut:].strip()

    if rest:
        chunks.append(rest)

    return chunks
