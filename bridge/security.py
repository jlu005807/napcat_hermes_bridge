"""
安全校验模块。

这里主要防止两类风险：
1. 用户上传危险文件或超大文件。
2. Hermes 被提示注入后，诱导 bridge 发送 ~/.hermes/.env 等敏感文件。
"""

from __future__ import annotations

import os
import re
from pathlib import Path


SENSITIVE_NAME_PATTERNS = [
    r"\.env$",
    r"auth\.json$",
    r"credentials?\.json$",
    r"tokens?\.json$",
    r".*secret.*",
    r".*password.*",
    r".*passwd.*",
    r".*api[_-]?key.*",
    r".*private.*",
    r"id_rsa.*",
    r"id_ed25519.*",
    r".*\.pem$",
    r".*\.key$",
    r".*\.p12$",
    r".*\.pfx$",
]


def normalize_ext_set(exts: set[str]) -> set[str]:
    """把扩展名集合统一成小写，并保证带点。"""
    result: set[str] = set()
    for ext in exts:
        ext = ext.strip().lower()
        if not ext:
            continue
        if not ext.startswith("."):
            ext = "." + ext
        result.add(ext)
    return result


def is_sensitive_filename(path: Path) -> bool:
    """判断文件名是否像敏感文件。"""
    name = path.name.lower()
    return any(re.fullmatch(pattern, name) for pattern in SENSITIVE_NAME_PATTERNS)


def safe_join(base_dir: Path, user_path: str) -> Path:
    """
    把用户给出的路径安全地限制在 base_dir 内。

    允许：
    - 相对路径：result.png
    - 子目录路径：images/result.png
    - 已经位于 base_dir 内的绝对路径

    禁止：
    - ../ 路径穿越
    - 指向 base_dir 外的绝对路径
    """
    base = base_dir.resolve()

    candidate = Path(user_path).expanduser()
    if not candidate.is_absolute():
        candidate = base / candidate

    resolved = candidate.resolve()

    if os.path.commonpath([str(base), str(resolved)]) != str(base):
        raise ValueError(f"路径不在允许目录内：{resolved}")

    return resolved


def validate_existing_file(
    path: Path,
    allowed_exts: set[str],
    max_size_mb: int,
) -> Path:
    """校验已存在文件的扩展名、大小和敏感文件名。"""
    path = path.resolve()

    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"文件不存在：{path}")

    if is_sensitive_filename(path):
        raise ValueError(f"拒绝处理疑似敏感文件：{path.name}")

    allowed = normalize_ext_set(allowed_exts)
    ext = path.suffix.lower()

    if allowed and ext not in allowed:
        raise ValueError(f"不允许的文件类型：{ext}")

    size = path.stat().st_size
    limit = max_size_mb * 1024 * 1024
    if size > limit:
        raise ValueError(f"文件过大：{size} bytes，限制 {max_size_mb} MB")

    return path


def sanitize_filename(name: str, fallback: str = "file") -> str:
    """清理文件名，避免特殊字符和路径分隔符。"""
    name = Path(name or fallback).name
    name = re.sub(r"[^\w\u4e00-\u9fff.\-]+", "_", name, flags=re.UNICODE)
    name = name.strip("._ ")
    return name or fallback
