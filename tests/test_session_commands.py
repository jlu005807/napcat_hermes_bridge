from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from bridge.clients.hermes import HermesClient
from bridge.core.profile_manager import HermesProfileManager
from bridge.core.router import MessageRouter
from bridge.core.state import StateStore


class FakeOneBot:
    def __init__(self):
        self.replies: list[str] = []
        self.self_id = "10000"

    async def send_reply(self, event, message: str) -> None:
        self.replies.append(message)


class FakeHermes:
    def __init__(self):
        self.calls: list[dict] = []
        self.gateway_model = "hermes-agent"

    async def ask(self, prompt: str, **kwargs):
        self.calls.append({"prompt": prompt, **kwargs})
        return "ok", "resp_next"

    async def get_gateway_model(self):
        return self.gateway_model


class SessionCommandTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.state = StateStore(str(Path(self.tmp.name) / "state.json"))
        await self.state.load()
        self.config = SimpleNamespace(
            default_profile="senpai",
            default_profile_model="hermes-agent",
            max_reply_length=1200,
            send_interval_ms=0,
            prompt_context_prefix="",
            admins=["42"],
        )
        self.profile = SimpleNamespace(
            state=self.state,
            current_profile="senpai",
            config=self.config,
            get_current_profile=lambda: "senpai",
            get_user_model=lambda conv_key: self.state.get_user_model(conv_key),
            set_user_model=self.state.set_user_model,
            set_gateway_model=AsyncMock(return_value=(True, "ok")),
            new_conversation=HermesProfileManager.new_conversation,
            make_api_conversation_name=HermesProfileManager.make_api_conversation_name,
        )
        # Bind unbound methods to the fake profile object.
        self.profile.new_conversation = self.profile.new_conversation.__get__(self.profile, HermesProfileManager)
        self.profile.make_api_conversation_name = self.profile.make_api_conversation_name.__get__(self.profile, HermesProfileManager)

        self.onebot = FakeOneBot()
        self.hermes = FakeHermes()
        self.router = MessageRouter.__new__(MessageRouter)
        self.router.config = self.config
        self.router.onebot = self.onebot
        self.router.hermes = self.hermes
        self.router.profile_manager = self.profile
        self.router.ask_lock = __import__("asyncio").Lock()
        self.router.artifact_sender = SimpleNamespace(send_directives=AsyncMock(return_value=[]))

    async def asyncTearDown(self):
        self.tmp.cleanup()

    async def test_new_command_bumps_generation_without_calling_hermes(self):
        event = {"message_type": "private", "user_id": 42, "sender": {"nickname": "u"}}

        await self.router._handle_new_command(event, "42", "")

        self.assertEqual(self.state.get_conversation_generation("u42"), 1)
        self.assertEqual(self.hermes.calls, [])
        self.assertIn("napcat:senpai:u42:v1", self.onebot.replies[-1])

    async def test_model_command_updates_gateway_model_without_polluting_conversation(self):
        event = {"message_type": "private", "user_id": 42, "sender": {"nickname": "u"}}

        await self.router._handle_model_command(event, ["openai:gpt-5.5"], "42", "")

        self.assertEqual(self.state.get_user_model("u42"), "openai:gpt-5.5")
        self.assertEqual(self.hermes.calls, [])
        self.profile.set_gateway_model.assert_awaited_once_with("openai:gpt-5.5")

    async def test_non_admin_model_command_only_records_requested_model(self):
        event = {"message_type": "private", "user_id": 7, "sender": {"nickname": "u"}}

        await self.router._handle_model_command(event, ["openai:gpt-5.5"], "7", "")

        self.assertEqual(self.state.get_user_model("u7"), "openai:gpt-5.5")
        self.profile.set_gateway_model.assert_not_awaited()
        self.assertIn("只有管理员", self.onebot.replies[-1])

    async def test_ask_uses_stable_api_conversation_name(self):
        event = {"message_type": "private", "user_id": 42, "sender": {"nickname": "u"}}
        await self.router._ask_hermes(event, "hello", "42", "")

        self.assertEqual(self.hermes.calls[0]["conversation"], "napcat:senpai:u42:v0")
        self.assertIsNone(self.hermes.calls[0]["previous_response_id"])
        self.assertNotIn("model", self.hermes.calls[0])
        self.assertEqual(self.state.get_previous_response_id("u42"), "resp_next")
        self.assertEqual(self.onebot.replies[-1], "ok")


class HermesClientPayloadTests(unittest.IsolatedAsyncioTestCase):
    async def test_conversation_takes_precedence_over_previous_response_id(self):
        sent = {}

        class FakeResponse:
            status_code = 200
            def json(self):
                return {"id": "resp_1", "output": [{"content": [{"text": "ok"}]}]}

        class FakeHTTP:
            async def post(self, url, headers, json):
                sent["url"] = url
                sent["headers"] = headers
                sent["json"] = json
                return FakeResponse()

        client = HermesClient.__new__(HermesClient)
        client.config = SimpleNamespace(
            hermes_base_url="http://127.0.0.1:8643/v1",
            default_profile_model="hermes-agent",
            hermes_api_key="secret",
            request_timeout=30,
        )
        client.profile_manager = SimpleNamespace(get_current_profile=lambda: "senpai")
        client._client = FakeHTTP()
        client._ensure_client = AsyncMock(return_value=client._client)

        text, response_id = await client.ask(
            "hello",
            previous_response_id="resp_old",
            conversation="napcat:senpai:u42:v0",
        )

        self.assertEqual(text, "ok")
        self.assertEqual(response_id, "resp_1")
        self.assertEqual(sent["json"]["conversation"], "napcat:senpai:u42:v0")
        self.assertNotIn("previous_response_id", sent["json"])


if __name__ == "__main__":
    unittest.main()
