import asyncio
import base64
from contextlib import asynccontextmanager
from datetime import timedelta
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app.savings import SavingsStore, today
from app.voice import VoiceService, VoiceSession, DEFAULT_MODEL, session_config, settings


class ToolsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = SavingsStore(Path(self.temp.name) / "test.sqlite3")
        self.store.create_goal("School fees", "6000", (today() + timedelta(days=28)).isoformat())
        self.service = VoiceService(self.store)
        self.session = VoiceSession(user_turn=1)
        self.index = 0

    def action(self, name, args=None, call_id=None):
        self.index += 1
        return self.service.execute(self.session, call_id or str(self.index), name, args or {})

    def readback(self):
        self.service.observe_content(self.session, {"outputTranscription": {"text": "Thirty rupees, confirm?"}, "turnComplete": True})
        self.service.observe_content(self.session, {"inputTranscription": {"text": "Haan"}})

    def test_prepare_never_saves_and_same_turn_cannot_confirm(self):
        proposal = self.action("prepare_savings", {"amount": "50"})
        result = self.action("confirm_savings", {"confirmation_id": proposal["confirmation_id"]})
        self.assertEqual(result["status"], "error")
        self.assertEqual(self.store.snapshot()["saved_paise"], 0)

    def test_correction_invalidates_old_amount_then_saves_once(self):
        old = self.action("prepare_savings", {"amount": "50"})
        new = self.action("prepare_savings", {"amount": "30"})
        self.readback()
        self.assertEqual(self.action("confirm_savings", {"confirmation_id": old["confirmation_id"]})["status"], "error")
        args = {"confirmation_id": new["confirmation_id"]}
        saved = self.action("confirm_savings", args, "same-confirm")
        self.assertEqual(saved, self.action("confirm_savings", args, "same-confirm"))
        self.action("confirm_savings", args)
        self.assertEqual(saved["status"], "saved")
        self.assertEqual(self.store.snapshot()["saved_paise"], 3000)
        self.assertEqual(len(self.store.snapshot()["entries"]), 1)

    def test_invalid_correction_clears_old_proposal(self):
        old = self.action("prepare_savings", {"amount": "50"})
        self.action("prepare_savings", {"amount": "-30"})
        self.assertIsNone(self.session.pending)
        self.assertEqual(self.action("confirm_savings", {"confirmation_id": old["confirmation_id"]})["status"], "error")

    def test_cancel_discards_pending(self):
        old = self.action("prepare_savings", {"amount": "50"})
        self.action("cancel_savings")
        self.readback()
        self.assertEqual(self.action("confirm_savings", {"confirmation_id": old["confirmation_id"]})["status"], "error")
        self.assertEqual(self.store.snapshot()["saved_paise"], 0)

    def test_changed_replay_is_rejected(self):
        self.action("prepare_savings", {"amount": "10"}, "same")
        self.assertEqual(self.action("prepare_savings", {"amount": "100"}, "same")["status"], "error")

    def test_invalid_tools_cannot_write(self):
        for name, args in [("delete_all", {}), ("get_progress", {"extra": "bad"}), ("prepare_savings", {"amount": "NaN"}), ("confirm_savings", {"confirmation_id": "made-up"})]:
            self.assertEqual(self.action(name, args)["status"], "error")
        self.assertEqual(self.store.snapshot()["saved_paise"], 0)

    def test_interrupted_readback_does_not_authorize_save(self):
        proposal = self.action("prepare_savings", {"amount": "50"})
        self.service.observe_content(self.session, {"outputTranscription": {"text": "Fifty"}})
        self.service.observe_content(self.session, {"interrupted": True, "turnComplete": True})
        self.service.observe_content(self.session, {"inputTranscription": {"text": "Wait"}})
        self.assertEqual(self.action("confirm_savings", {"confirmation_id": proposal["confirmation_id"]})["status"], "error")

    def test_delayed_transcription_can_use_new_voiced_audio_after_readback(self):
        proposal = self.action("prepare_savings", {"amount": "20"})
        self.service.observe_content(self.session, {"outputTranscription": {"text": "Confirm twenty?"}, "turnComplete": True})
        # Gemini can issue the tool call before delivering the user's caption.
        self.session.speech_samples += 1600
        self.assertEqual(self.action("confirm_savings", {"confirmation_id": proposal["confirmation_id"]})["status"], "saved")

    def test_progress_reads_actual_database(self):
        self.store.add_savings("70", "manual")
        state = self.action("get_progress")
        self.assertEqual(state["saved_rupees"], "70.00")
        self.assertEqual(state["remaining_rupees"], "5930.00")
        self.assertEqual(state["weekly_amount_rupees"], "1482.50")

    def test_gemini_configuration_and_legacy_key_is_ignored(self):
        config = session_config(DEFAULT_MODEL)
        self.assertEqual(config["model"], "models/gemini-2.5-flash-native-audio-preview-12-2025")
        self.assertEqual(config["generationConfig"]["responseModalities"], ["AUDIO"])
        self.assertEqual(config["generationConfig"]["thinkingConfig"], {"thinkingBudget": 0})
        self.assertNotIn("thinkingConfig", session_config("a-different-model")["generationConfig"])
        self.assertEqual(config["realtimeInputConfig"]["activityHandling"], "START_OF_ACTIVITY_INTERRUPTS")
        self.assertIn("inputAudioTranscription", config)
        self.assertEqual(len(config["tools"][0]["functionDeclarations"]), 7)
        self.assertEqual(config["realtimeInputConfig"]["automaticActivityDetection"]["silenceDurationMs"], 350)
        Path(self.temp.name, ".env").write_text("OPENAI_API_KEY=old-test-key\n", encoding="utf-8")
        with patch("app.voice.ROOT", Path(self.temp.name)), patch.dict(os.environ, {}, clear=True):
            self.assertEqual(settings()["key"], "")


    def test_human_help_discards_proposal_and_never_records_savings(self):
        proposal = self.action("prepare_savings", {"amount": "50"})
        self.assertEqual(self.action("request_live_associate")["status"], "error")
        offered = self.action("offer_live_associate")
        self.assertFalse(offered["connected"])
        self.assertIsNone(self.session.pending)
        self.readback()
        self.assertEqual(self.action("confirm_savings", {"confirmation_id": proposal["confirmation_id"]})["status"], "error")
        requested = self.action("request_live_associate")
        self.assertEqual(requested["status"], "human_help_unavailable")
        self.assertFalse(requested["connected"])
        self.assertEqual(self.store.snapshot()["saved_paise"], 0)


