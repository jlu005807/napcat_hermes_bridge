"""
用户上传图片/文件处理模块。

目标：
1. 从 OneBot 消息段中提取图片和文件。
2. 尽量下载/保存到 data/media/incoming。
3. 把本地路径整理进 prompt，交给 Hermes。

稳定性设计：
- URL 下载使用流式写入，避免大文件一次性进入内存。
- 下载过程中超过 MAX_UPLOAD_SIZE_MB 会立即中断。
- 校验失败时删除已写入文件。
- 保存文件名加入短 UUID，避免同一秒同名文件覆盖。
"""

from __future__ import annotations

import base64
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

import httpx

from bridge.config.config import Config
from bridge.clients.onebot import OneBotClient
from bridge.utils.security import sanitize_filename, validate_existing_file


@dataclass
class SavedMedia:
    """保存后的用户媒体文件。"""

    kind: str
    original_name: str
    path: Path
    source: str


class MediaManager:
    """处理用户上传的图片/文件。"""

    def __init__(self, config: Config, onebot: OneBotClient):
        self.config = config
        self.onebot = onebot

        self.media_dir = Path(config.media_dir).resolve()
        self.incoming_dir = self.media_dir / "incoming"
        self.incoming_dir.mkdir(parents=True, exist_ok=True)

    def _refresh_dirs(self) -> None:
        """根据最新 Config 刷新媒体目录。"""
        new_media_dir = Path(self.config.media_dir).resolve()
        if new_media_dir != self.media_dir:
            self.media_dir = new_media_dir
            self.incoming_dir = self.media_dir / "incoming"

        self.incoming_dir.mkdir(parents=True, exist_ok=True)

    async def collect_from_event(self, event: dict[str, Any]) -> list[SavedMedia]:
        """从 OneBot 消息事件中收集并保存图片/文件。"""
        if not self.config.media_enabled:
            return []

        self._refresh_dirs()

        message = event.get("message")
        if not isinstance(message, list):
            return []

        saved: list[SavedMedia] = []

        for seg in message:
            if not isinstance(seg, dict):
                continue

            seg_type = seg.get("type")
            data = seg.get("data", {}) or {}

            try:
                if seg_type == "image":
                    item = await self._save_image_segment(data)
                    if item:
                        saved.append(item)

                elif seg_type == "file":
                    item = await self._save_file_segment(data)
                    if item:
                        saved.append(item)

            except Exception as exc:
                print(f"[Media] save {seg_type} failed: {exc}")

        return saved

    def build_media_prompt(self, media: list[SavedMedia]) -> str:
        """把上传文件整理成传给 Hermes 的文本说明。"""
        if not media:
            return ""

        lines = ["用户上传了以下图片/文件，bridge 已保存到本地："]

        for index, item in enumerate(media, 1):
            lines.extend(
                [
                    f"{index}. 类型：{item.kind}",
                    f"   原始文件名：{item.original_name}",
                    f"   本地路径：{item.path}",
                    f"   来源：{item.source}",
                ]
            )

        lines.extend(
            [
                "",
                "如果当前 Hermes profile 有读取本地文件或视觉处理能力，可以根据这些路径继续处理。",
                "如果需要返回生成的图片或文件，请把结果放到 ARTIFACT_DIR 目录下，并在回复中使用：",
                "[[send_image:相对路径/图片.png]]",
                "[[send_file:相对路径/文件.pdf]]",
            ]
        )

        return "\n".join(lines)

    async def _save_image_segment(self, data: dict[str, Any]) -> SavedMedia | None:
        """保存 image 消息段。"""
        original = str(data.get("file") or data.get("filename") or data.get("name") or "image")
        url = str(data.get("url") or "").strip()

        if url:
            return await self._download_url("image", url, original)

        file_value = str(data.get("file") or "").strip()

        if file_value.startswith("base64://"):
            return await self._save_base64("image", file_value.removeprefix("base64://"), original)

        if file_value.startswith("file://"):
            local_path = self._file_uri_to_local_path(file_value)
            return await self._copy_local_file("image", local_path, original)

        if file_value and Path(file_value).exists():
            return await self._copy_local_file("image", file_value, original)

        if file_value:
            try:
                info = await self.onebot.call_api("get_image", {"file": file_value}, timeout=15)
                if isinstance(info, dict):
                    path = info.get("file") or info.get("path")
                    if path and Path(str(path)).exists():
                        return await self._copy_local_file("image", str(path), original)

                    got_url = info.get("url")
                    if got_url:
                        return await self._download_url("image", str(got_url), original)
            except Exception as exc:
                print(f"[Media] get_image failed: {exc}")

        return None

    async def _save_file_segment(self, data: dict[str, Any]) -> SavedMedia | None:
        """保存 file 消息段。"""
        original = str(
            data.get("name")
            or data.get("file_name")
            or data.get("filename")
            or data.get("file")
            or "file"
        )
        url = str(data.get("url") or "").strip()

        if url:
            return await self._download_url("file", url, original)

        file_value = str(data.get("file") or data.get("file_id") or data.get("id") or "").strip()

        if file_value.startswith("base64://"):
            return await self._save_base64("file", file_value.removeprefix("base64://"), original)

        if file_value.startswith("file://"):
            local_path = self._file_uri_to_local_path(file_value)
            return await self._copy_local_file("file", local_path, original)

        if file_value and Path(file_value).exists():
            return await self._copy_local_file("file", file_value, original)

        if file_value:
            try:
                info = await self.onebot.call_api("get_file", {"file_id": file_value}, timeout=20)
                if isinstance(info, dict):
                    path = info.get("file") or info.get("path")
                    if path and Path(str(path)).exists():
                        return await self._copy_local_file("file", str(path), original)

                    got_url = info.get("url")
                    if got_url:
                        return await self._download_url("file", str(got_url), original)
            except Exception as exc:
                print(f"[Media] get_file failed: {exc}")

        return None

    async def _download_url(self, kind: str, url: str, original_name: str) -> SavedMedia:
        """从 URL 流式下载文件。"""
        ext = self._guess_ext(original_name, url)
        target = self._make_target_path(kind, original_name, ext)
        limit_bytes = self.config.max_upload_size_mb * 1024 * 1024
        written = 0

        try:
            async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
                async with client.stream("GET", url) as resp:
                    resp.raise_for_status()

                    with target.open("wb") as file:
                        async for chunk in resp.aiter_bytes():
                            written += len(chunk)
                            if written > limit_bytes:
                                raise ValueError(
                                    f"文件过大，超过 {self.config.max_upload_size_mb} MB"
                                )
                            file.write(chunk)

            self._validate_upload(target)

            return SavedMedia(kind=kind, original_name=original_name, path=target, source=url)

        except Exception:
            target.unlink(missing_ok=True)
            raise

    async def _save_base64(self, kind: str, payload: str, original_name: str) -> SavedMedia:
        """保存 base64:// 文件。"""
        ext = self._guess_ext(original_name, "")
        target = self._make_target_path(kind, original_name, ext)

        try:
            raw = base64.b64decode(payload)
            limit_bytes = self.config.max_upload_size_mb * 1024 * 1024
            if len(raw) > limit_bytes:
                raise ValueError(f"文件过大，超过 {self.config.max_upload_size_mb} MB")

            target.write_bytes(raw)
            self._validate_upload(target)

            return SavedMedia(kind=kind, original_name=original_name, path=target, source="base64")

        except Exception:
            target.unlink(missing_ok=True)
            raise

    async def _copy_local_file(self, kind: str, local_path: str, original_name: str) -> SavedMedia:
        """复制本地文件到 incoming 目录。"""
        src = Path(local_path).expanduser().resolve()
        ext = self._guess_ext(original_name or src.name, str(src))
        target = self._make_target_path(kind, original_name or src.name, ext)

        try:
            validate_existing_file(
                path=src,
                allowed_exts=self.config.allowed_upload_extensions,
                max_size_mb=self.config.max_upload_size_mb,
            )
            target.write_bytes(src.read_bytes())
            self._validate_upload(target)

            return SavedMedia(
                kind=kind,
                original_name=original_name or src.name,
                path=target,
                source=str(src),
            )

        except Exception:
            target.unlink(missing_ok=True)
            raise

    def _file_uri_to_local_path(self, file_uri: str) -> str:
        """把 file:// URI 转成本地路径（兼容 Windows / Linux）。"""
        parsed = urlparse(file_uri)
        path = unquote(parsed.path or "")

        # Windows 常见 file:///C:/path => /C:/path
        # 需要去掉前导斜杠，恢复为 C:/path。
        if len(path) >= 3 and path[0] == "/" and path[2] == ":":
            path = path[1:]

        # 兼容 file://hostname/share/path 这类 UNC 风格（保留 netloc）
        if parsed.netloc:
            if path.startswith("/"):
                return f"//{parsed.netloc}{path}"
            return f"//{parsed.netloc}/{path}"

        return path

    def _validate_upload(self, path: Path) -> None:
        """校验用户上传文件。"""
        validate_existing_file(
            path=path,
            allowed_exts=self.config.allowed_upload_extensions,
            max_size_mb=self.config.max_upload_size_mb,
        )

    def _guess_ext(self, original_name: str, source: str) -> str:
        """猜测扩展名。"""
        name_ext = Path(original_name).suffix.lower()
        if name_ext:
            return name_ext

        if source:
            parsed = urlparse(source)
            ext = Path(parsed.path).suffix.lower()
            if ext:
                return ext

        return ".bin"

    def _make_target_path(self, kind: str, original_name: str, ext: str) -> Path:
        """生成保存路径。"""
        ts = time.strftime("%Y%m%d_%H%M%S")
        uid = uuid.uuid4().hex[:8]
        safe = sanitize_filename(original_name, fallback=kind)

        if not Path(safe).suffix and ext:
            safe = safe + ext

        return self.incoming_dir / f"{ts}_{uid}_{safe}"
