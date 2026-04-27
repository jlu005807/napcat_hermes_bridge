"""
Hermes Profile 管理器。

核心设计：
- bridge 只连接固定端口，例如 http://127.0.0.1:8643/v1
- 同一时间只启动一个 Hermes profile
- QQ 命令 /profile use <name> 会停止旧 profile，启动新 profile

注意：
Hermes gateway 的生命周期独立于 OneBot 连接。
NapCat WebSocket 断开重连时，不应该停止或重启 Hermes gateway。
"""

from __future__ import annotations

import asyncio
import os
import shlex
from dataclasses import dataclass

import httpx

from bridge.config import Config
from bridge.state import StateStore


@dataclass
class ProfileStatus:
    """当前 Hermes profile 状态。"""

    current_profile: str
    managed: bool
    process_running: bool


class HermesProfileManager:
    """负责启动、停止、切换 Hermes gateway。"""

    def __init__(self, config: Config, state: StateStore):
        self.config = config
        self.state = state

        self.current_profile: str = config.default_profile
        self.process: asyncio.subprocess.Process | None = None

        # 切换 profile 必须串行执行，避免多个重启命令冲突
        self.switch_lock = asyncio.Lock()

    async def init(self) -> None:
        """初始化 profile 状态，并启动默认 profile。"""
        profile = self.state.get_current_profile(self.config.default_profile)

        if profile not in self.config.allowed_profiles:
            profile = self.config.default_profile

        if self.config.manage_hermes_process:
            await self.start(profile)
        else:
            self.current_profile = profile
            await self.state.set_current_profile(profile)
            print("[HermesProfile] MANAGE_HERMES_PROCESS=false，bridge 不管理 Hermes 进程")

    def list_profiles(self) -> list[str]:
        """返回允许切换的 profile 列表。"""
        return sorted(self.config.allowed_profiles)

    def get_current_profile(self) -> str:
        """获取当前 profile。"""
        return self.current_profile

    def get_model_name(self) -> str:
        """获取 /v1/responses 请求体里的 model 名。"""
        if self._is_default_profile(self.current_profile):
            return self.config.default_profile_model

        return self.current_profile

    def get_conversation_name(self) -> str:
        """获取当前 profile 对应的 Hermes conversation 名称。"""
        return self.state.get_conversation_name(
            self.config.conversation_prefix,
            self.current_profile,
        )

    def get_status(self) -> ProfileStatus:
        """获取当前状态。"""
        running = self.process is not None and self.process.returncode is None
        return ProfileStatus(
            current_profile=self.current_profile,
            managed=self.config.manage_hermes_process,
            process_running=running,
        )

    async def on_config_reloaded(self, changed_fields: list[str]) -> list[str]:
        """
        .env 热重载后的回调。

        这里不主动重启 Hermes，避免用户保存 .env 时中断正在处理的对话。
        如果修改了端口、API key、Hermes 命令等配置，用户可以手动执行：
            /profile restart
        """
        warnings: list[str] = []

        if self.current_profile not in self.config.allowed_profiles:
            warnings.append(
                f"当前 profile={self.current_profile} 不在新的 ALLOWED_PROFILES 中，"
                "当前会话仍会保持；建议管理员切换到允许的 profile。"
            )

        return warnings

    def _is_default_profile(self, profile: str) -> bool:
        """判断是否为 Hermes 默认 agent。"""
        return profile.strip().lower() in {"default", "default-agent", "default_agent"}

    def _build_gateway_command(self, profile: str) -> list[str]:
        """构造 Hermes gateway 启动命令。"""
        base_cmd = shlex.split(self.config.hermes_cmd)

        if self._is_default_profile(profile):
            return base_cmd + ["gateway"]

        return base_cmd + ["-p", profile, "gateway"]

    async def start(self, profile: str) -> None:
        """启动指定 Hermes profile 的 gateway。"""
        if profile not in self.config.allowed_profiles:
            raise ValueError(f"profile 不在允许列表中：{profile}")

        if not self.config.manage_hermes_process:
            self.current_profile = profile
            await self.state.set_current_profile(profile)
            return

        if self.process and self.process.returncode is None:
            await self.stop()

        env = os.environ.copy()
        env["API_SERVER_ENABLED"] = "true"
        env["API_SERVER_HOST"] = self.config.hermes_host
        env["API_SERVER_PORT"] = str(self.config.hermes_port)
        env["API_SERVER_KEY"] = self.config.hermes_api_key

        cmd = self._build_gateway_command(profile)

        print(f"[HermesProfile] starting profile: {profile}")
        print(f"[HermesProfile] command: {' '.join(cmd)}")

        previous_profile = self.current_profile
        self.process = await asyncio.create_subprocess_exec(
            *cmd,
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        asyncio.create_task(self._pipe_logs(profile))

        try:
            await self.wait_ready()
        except Exception:
            await self.stop()
            self.current_profile = previous_profile
            raise

        self.current_profile = profile
        await self.state.set_current_profile(profile)

        print(f"[HermesProfile] profile ready: {profile}")

    async def stop(self) -> None:
        """停止当前 Hermes gateway。"""
        if not self.process:
            return

        if self.process.returncode is not None:
            self.process = None
            return

        print(f"[HermesProfile] stopping profile: {self.current_profile}")

        self.process.terminate()

        try:
            await asyncio.wait_for(self.process.wait(), timeout=10)
        except asyncio.TimeoutError:
            print("[HermesProfile] terminate timeout, killing process")
            self.process.kill()
            await self.process.wait()

        self.process = None

    async def restart(self) -> str:
        """重启当前 profile。"""
        async with self.switch_lock:
            profile = self.current_profile
            await self.stop()
            await self.start(profile)
            return f"已重启 Hermes profile：{profile}"

    async def switch(self, profile: str) -> str:
        """切换到指定 Hermes profile；失败时尝试回滚到旧 profile。"""
        async with self.switch_lock:
            if profile == self.current_profile:
                return f"当前已经是 Hermes profile：{profile}"

            if profile not in self.config.allowed_profiles:
                allowed = ", ".join(self.list_profiles())
                return f"profile 不允许：{profile}\n允许的 profile：{allowed}"

            if not self.config.manage_hermes_process:
                return (
                    "当前 MANAGE_HERMES_PROCESS=false，bridge 不管理 Hermes 进程，"
                    "因此不能自动切换 profile。"
                )

            old_profile = self.current_profile
            await self.stop()

            try:
                await self.start(profile)
                return f"已切换到 Hermes profile：{profile}"

            except Exception as switch_error:
                print(f"[HermesProfile] switch to {profile} failed: {switch_error}")

                try:
                    await self.start(old_profile)
                    return (
                        f"切换到 {profile} 失败：{switch_error}\n"
                        f"已回滚到 Hermes profile：{old_profile}"
                    )

                except Exception as rollback_error:
                    self.current_profile = old_profile
                    await self.state.set_current_profile(old_profile)
                    return (
                        f"切换到 {profile} 失败：{switch_error}\n"
                        f"回滚到 {old_profile} 也失败：{rollback_error}\n"
                        "请手动检查 Hermes 配置和端口占用。"
                    )

    async def new_conversation(self) -> str:
        """为当前 profile 开启新 conversation。"""
        version = await self.state.bump_conversation(self.current_profile)
        conversation = self.get_conversation_name()
        return f"已开启新会话：{conversation}（version={version}）"

    async def wait_ready(self) -> None:
        """等待 Hermes API Server 就绪。

        只把 HTTP 200 视为真正 ready。
        401/403 表示服务启动了，但 API Key 不匹配，需要明确报错。
        """
        url = f"{self.config.hermes_base_url}/models"

        last_error: Exception | str | None = None
        attempts = max(1, self.config.hermes_startup_timeout * 2)

        for _ in range(attempts):
            try:
                async with httpx.AsyncClient(timeout=2) as client:
                    resp = await client.get(
                        url,
                        headers={"Authorization": f"Bearer {self.config.hermes_api_key}"},
                    )

                if resp.status_code == 200:
                    return

                if resp.status_code in {401, 403}:
                    raise RuntimeError(
                        f"Hermes API 鉴权失败 HTTP {resp.status_code}，"
                        "请检查 HERMES_API_KEY 和 API_SERVER_KEY 是否一致。"
                    )

                if 400 <= resp.status_code < 500:
                    last_error = f"HTTP {resp.status_code}: {resp.text[:300]}"

            except RuntimeError:
                raise
            except Exception as exc:
                last_error = exc

            await asyncio.sleep(0.5)

        raise RuntimeError(f"Hermes gateway 启动超时：{last_error}")

    async def _pipe_logs(self, profile: str) -> None:
        """读取 Hermes 子进程日志。"""

        async def read_stream(stream, name: str) -> None:
            if not stream:
                return

            while True:
                line = await stream.readline()
                if not line:
                    break

                text = line.decode("utf-8", errors="ignore").rstrip()
                if text:
                    print(f"[Hermes:{profile}:{name}] {text}")

        if not self.process:
            return

        await asyncio.gather(
            read_stream(self.process.stdout, "stdout"),
            read_stream(self.process.stderr, "stderr"),
        )