class FakeBrowser:
    def __init__(self):
        self.sent = []
        self.messages = asyncio.Queue()
        self.closed = False
    async def accept(self): pass
    async def send_json(self, message): self.sent.append(message)
    async def receive_text(self): return await self.messages.get()
    async def close(self, **kwargs): self.closed = True


class FakeUpstream:
    def __init__(self):
        self.sent = []
        self.messages = asyncio.Queue()
        self.first = {"setupComplete": {}}
        self.closed = False
    async def send(self, text): self.sent.append(json.loads(text))
    async def recv(self): return json.dumps(self.first)
    def __aiter__(self): return self
    async def __anext__(self): return json.dumps(await self.messages.get())


class BridgeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = SavingsStore(Path(self.temp.name) / "test.sqlite3")
        self.store.create_goal("School", "6000", (today() + timedelta(days=28)).isoformat())
        self.browser = FakeBrowser()
        self.upstream = FakeUpstream()
        self.urls = []
        @asynccontextmanager
        async def connector(url, **kwargs):
            self.urls.append(url)
            try: yield self.upstream
            finally: self.upstream.closed = True
        self.service = VoiceService(self.store, connector)
        self.patch = patch("app.voice.settings", return_value={"key": "test-secret", "model": DEFAULT_MODEL})
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.task = None

    async def asyncTearDown(self):
        if self.task and not self.task.done():
            await self.browser.messages.put('{"type":"end"}')
            await asyncio.wait_for(self.task, 1)

    async def until(self, condition):
        for _ in range(200):
            if condition(): return
            await asyncio.sleep(0)
        self.fail("Expected stream event did not arrive")

    async def start(self):
        self.task = asyncio.create_task(self.service.handle(self.browser))
        await self.until(lambda: any(event["type"] == "ready" for event in self.browser.sent))

    async def tool(self, name, args, call_id):
        count = len(self.browser.sent)
        await self.upstream.messages.put({"toolCall": {"functionCalls": [{"id": call_id, "name": name, "args": args}]}})
        await self.until(lambda: len(self.browser.sent) > count)

    async def test_stream_audio_and_end_close_both_connections(self):
        await self.start()
        encoded = base64.b64encode(b"\x01\x00" * 1600).decode()
        await self.browser.messages.put(json.dumps({"type": "audio", "data": encoded}))
        await self.until(lambda: any("realtimeInput" in item for item in self.upstream.sent))
        packet = next(item["realtimeInput"] for item in self.upstream.sent if "realtimeInput" in item)
        self.assertEqual(packet["audio"]["mimeType"], "audio/pcm;rate=16000")
        self.assertEqual(self.upstream.sent[0]["setup"]["model"], "models/" + DEFAULT_MODEL)
        self.assertIn("key=test-secret", self.urls[0])
        self.assertNotIn("test-secret", json.dumps(self.browser.sent))
        await self.browser.messages.put('{"type":"end"}')
        await self.task
        self.assertTrue(self.upstream.closed)
        self.assertTrue(self.browser.closed)
        self.assertFalse(self.service.active)

    async def test_provider_tools_correct_confirm_and_refresh(self):
        await self.start()
        await self.upstream.messages.put({"serverContent": {"inputTranscription": {"text": "Fifty rupees"}}})
        await self.tool("prepare_savings", {"amount": "50"}, "prepare50")
        self.assertEqual(self.store.snapshot()["saved_paise"], 0)
        await self.tool("prepare_savings", {"amount": "30"}, "prepare30")
        pending = self.browser.sent[-1]["pending"]
        await self.upstream.messages.put({"serverContent": {"outputTranscription": {"text": "Thirty, confirm?"}, "turnComplete": True}})
        await self.upstream.messages.put({"serverContent": {"inputTranscription": {"text": "Haan"}}})
        await self.tool("confirm_savings", {"confirmation_id": pending["confirmation_id"]}, "confirm30")
        await self.until(lambda: self.store.snapshot()["saved_paise"] == 3000)
        self.assertEqual(len(self.store.snapshot()["entries"]), 1)
        self.assertTrue(any(item.get("output", {}).get("status") == "saved" for item in self.browser.sent if item.get("output")))

    async def test_provider_cancellation_discards_proposal(self):
        await self.start()
        await self.tool("prepare_savings", {"amount": "50"}, "cancel-me")
        await self.upstream.messages.put({"toolCallCancellation": {"ids": ["cancel-me"]}})
        await self.until(lambda: self.browser.sent[-1].get("type") == "savings" and self.browser.sent[-1].get("pending") is None)
        self.assertEqual(self.store.snapshot()["saved_paise"], 0)

    async def test_browser_cannot_execute_tools(self):
        await self.start()
        await self.browser.messages.put('{"type":"tool","name":"confirm_savings"}')
        await self.task
        self.assertEqual(self.store.snapshot()["saved_paise"], 0)
        self.assertTrue(any(event["type"] == "error" for event in self.browser.sent))

    async def test_quota_error_is_actionable_and_redacted(self):
        self.upstream.first = {"error": {"code": 429, "message": "quota failed test-secret"}}
        await self.service.handle(self.browser)
        text = json.dumps(self.browser.sent)
        self.assertIn("quota", text)
        self.assertNotIn("test-secret", text)
        self.assertTrue(self.upstream.closed)

    async def test_finish_flushes_audio_without_ending_session(self):
        await self.start()
        await self.browser.messages.put('{"type":"finish"}')
        await self.until(lambda: any(item.get("realtimeInput", {}).get("audioStreamEnd") for item in self.upstream.sent))
        self.assertFalse(self.task.done())
        encoded = base64.b64encode(b"\x01\x00" * 320).decode()
        await self.browser.messages.put(json.dumps({"type": "audio", "data": encoded}))
        await self.until(lambda: any("audio" in item.get("realtimeInput", {}) for item in self.upstream.sent))
        self.assertFalse(self.task.done())

    async def test_interim_caption_does_not_authorize_a_new_user_turn(self):
        await self.start()
        await self.upstream.messages.put({"serverContent": {"interimInputTranscription": {"text": "Maybe"}}})
        await self.until(lambda: any(item.get("caption_turn") == 1 for item in self.browser.sent))
        self.assertEqual(self.browser.sent[-1]["user_turn"], 0)
        await self.upstream.messages.put({"serverContent": {"inputTranscription": {"text": "Maybe later"}}})
        await self.until(lambda: self.browser.sent[-1].get("user_turn") == 1)
        self.assertEqual(self.browser.sent[-1]["caption_turn"], 1)

    async def test_missing_key_never_contacts_google(self):
        with patch("app.voice.settings", return_value={"key": "", "model": DEFAULT_MODEL}):
            await self.service.handle(self.browser)
        self.assertEqual(self.urls, [])
        self.assertIn("GEMINI_API_KEY", self.browser.sent[0]["message"])

    async def test_session_limit_closes_upstream(self):
        with patch("app.voice.MAX_SECONDS", 0.02):
            await self.service.handle(self.browser)
        self.assertTrue(self.upstream.closed)
        self.assertFalse(self.service.active)


