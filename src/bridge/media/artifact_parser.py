"""
Artifact 指令解析模块。

Hermes 可以在回复里输出以下指令：

[[send_image:path]]
[[send_file:path]]

bridge 会解析这些指令，发送对应图片/文件到 QQ，并从文本回复中移除这些指令。
"""

from __future__ import annotations

import re
from dataclasses import dataclass


DIRECTIVE_PATTERN = re.compile(
    r"\[\[\s*(send_image|send_file)\s*:\s*([^\]]+?)\s*\]\]",
    re.IGNORECASE,
)


@dataclass
class ArtifactDirective:
    """Hermes 输出的 artifact 发送指令。"""

    kind: str
    path: str


def parse_artifact_directives(text: str) -> tuple[str, list[ArtifactDirective]]:
    """
    解析回复中的 artifact 指令。

    返回：
    - cleaned_text：移除指令后的文本
    - directives：待发送 artifact 列表
    """
    directives: list[ArtifactDirective] = []

    def repl(match: re.Match) -> str:
        kind = match.group(1).strip().lower()
        path = match.group(2).strip().strip('"').strip("'")
        directives.append(ArtifactDirective(kind=kind, path=path))
        return ""

    cleaned = DIRECTIVE_PATTERN.sub(repl, text or "")
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()

    return cleaned, directives
