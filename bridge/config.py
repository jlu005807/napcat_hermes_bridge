"""
配置读取模块。

本项目使用 .env 管理本地配置。
注意：
1. .env 里可能有 API Key，不能提交到 Git。
2. .env.example 是示例文件，可以提交。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from dotenv import load_dotenv


def str_to_bool(value: str | None, default: bool = False) -> bool:
    """把环境变量字符串转换为 bool。"""
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def split_set(value: str | None) -> set[str]:
    """把逗号分隔的环境变量转换为 set。支持中文逗号。"""
    if not value:
        return set()
    return {
        item.strip()
        for item in value.replace("，", ",").split(",")
        if item.strip()
    }


@dataclass(frozen=True)
class Config:
    """全局配置对象。"""

    # NapCat / OneBot
    onebot_ws_url: str
    onebot_access_token: str

    # Hermes gateway
    hermes_cmd: str
    hermes_host: str
    hermes_port: int
    hermes_base_url: str
    hermes_api_key: str
    manage_hermes_process: bool
    hermes_startup_timeout: int

    # Hermes profile
    default_profile: str
    default_profile_model: str
    allowed_profiles: set[str]
    conversation_prefix: str

    # QQ bot
    bot_qq: str
    bot_name: str

    # 权限
    admins: set[str]
    allowed_users: set[str]
    allowed_groups: set[str]
    blocked_users: set[str]

    # 触发规则
    require_mention: bool
    keywords: set[str]
    private_chat_enabled: bool
    group_chat_enabled: bool

    # 回复与请求
    max_reply_length: int
    send_interval_ms: int
    request_timeout: int
    reject_when_busy: bool

    # 健康检查
    health_server_enabled: bool
    health_host: str
    health_port: int

    # 图片/文件输入输出
    media_enabled: bool
    media_dir: str
    artifact_dir: str
    max_upload_size_mb: int
    max_artifact_size_mb: int
    allowed_upload_extensions: set[str]
    allowed_image_extensions: set[str]
    allowed_file_extensions: set[str]


def load_config() -> Config:
    """从 .env 读取配置。"""
    load_dotenv()

    hermes_host = os.getenv("HERMES_HOST", "127.0.0.1").strip()
    hermes_port = int(os.getenv("HERMES_PORT", "8643"))

    base_url_default = f"http://{hermes_host}:{hermes_port}/v1"

    default_profile = os.getenv("DEFAULT_PROFILE", "default").strip()
    allowed_profiles = split_set(os.getenv("ALLOWED_PROFILES", default_profile))

    # 保证默认 profile 一定在允许列表中
    allowed_profiles.add(default_profile)

    return Config(
        onebot_ws_url=os.getenv("ONEBOT_WS_URL", "ws://127.0.0.1:3001").strip(),
        onebot_access_token=os.getenv("ONEBOT_ACCESS_TOKEN", "").strip(),

        hermes_cmd=os.getenv("HERMES_CMD", "hermes").strip(),
        hermes_host=hermes_host,
        hermes_port=hermes_port,
        hermes_base_url=os.getenv("HERMES_BASE_URL", base_url_default).rstrip("/"),
        hermes_api_key=os.getenv("HERMES_API_KEY", "").strip(),
        manage_hermes_process=str_to_bool(os.getenv("MANAGE_HERMES_PROCESS", "true"), True),
        hermes_startup_timeout=int(os.getenv("HERMES_STARTUP_TIMEOUT", "30")),

        default_profile=default_profile,
        default_profile_model=os.getenv("DEFAULT_PROFILE_MODEL", "hermes-agent").strip(),
        allowed_profiles=allowed_profiles,
        conversation_prefix=os.getenv("HERMES_CONVERSATION_PREFIX", "qq-main").strip(),

        bot_qq=os.getenv("BOT_QQ", "").strip(),
        bot_name=os.getenv("BOT_NAME", "HermesQQ").strip(),

        admins=split_set(os.getenv("ADMINS", "")),
        allowed_users=split_set(os.getenv("ALLOWED_USERS", "")),
        allowed_groups=split_set(os.getenv("ALLOWED_GROUPS", "")),
        blocked_users=split_set(os.getenv("BLOCKED_USERS", "")),

        require_mention=str_to_bool(os.getenv("REQUIRE_MENTION", "true"), True),
        keywords=split_set(os.getenv("KEYWORDS", "hermes,赫尔墨斯,小助手")),
        private_chat_enabled=str_to_bool(os.getenv("PRIVATE_CHAT_ENABLED", "true"), True),
        group_chat_enabled=str_to_bool(os.getenv("GROUP_CHAT_ENABLED", "true"), True),

        max_reply_length=max(200, int(os.getenv("MAX_REPLY_LENGTH", "1200"))),
        send_interval_ms=max(0, int(os.getenv("SEND_INTERVAL_MS", "600"))),
        request_timeout=max(10, int(os.getenv("REQUEST_TIMEOUT", "180"))),
        reject_when_busy=str_to_bool(os.getenv("REJECT_WHEN_BUSY", "true"), True),

        health_server_enabled=str_to_bool(os.getenv("HEALTH_SERVER_ENABLED", "true"), True),
        health_host=os.getenv("HEALTH_HOST", "127.0.0.1").strip(),
        health_port=int(os.getenv("HEALTH_PORT", "8303")),

        media_enabled=str_to_bool(os.getenv("MEDIA_ENABLED", "true"), True),
        media_dir=os.getenv("MEDIA_DIR", "./data/media").strip(),
        artifact_dir=os.getenv("ARTIFACT_DIR", "./data/artifacts").strip(),
        max_upload_size_mb=max(1, int(os.getenv("MAX_UPLOAD_SIZE_MB", "50"))),
        max_artifact_size_mb=max(1, int(os.getenv("MAX_ARTIFACT_SIZE_MB", "100"))),
        allowed_upload_extensions=split_set(
            os.getenv(
                "ALLOWED_UPLOAD_EXTENSIONS",
                ".txt,.md,.pdf,.docx,.xlsx,.png,.jpg,.jpeg,.gif,.webp,.zip,.cpp,.c,.h,.hpp,.py,.json,.yaml,.yml,.csv",
            )
        ),
        allowed_image_extensions=split_set(
            os.getenv("ALLOWED_IMAGE_EXTENSIONS", ".png,.jpg,.jpeg,.gif,.webp")
        ),
        allowed_file_extensions=split_set(
            os.getenv(
                "ALLOWED_FILE_EXTENSIONS",
                ".txt,.md,.pdf,.docx,.xlsx,.zip,.png,.jpg,.jpeg,.gif,.webp,.cpp,.c,.h,.hpp,.py,.json,.yaml,.yml,.csv",
            )
        ),
    )
