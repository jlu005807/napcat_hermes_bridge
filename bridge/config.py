"""
配置读取模块。

设计目标：
1. 所有配置集中在 Config dataclass 中。
2. 支持从 .env 读取配置。
3. 支持运行时热重载 .env，并把新配置应用到同一个 Config 对象。
4. 尽量避免直接在业务代码里读取 os.environ。
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, fields
from typing import Any

from dotenv import dotenv_values


def str_to_bool(value: str | None, default: bool = False) -> bool:
    """把环境变量字符串转换为 bool。"""
    if value is None or value == "":
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def split_set(value: str | None) -> set[str]:
    """把逗号分隔的环境变量转换为 set。支持中文逗号。"""
    if not value:
        return set()
    return {
        item.strip()
        for item in str(value).replace("，", ",").split(",")
        if item.strip()
    }


def split_list(value: str | None) -> list[str]:
    """把逗号分隔的环境变量转换为 list，保留顺序并去重。"""
    if not value:
        return []

    result: list[str] = []
    seen: set[str] = set()

    for item in str(value).replace("，", ",").split(","):
        item = item.strip()
        if item and item not in seen:
            result.append(item)
            seen.add(item)

    return result


def env_key_for_profile(prefix: str, profile: str) -> str:
    """根据 profile 名生成环境变量名，例如 senpai -> MODEL_OPTIONS_SENPAI。"""
    normalized = re.sub(r"[^A-Za-z0-9]+", "_", profile).strip("_").upper()
    return f"{prefix}_{normalized}"


def parse_model_options(get_value, profiles: set[str], default_profile: str, default_model: str) -> dict[str, list[str]]:
    """读取每个 profile 可切换的模型列表。"""
    options: dict[str, list[str]] = {}

    for profile in sorted(profiles):
        key = env_key_for_profile("MODEL_OPTIONS", profile)
        values = split_list(get_value(key, ""))

        if not values and profile == default_profile:
            values = [default_model]

        options[profile] = values

    return options


@dataclass
class Config:
    """全局配置对象。

    注意：
    Config 不使用 frozen=True，因为 .env 热重载时需要原地更新字段。
    各模块都持有同一个 Config 实例，因此字段更新后能立即被后续请求读取。
    """

    # .env 热重载
    env_file: str
    env_reload_enabled: bool
    env_reload_interval: int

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

    # 模型切换
    model_switch_enabled: bool
    model_options: dict[str, list[str]]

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


def _read_env_file(env_path: str) -> dict[str, str]:
    """读取 .env 文件。

    使用 dotenv_values 而不是只用 load_dotenv 的原因：
    - load_dotenv 会写入 os.environ；
    - 如果用户从 .env 删除某个变量，os.environ 里的旧值可能仍然存在；
    - dotenv_values 每次都重新解析文件，更适合热重载。
    """
    values = dotenv_values(env_path)
    return {
        str(key): str(value)
        for key, value in values.items()
        if key and value is not None
    }


def load_config(env_path: str | None = None) -> Config:
    """从 .env 和进程环境变量读取配置。

    优先级：
    1. .env 文件中的值；
    2. 系统环境变量；
    3. 默认值。

    ENV_FILE 可以指定 .env 文件路径。
    """
    selected_env_file = env_path or os.getenv("ENV_FILE", ".env")
    env_values = _read_env_file(selected_env_file)

    def get(name: str, default: str = "") -> str:
        """读取配置项，优先使用 .env 中的值。"""
        if name in env_values:
            return str(env_values[name]).strip()
        return str(os.getenv(name, default)).strip()

    hermes_host = get("HERMES_HOST", "127.0.0.1")
    hermes_port = int(get("HERMES_PORT", "8643"))

    base_url_default = f"http://{hermes_host}:{hermes_port}/v1"

    default_profile = get("DEFAULT_PROFILE", "default")
    allowed_profiles = split_set(get("ALLOWED_PROFILES", default_profile))

    # 保证默认 profile 一定在允许列表中
    allowed_profiles.add(default_profile)

    default_profile_model = get("DEFAULT_PROFILE_MODEL", "hermes-agent")
    model_switch_enabled = str_to_bool(get("MODEL_SWITCH_ENABLED", "true"), True)
    model_options = parse_model_options(
        get_value=get,
        profiles=allowed_profiles,
        default_profile=default_profile,
        default_model=default_profile_model,
    )

    return Config(
        env_file=get("ENV_FILE", selected_env_file),
        env_reload_enabled=str_to_bool(get("ENV_RELOAD_ENABLED", "true"), True),
        env_reload_interval=max(1, int(get("ENV_RELOAD_INTERVAL", "3"))),

        onebot_ws_url=get("ONEBOT_WS_URL", "ws://127.0.0.1:3001"),
        onebot_access_token=get("ONEBOT_ACCESS_TOKEN", ""),

        hermes_cmd=get("HERMES_CMD", "hermes"),
        hermes_host=hermes_host,
        hermes_port=hermes_port,
        hermes_base_url=get("HERMES_BASE_URL", base_url_default).rstrip("/"),
        hermes_api_key=get("HERMES_API_KEY", ""),
        manage_hermes_process=str_to_bool(get("MANAGE_HERMES_PROCESS", "true"), True),
        hermes_startup_timeout=int(get("HERMES_STARTUP_TIMEOUT", "30")),

        default_profile=default_profile,
        default_profile_model=default_profile_model,
        allowed_profiles=allowed_profiles,
        conversation_prefix=get("HERMES_CONVERSATION_PREFIX", "qq-main"),

        model_switch_enabled=model_switch_enabled,
        model_options=model_options,

        bot_qq=get("BOT_QQ", ""),
        bot_name=get("BOT_NAME", "HermesQQ"),

        admins=split_set(get("ADMINS", "")),
        allowed_users=split_set(get("ALLOWED_USERS", "")),
        allowed_groups=split_set(get("ALLOWED_GROUPS", "")),
        blocked_users=split_set(get("BLOCKED_USERS", "")),

        require_mention=str_to_bool(get("REQUIRE_MENTION", "true"), True),
        keywords=split_set(get("KEYWORDS", "hermes,赫尔墨斯,小助手")),
        private_chat_enabled=str_to_bool(get("PRIVATE_CHAT_ENABLED", "true"), True),
        group_chat_enabled=str_to_bool(get("GROUP_CHAT_ENABLED", "true"), True),

        max_reply_length=max(200, int(get("MAX_REPLY_LENGTH", "1200"))),
        send_interval_ms=max(0, int(get("SEND_INTERVAL_MS", "600"))),
        request_timeout=max(10, int(get("REQUEST_TIMEOUT", "180"))),
        reject_when_busy=str_to_bool(get("REJECT_WHEN_BUSY", "true"), True),

        health_server_enabled=str_to_bool(get("HEALTH_SERVER_ENABLED", "true"), True),
        health_host=get("HEALTH_HOST", "127.0.0.1"),
        health_port=int(get("HEALTH_PORT", "8303")),

        media_enabled=str_to_bool(get("MEDIA_ENABLED", "true"), True),
        media_dir=get("MEDIA_DIR", "./data/media"),
        artifact_dir=get("ARTIFACT_DIR", "./data/artifacts"),
        max_upload_size_mb=max(1, int(get("MAX_UPLOAD_SIZE_MB", "50"))),
        max_artifact_size_mb=max(1, int(get("MAX_ARTIFACT_SIZE_MB", "100"))),
        allowed_upload_extensions=split_set(
            get(
                "ALLOWED_UPLOAD_EXTENSIONS",
                ".txt,.md,.pdf,.docx,.xlsx,.png,.jpg,.jpeg,.gif,.webp,.zip,.cpp,.c,.h,.hpp,.py,.json,.yaml,.yml,.csv",
            )
        ),
        allowed_image_extensions=split_set(
            get("ALLOWED_IMAGE_EXTENSIONS", ".png,.jpg,.jpeg,.gif,.webp")
        ),
        allowed_file_extensions=split_set(
            get(
                "ALLOWED_FILE_EXTENSIONS",
                ".txt,.md,.pdf,.docx,.xlsx,.zip,.png,.jpg,.jpeg,.gif,.webp,.cpp,.c,.h,.hpp,.py,.json,.yaml,.yml,.csv",
            )
        ),
    )


def apply_config_update(target: Config, source: Config) -> list[str]:
    """把新的配置原地应用到旧 Config 对象。

    返回发生变化的字段名列表。
    """
    changed: list[str] = []

    for item in fields(Config):
        old_value: Any = getattr(target, item.name)
        new_value: Any = getattr(source, item.name)

        if old_value != new_value:
            setattr(target, item.name, new_value)
            changed.append(item.name)

    return changed


def public_config_snapshot(config: Config) -> dict[str, Any]:
    """生成可展示的配置快照。

    注意：这里会隐藏 token / key，避免 /status 泄露敏感信息。
    """
    hidden = "***" if config.hermes_api_key else ""

    return {
        "env_file": config.env_file,
        "env_reload_enabled": config.env_reload_enabled,
        "env_reload_interval": config.env_reload_interval,
        "onebot_ws_url": config.onebot_ws_url,
        "onebot_access_token": "***" if config.onebot_access_token else "",
        "hermes_base_url": config.hermes_base_url,
        "hermes_api_key": hidden,
        "manage_hermes_process": config.manage_hermes_process,
        "default_profile": config.default_profile,
        "allowed_profiles": sorted(config.allowed_profiles),
        "model_switch_enabled": config.model_switch_enabled,
        "model_options": config.model_options,
        "bot_name": config.bot_name,
        "bot_qq": config.bot_qq,
        "require_mention": config.require_mention,
        "keywords": sorted(config.keywords),
        "private_chat_enabled": config.private_chat_enabled,
        "group_chat_enabled": config.group_chat_enabled,
        "media_enabled": config.media_enabled,
        "media_dir": config.media_dir,
        "artifact_dir": config.artifact_dir,
    }