class VoiceRouteTests(unittest.TestCase):
    def test_status_and_websocket_origin_protection(self):
        from fastapi.testclient import TestClient
        from starlette.websockets import WebSocketDisconnect
        from app.main import app
        with TestClient(app) as client, patch("app.main.settings", return_value={"key": "private-test-key", "model": DEFAULT_MODEL}):
            result = client.get("/api/voice/status")
            self.assertEqual(result.json()["provider"], "Gemini Live")
            self.assertNotIn("private-test-key", result.text)
            self.assertEqual(result.headers["cache-control"], "no-store")
            for headers in [{}, {"origin": "https://untrusted.example"}]:
                with self.assertRaises(WebSocketDisconnect):
                    with client.websocket_connect("/api/voice/stream", headers=headers): pass
            with patch("app.voice.settings", return_value={"key": "", "model": DEFAULT_MODEL}):
                with client.websocket_connect("/api/voice/stream", headers={"origin": "http://testserver"}) as ws:
                    self.assertIn("GEMINI_API_KEY", ws.receive_json()["message"])
            self.assertEqual(client.get("/api/voice/status", headers={"host": "untrusted.example"}).status_code, 400)
            self.assertEqual(client.post("/api/voice/tool", json={}, headers={"origin": "http://testserver"}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
