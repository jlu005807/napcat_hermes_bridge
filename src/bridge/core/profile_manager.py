
"""
Hermes Profile 管理器。

核心设计：
- bridge 只连接固定端口，例如 http://127.0.0.1:8643/v1
- 同一时间只启动一个 Hermes profile
- QQ 命令 /profile use <name> 会停止旧 profile，启动新 profile

重要修复：
Hermes gateway CLI 本身会维护 gateway PID。
仅仅 terminate Python subprocess 不一定能清理 Hermes 记录的 gateway。
因此本模块使用 Hermes 官方命令：

启动：
    hermes gateway run --replace
    hermes -p senpai gateway run --replace

停止：
    hermes gateway stop
    hermes -p senpai gateway stop
"""

from __future__ import annotations

import asyncio
import os
import shlex
from dataclasses import dataclass

import httpx

from bridge.config.config import Config
from bridge.core.state import StateStore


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
        return sorted(self.config.allowed_profiles)

    def get_current_profile(self) -> str:
        return self.current_profile

    @staticmethod
    def make_conversation_key(user_id: str, group_id: str = "") -> str:
        """生成 per-conversation 标识。

        私聊: u{user_id}
        群聊: g{group_id}
        """
        if group_id:
            return f"g{group_id}"
        return f"u{user_id}"

    def get_status(self) -> ProfileStatus:
        running = self.process is not None and self.process.returncode is None
        return ProfileStatus(
            current_profile=self.current_profile,
            managed=self.config.manage_hermes_process,
            process_running=running,
        )

    def get_runtime_model_summary(self, conv_key: str = "") -> dict[str, str]:
        """返回当前 profile 最近一次已知 runtime model 摘要。"""
        runtime = self.state.get_runtime_model(self.current_profile) or {}

        if runtime:
            last_known = str(runtime.get("last_known") or "").strip() or "未知"
            source = str(runtime.get("source") or "").strip() or "unknown"
            return {"last_known": last_known, "source": source}

        return {"last_known": "未知", "source": "unknown"}

    async def set_runtime_model(self, model: str, source: str) -> None:
        await self.state.set_runtime_model(
            profile=self.current_profile,
            last_known=model,
            source=source,
        )

    def get_user_model(self, conv_key: str) -> str | None:
        """获取用户设置的模型偏好。"""
        return self.state.get_user_model(conv_key)

    async def set_user_model(self, conv_key: str, model: str | None) -> None:
        """设置用户模型偏好。"""
        await self.state.set_user_model(conv_key, model)

    async def set_gateway_model(self, model: str) -> tuple[bool, str]:
        """设置当前 profile 的网关模型。

        注意：API Server adapter 的请求体 `model` 字段只用于响应展示，
        实际运行模型来自 gateway 启动时解析的配置。
        这里通过 `hermes config set model <x>` 修改 profile 配置，
        并在托管模式下自动重启 gateway 使其生效。
        """
        clean = (model or "").strip()
        if not clean:
            return False, "模型名不能为空。"

        cmd = self._profile_prefix(self.current_profile) + ["config", "set", "model", clean]
        try:
            rc, stdout, stderr = await self._run_control_command(cmd, timeout=20, check=True)
        except Exception as exc:
            return False, f"设置模型失败：{exc}"

        detail = stdout or stderr or f"exit={rc}"

        if self.config.manage_hermes_process:
            try:
                await self.restart()
            except Exception as exc:
                return False, f"模型已写入配置，但重启 gateway 失败：{exc}"
            await self.set_runtime_model(clean, "gateway_config")
            return True, f"已切换网关模型为：{clean}（已重启生效）\n{detail}"

        await self.set_runtime_model(clean, "gateway_config_pending_restart")
        return True, (
            f"已写入网关模型：{clean}，当前为非托管模式，需手动重启 Hermes gateway 才会生效。\n"
            f"可执行：{self.config.hermes_cmd} -p {self.current_profile} gateway run --replace\n"
            f"{detail}"
        )

    async def on_config_reloaded(self, changed_fields: list[str]) -> list[str]:
        warnings: list[str] = []
        if self.current_profile not in self.config.allowed_profiles:
            warnings.append(
                f"当前 profile={self.current_profile} 不在新的 ALLOWED_PROFILES 中，"
                "当前会话仍会保持；建议管理员切换到允许的 profile。"
            )
        return warnings

    def make_api_conversation_name(self, conv_key: str) -> str:
        """生成 Hermes API Server 的稳定 conversation 名称。

        API Server 的 /v1/responses 支持 conversation 字段，会在服务端维护
        conversation -> latest response_id 映射。这里把 QQ 会话、profile、代数
        合成稳定名称，让同一个 QQ 对话一直复用同一个 Hermes session；/new
        只需要递增 generation，就能从服务端视角开启一条新会话链。
        """
        generation = self.state.get_conversation_generation(conv_key)
        profile = self.current_profile or self.config.default_profile
        return f"napcat:{profile}:{conv_key}:v{generation}"

    async def new_conversation(self, conv_key: str) -> str:
        """为指定 conversation 开启新会话。"""
        generation = await self.state.bump_conversation_generation(conv_key)
        return f"已开启新会话（{conv_key}, v{generation}）"

    def _is_default_profile(self, profile: str) -> bool:
        return profile.strip().lower() in {"default", "default-agent", "default_agent"}

    def _base_cmd(self) -> list[str]:
        return shlex.split(self.config.hermes_cmd)

    def _profile_prefix(self, profile: str) -> list[str]:
        base = self._base_cmd()
        if self._is_default_profile(profile):
            return base
        return base + ["-p", profile]

    def _build_gateway_run_command(self, profile: str) -> list[str]:
        return self._profile_prefix(profile) + ["gateway", "run", "--replace"]

    def _build_gateway_stop_command(self, profile: str) -> list[str]:
        return self._profile_prefix(profile) + ["gateway", "stop"]

    async def _run_control_command(
        self,
        cmd: list[str],
        timeout: int = 15,
        check: bool = False,
    ) -> tuple[int, str, str]:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout_raw, stderr_raw = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.wait()
            raise RuntimeError(f"命令超时：{' '.join(cmd)}")

        stdout = stdout_raw.decode("utf-8", errors="replace").strip()
        stderr = stderr_raw.decode("utf-8", errors="replace").strip()

        if stdout:
            print(f"[HermesProfile:control:stdout] {stdout}")
        if stderr:
            print(f"[HermesProfile:control:stderr] {stderr}")

        if check and proc.returncode != 0:
            raise RuntimeError(
                f"命令失败 exit={proc.returncode}: {' '.join(cmd)}\n{stdout}\n{stderr}"
            )

        return proc.returncode or 0, stdout, stderr

    async def _stop_gateway_cli(self, profile: str) -> None:
        cmd = self._build_gateway_stop_command(profile)
        print(f"[HermesProfile] stop command: {' '.join(cmd)}")
        try:
            await self._run_control_command(cmd, timeout=15, check=False)
        except Exception as exc:
            print(f"[HermesProfile] gateway stop command ignored: {exc}")

    async def start(self, profile: str) -> None:
        if profile not in self.config.allowed_profiles:
            raise ValueError(f"profile 不在允许列表中：{profile}")

        if not self.config.manage_hermes_process:
            self.current_profile = profile
            await self.state.set_current_profile(profile)
            return

        if self.process and self.process.returncode is None:
            await self.stop(profile=self.current_profile)

        env = os.environ.copy()
        env["API_SERVER_ENABLED"] = "true"
        env["API_SERVER_HOST"] = self.config.hermes_host
        env["API_SERVER_PORT"] = str(self.config.hermes_port)
        if self.config.hermes_api_key:
            env["API_SERVER_KEY"] = self.config.hermes_api_key

        cmd = self._build_gateway_run_command(profile)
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
            await self.stop(profile=profile)
            self.current_profile = previous_profile
            raise

        self.current_profile = profile
        await self.state.set_current_profile(profile)
        print(f"[HermesProfile] profile ready: {profile}")

    async def stop(self, profile: str | None = None) -> None:
        target_profile = profile or self.current_profile

        if self.process and self.process.returncode is None:
            print(f"[HermesProfile] stopping profile subprocess: {target_profile}")
            self.process.terminate()
            try:
                await asyncio.wait_for(self.process.wait(), timeout=10)
            except asyncio.TimeoutError:
                print("[HermesProfile] terminate timeout, killing process")
                self.process.kill()
                await self.process.wait()

        self.process = None

        # 非托管模式下，不应由 bridge 停止外部 Hermes 服务
        if not self.config.manage_hermes_process:
            return

        await self._stop_gateway_cli(target_profile)

    async def restart(self) -> str:
        async with self.switch_lock:
            profile = self.current_profile
            await self.stop(profile=profile)
            await self.start(profile)
            return f"已重启 Hermes profile：{profile}"

    async def restart_current_async(self) -> None:
        """安全重启当前 profile，不返回字符串，适合被 heartbeat 调用。"""
        if not self.config.manage_hermes_process:
            return
        profile = self.current_profile
        print(f"[HermesProfile] auto-restart triggered for: {profile}")
        try:
            await self.stop(profile=profile)
            await self.start(profile)
            print(f"[HermesProfile] auto-restart complete: {profile}")
        except Exception as exc:
            print(f"[HermesProfile] auto-restart failed: {exc}")

    async def switch(self, profile: str) -> str:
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

    async def wait_ready(self) -> None:
        url = f"{self.config.hermes_base_url}/models"
        last_error: Exception | str | None = None
        attempts = max(1, self.config.hermes_startup_timeout * 2)

        for _ in range(attempts):
            try:
                headers = {}
                if self.config.hermes_api_key:
                    headers["Authorization"] = f"Bearer {self.config.hermes_api_key}"

                async with httpx.AsyncClient(timeout=2) as client:
                    resp = await client.get(url, headers=headers)

                if resp.status_code == 200:
                    return

                if resp.status_code in {401, 403}:
                    raise RuntimeError(
                        f"Hermes API 鉴权失败 HTTP {resp.status_code}"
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
        async def read_stream(stream, name: str) -> None:
            if not stream:
                return
            while True:
                line = await stream.readline()
                if not line:
                    break
                text = line.decode("utf-8", errors="replace").rstrip()
                if text:
                    print(f"[Hermes:{profile}:{name}] {text}")

        if not self.process:
            return

        await asyncio.gather(
            read_stream(self.process.stdout, "stdout"),
            read_stream(self.process.stderr, "stderr"),
        )
