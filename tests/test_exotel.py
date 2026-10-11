import asyncio
import base64
from contextlib import asynccontextmanager
from datetime import timedelta
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from app.exotel import PCMResampler, ExotelPeer, authenticated, create_app, PhoneVoiceService, declared_encoding, pcm_encoding, ProtocolFailure
from app.savings import SavingsStore, today
from app.voice import VoiceSession, DEFAULT_MODEL

AUTH = {"EXOTEL_WS_USER": "test", "EXOTEL_WS_PASSWORD": "s" * 43, "EXOTEL_PHONE_DB": ""}
HEADER = {"authorization": "Basic " + base64.b64encode(b"test:" + b"s" * 43).decode()}


class Socket:
    def __init__(self): self.messages = asyncio.Queue(); self.sent = []
    async def receive_text(self): return await self.messages.get()
    async def send_json(self, data): self.sent.append(data)
    async def close(self, **kwargs): pass


class AudioTests(unittest.TestCase):
    def test_encoding_inspection_uses_only_fixed_codec_names(self):
        self.assertEqual(declared_encoding("  RAW/SLIN  "), "raw/slin")
        self.assertEqual(declared_encoding("audio/x-mulaw"), "audio/x-mulaw")
        self.assertEqual(declared_encoding("audio/pcm;secret=PRIVATE"), "audio/pcm")
        self.assertEqual(declared_encoding(None), "unspecified")
        for value in ("PRIVATE-CALLER", {"secret": "PRIVATE"}, 12345, "pcm\nPRIVATE"):
            self.assertEqual(declared_encoding(value), "unrecognized")

    def test_pcm_aliases_and_mime_parameters_are_validated(self):
        for label in ("base64", " BASE64 ", "raw", "audio/x-raw", "raw/slin", " RAW/SLIN ", "audio/x-l16;rate=16000", "audio/pcm; rate=16000; channels=1"):
            self.assertIn(pcm_encoding(label, 16000), ("base64", "raw", "audio/x-raw", "raw/slin", "audio/x-l16", "audio/pcm"))
        for label in ("audio/x-mulaw", "audio/pcm;rate=8000", "audio/pcm;channels=2",
                      "audio/pcm;secret=PRIVATE", "audio/pcm;rate=16000;rate=16000",
                      "audio/pcm;format=s16be", "audio/pcm;", {"encoding": "pcm"}, 0):
            with self.subTest(label=label), self.assertRaises(ProtocolFailure): pcm_encoding(label, 16000)

    def test_resampling_duration_dc_and_packet_boundaries(self):
        for source, target in [(8000, 16000), (24000, 16000), (24000, 8000), (16000, 16000)]:
            pcm = struct.pack("<h", 1234) * (source // 10)
            whole = PCMResampler(source, target).feed(pcm)
            split = PCMResampler(source, target)
            pieces = b"".join(split.feed(pcm[i:i + 26]) for i in range(0, len(pcm), 26))
            self.assertEqual(pieces, whole)
            self.assertEqual(len(whole), target // 10 * 2)
            self.assertTrue(all(value == 1234 for (value,) in struct.iter_unpack("<h", whole)))

    def test_auth_fails_closed_and_uses_header_not_query(self):
        self.assertTrue(authenticated(HEADER["authorization"], AUTH))
        for bad in (None, "Basic ???", "Bearer secret", "Basic " + base64.b64encode(b"test:wrong").decode()):
            self.assertFalse(authenticated(bad, AUTH))
        self.assertFalse(authenticated(HEADER["authorization"], {**AUTH, "EXOTEL_WS_PASSWORD": ""}))


class PeerTests(unittest.IsolatedAsyncioTestCase):
    async def test_base64_label_decodes_once_and_preserves_signed_little_endian_samples(self):
        self.assertEqual(pcm_encoding("base64", 16000), "base64")
        pcm = struct.pack("<4h", -32768, -1234, 1234, 32767) * 160
        socket = Socket(); peer = ExotelPeer(socket, "stream", 16000)
        await socket.messages.put(json.dumps({"event": "media", "media": {"payload": base64.b64encode(pcm).decode()}}))
        relayed = b"".join([base64.b64decode(json.loads(await peer.receive_text())["data"]) for _ in range(2)])
        self.assertEqual(relayed, pcm)

    async def test_pcm_phone_input_converts_and_splits_for_gemini(self):
        socket = Socket(); peer = ExotelPeer(socket, "stream", 8000)
        await socket.messages.put(json.dumps({"event": "media", "stream_sid": "stream", "media": {"payload": base64.b64encode(struct.pack("<h", 2000) * 800).decode()}}))
        packets = [json.loads(await peer.receive_text()) for _ in range(5)]
        self.assertTrue(all(len(base64.b64decode(p["data"])) == 640 for p in packets))
        await socket.messages.put('{"event":"stop","stream_sid":"stream"}')
        self.assertEqual(json.loads(await peer.receive_text())["type"], "end")

    async def test_phone_silence_flush_and_speech_resume(self):
        peer = ExotelPeer(Socket(), "stream", 16000)
        quiet, speech = b"\0" * 640, struct.pack("<h", 2000) * 320
        for _ in range(10): peer.capture(quiet)
        self.assertFalse(peer.input_packets)
        peer.capture(speech); peer.capture(speech)
        self.assertEqual(len(peer.input_packets), 5)
        for _ in range(23): peer.capture(quiet)
        self.assertEqual(json.loads(peer.input_packets[-1])["type"], "finish")
        peer.input_packets.clear()
        for _ in range(10): peer.capture(quiet)
        self.assertFalse(peer.input_packets)
        peer.capture(speech); peer.capture(speech)
        self.assertTrue(peer.input_packets)

    async def test_phone_output_padding_marks_and_interruption(self):
        socket = Socket(); peer = ExotelPeer(socket, "stream", 16000)
        payload = base64.b64encode(struct.pack("<h", 4321) * 2400).decode()
        await peer.send_json({"type": "content", "content": {"modelTurn": {"parts": [{"inlineData": {"data": payload, "mimeType": "audio/pcm;rate=24000"}}]}}})
        self.assertEqual(socket.sent[0]["event"], "media")
        self.assertEqual(socket.sent[0]["sequence_number"], "1")
        self.assertEqual(socket.sent[0]["media"]["chunk"], "1")
        self.assertEqual(socket.sent[0]["media"]["timestamp"], "0")
        pcm = base64.b64decode(socket.sent[0]["media"]["payload"])
        self.assertEqual(len(pcm), 3200)
        self.assertEqual(struct.unpack("<h", pcm[:2])[0], 4321)
        tail = base64.b64encode(b"\0\0" * 300).decode()
        await peer.send_json({"type": "content", "content": {"modelTurn": {"parts": [{"inlineData": {"data": tail}}]}, "turnComplete": True}})
        self.assertEqual(len(base64.b64decode(socket.sent[-2]["media"]["payload"])), 3200)
        self.assertEqual(socket.sent[-1]["event"], "mark")
        await peer.send_json({"type": "content", "content": {"modelTurn": {"parts": [{"inlineData": {"data": tail}}]}}})
        await peer.send_json({"type": "content", "content": {"interrupted": True}})
        self.assertEqual(socket.sent[-1]["event"], "clear")
        self.assertTrue(all(isinstance(event["sequence_number"], str) for event in socket.sent))
        self.assertFalse(peer.output_buffer)
        await peer.send_json({"type": "savings", "state": {"private": True}})
        self.assertNotIn("private", json.dumps(socket.sent))

    async def test_mark_required_before_phone_savings_confirmation(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SavingsStore(Path(directory) / "test.sqlite3")
            store.create_goal("Test", "6000", (today() + timedelta(days=28)).isoformat())
            service = PhoneVoiceService(store)
            session = VoiceSession(user_turn=1)
            proposal = service.execute(session, "proposal", "prepare_savings", {"amount": "30"})
            socket = Socket(); peer = ExotelPeer(socket, "stream", 16000); peer.session = session
            content = {"outputTranscription": {"text": "Thirty rupees, confirm?"}, "turnComplete": True}
            service.observe_content(session, content)
            await peer.send_json({"type": "content", "content": content})
            session.user_turn = 2
            self.assertEqual(service.execute(session, "early", "confirm_savings", {"confirmation_id": proposal["confirmation_id"]})["status"], "error")
            await socket.messages.put(json.dumps({"event": "mark", "stream_sid": "stream", "mark": socket.sent[-1]["mark"]}))
            await socket.messages.put('{"event":"stop"}')
            await peer.receive_text()
            session.speech_samples += 1600
            self.assertEqual(service.execute(session, "later", "confirm_savings", {"confirmation_id": proposal["confirmation_id"]})["status"], "saved")


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory(); self.addCleanup(self.folder.cleanup)
        self.store = SavingsStore(Path(self.folder.name) / "test.sqlite3")
        self.sent = []
        self.upstream_events = asyncio.Queue()
        owner = self
        class Upstream:
            async def send(self, text):
                message = json.loads(text); owner.sent.append(message)
                if "clientContent" in message:
                    audio = base64.b64encode(b"\x01\x00" * 2400).decode()
                    await owner.upstream_events.put({"serverContent": {"modelTurn": {"parts": [{"inlineData": {"data": audio, "mimeType": "audio/pcm;rate=24000"}}]}, "turnComplete": True}})
            async def recv(self): return '{"setupComplete":{}}'
            def __aiter__(self): return self
            async def __anext__(self): return json.dumps(await owner.upstream_events.get())
        @asynccontextmanager
        async def connector(url, **kwargs): yield Upstream()
        self.connector = connector

    def test_isolated_routes_auth_and_live_relay(self):
        with patch("app.exotel.phone_settings", return_value=AUTH), patch("app.voice.settings", return_value={"key": "test-key", "model": DEFAULT_MODEL}):
            app = create_app(self.store, self.connector)
            with TestClient(app) as client:
                for path in ("/", "/docs", "/openapi.json", "/static/voice.js", "/api/state", "/api/voice/status"):
                    self.assertEqual(client.get(path).status_code, 404)
                for headers in ({}, {"authorization": "Basic incorrect"}):
                    with self.assertRaises(WebSocketDisconnect):
                        with client.websocket_connect("/exotel/voice?password=" + "s" * 43, headers=headers): pass
                self.assertEqual(self.sent, [])
                with client.websocket_connect("/exotel/voice?sample-rate=16000", headers=HEADER) as socket:
                    socket.send_json({"event": "connected"})
                    socket.send_json({"event": "start", "stream_sid": "stream", "start": {"stream_sid": "stream", "media_format": {"encoding": "audio/x-l16", "sample_rate": 16000}}})
                    self.assertEqual(socket.receive_json()["event"], "media")
                    self.assertEqual(socket.receive_json()["event"], "mark")
                    with self.assertRaises(WebSocketDisconnect):
                        with client.websocket_connect("/exotel/voice", headers=HEADER): pass
                    socket.send_json({"event": "stop", "stream_sid": "stream"})
                    with self.assertRaises(WebSocketDisconnect): socket.receive_json()
                self.assertFalse(app.state.connections)
                self.assertFalse(app.state.voice.active)
                self.assertEqual(self.store.snapshot()["entries"], [])

    def test_invalid_start_does_not_contact_gemini(self):
        with patch("app.exotel.phone_settings", return_value=AUTH):
            with TestClient(create_app(self.store, self.connector)) as client:
                for rate in (44100, 48000):
                    with client.websocket_connect("/exotel/voice", headers=HEADER) as socket:
                        socket.send_json({"event": "start", "stream_sid": "stream", "start": {"media_format": {"sample_rate": rate}}})
                        with self.assertRaises(WebSocketDisconnect): socket.receive_json()
            self.assertEqual(self.sent, [])

    def test_caller_metadata_selects_private_onboarding_without_exposing_profile_in_logs(self):
        caller = "+919876543219"
        private_name = "PRIVATE-DEMO-NAME"
        with patch("app.exotel.phone_settings", return_value=AUTH), patch("app.voice.settings", return_value={"key": "test-key", "model": DEFAULT_MODEL}), self.assertLogs("bachat.phone", level="INFO") as logs:
            app = create_app(self.store, self.connector)
            with TestClient(app) as client:
                for returning in (False, True):
                    with client.websocket_connect("/exotel/voice", headers=HEADER) as socket:
                        socket.send_json({"event": "start", "stream_sid": "stream", "start": {
                            "from": caller, "media_format": {"encoding": "base64", "sample_rate": 16000}}})
                        self.assertEqual(socket.receive_json()["event"], "media")
                        self.assertEqual(socket.receive_json()["event"], "mark")
                        setup = next(message["setup"] for message in reversed(self.sent) if "setup" in message)
                        names = {item["name"] for item in setup["tools"][0]["functionDeclarations"]}
                        self.assertIn("save_profile_answer", names)
                        greeting = next(message["clientContent"] for message in reversed(self.sent) if "clientContent" in message)
                        self.assertNotIn(caller, json.dumps(setup))
                        self.assertNotIn(private_name, json.dumps(greeting))
                        if not returning:
                            self.assertIn("Aapka naam kya hai?", json.dumps(greeting))
                            app.state.profiles.bind(caller).save_answer("name", private_name)
                        else:
                            self.assertIn("previous profile", json.dumps(greeting))
                        socket.send_json({"event": "stop"})
                        with self.assertRaises(WebSocketDisconnect): socket.receive_json()
            output = "\n".join(logs.output)
            self.assertIn('"status": "first_call"', output)
            self.assertIn('"status": "returning"', output)
            self.assertNotIn(caller, output)
            self.assertNotIn(private_name, output)

    def test_startup_probe_requires_authentication_and_does_not_allocate_call(self):
        with patch("app.exotel.phone_settings", return_value=AUTH), self.assertLogs("bachat.phone", level="INFO") as logs:
            app = create_app(self.store, self.connector)
            with TestClient(app) as client:
                for auth in ({}, {"authorization": "Basic PRIVATE-WRONG-CREDENTIAL"}):
                    with self.assertRaises(WebSocketDisconnect):
                        with client.websocket_connect("/exotel/voice", headers={**auth, "x-bachat-health-check": "1"}): pass
                # Probing readiness must also work while the one permitted call is connected.
                with client.websocket_connect("/exotel/voice", headers=HEADER):
                    self.assertEqual(len(app.state.connections), 1)
                    with client.websocket_connect("/exotel/voice", headers={**HEADER, "x-bachat-health-check": "1"}) as probe:
                        self.assertEqual(probe.receive_json(), {"event": "adapter_ready"})
                        with self.assertRaises(WebSocketDisconnect) as closed: probe.receive_json()
                        self.assertEqual(closed.exception.code, 1000)
                    self.assertEqual(len(app.state.connections), 1)
                self.assertFalse(app.state.connections)
                self.assertFalse(app.state.voice.active)
                self.assertEqual(self.sent, [])
            output = "\n".join(logs.output)
            self.assertEqual(output.count('"event": "authentication_rejected"'), 2)
            self.assertIn("startup_probe_accepted", output)
            for private in ("PRIVATE-WRONG-CREDENTIAL", HEADER["authorization"], AUTH["EXOTEL_WS_PASSWORD"]):
                self.assertNotIn(private, output)

    def test_documented_base64_and_raw_pcm_labels_reach_gemini(self):
        with patch("app.exotel.phone_settings", return_value=AUTH), patch("app.voice.settings", return_value={"key": "test-key", "model": DEFAULT_MODEL}), self.assertLogs("bachat.phone", level="INFO") as logs:
            with TestClient(create_app(self.store, self.connector)) as client:
                for encoding, rate in (("base64", 8000), ("BASE64", 16000), ("audio/x-raw", 24000), ("raw", 16000), ("audio/x-l16;rate=16000", 16000)):
                    with self.subTest(encoding=encoding, rate=rate), client.websocket_connect("/exotel/voice", headers=HEADER) as socket:
                        socket.send_json({"event": "start", "stream_sid": "stream", "start": {
                            "from": "PRIVATE-CALLER", "custom_parameters": {"secret": "PRIVATE-SECRET"},
                            "media_format": {"encoding": encoding, "sample_rate": rate, "bit_rate": "128kbps"}}})
                        media = socket.receive_json()
                        pcm = base64.b64decode(media["media"]["payload"])
                        self.assertEqual(len(pcm), 3200)
                        self.assertEqual(pcm[:2], b"\x01\x00")
                        while (event := socket.receive_json())["event"] == "media":
                            self.assertEqual(len(base64.b64decode(event["media"]["payload"])), 3200)
                        self.assertEqual(event["event"], "mark")
                        socket.send_json({"event": "stop"})
                        with self.assertRaises(WebSocketDisconnect): socket.receive_json()
            output = "\n".join(logs.output)
            self.assertIn('"encoding": "base64"', output)
            self.assertIn('"has_parameters": true', output)
            self.assertEqual(output.count('"event": "gemini_ready"'), 5)
            for private in ("PRIVATE-CALLER", "PRIVATE-SECRET", "128kbps"):
                self.assertNotIn(private, output)

    def test_compressed_codecs_and_conflicting_parameters_do_not_contact_gemini(self):
        with patch("app.exotel.phone_settings", return_value=AUTH), self.assertLogs("bachat.phone", level="INFO"):
            with TestClient(create_app(self.store, self.connector)) as client:
                for encoding in ("audio/x-mulaw", "audio/x-alaw", "audio/l16", "opus", "audio/pcm;rate=8000", "audio/x-raw;secret=PRIVATE"):
                    with self.subTest(encoding=encoding), client.websocket_connect("/exotel/voice", headers=HEADER) as socket:
                        socket.send_json({"event": "start", "stream_sid": "stream", "start": {
                            "media_format": {"encoding": encoding, "sample_rate": 16000}}})
                        with self.assertRaises(WebSocketDisconnect): socket.receive_json()
            self.assertEqual(self.sent, [])

    def test_diagnostics_never_echo_credentials_caller_or_metadata_values(self):
        private = "PRIVATE-CALLER-AND-SECRET-DO-NOT-LOG"
        with patch("app.exotel.phone_settings", return_value=AUTH), self.assertLogs("bachat.phone", level="INFO") as logs:
            with TestClient(create_app(self.store, self.connector)) as client:
                with self.assertRaises(WebSocketDisconnect):
                    with client.websocket_connect("/exotel/voice?secret=" + private,
                                                  headers={"authorization": private}): pass
                with client.websocket_connect("/exotel/voice?sample-rate=16000", headers=HEADER) as socket:
                    socket.send_json({"event": "start", "stream_sid": private,
                                      "start": {"from": private, "to": private, "call_sid": private,
                                                "custom_parameters": {"secret": private},
                                                "media_format": {"encoding": private, "sample_rate": 16000}}})
                    with self.assertRaises(WebSocketDisconnect): socket.receive_json()
            output = "\n".join(logs.output)
            self.assertNotIn(private, output)
            self.assertNotIn(HEADER["authorization"], output)
            self.assertNotIn(AUTH["EXOTEL_WS_PASSWORD"], output)
            for event in ("authentication_rejected", "websocket_accepted", "invalid_start", "unsupported_audio_encoding", "connection_closed"):
                self.assertIn(event, output)
            self.assertEqual(self.sent, [])

    def test_http_diagnostics_keep_routes_hidden_and_do_not_echo_private_request_data(self):
        private = "PRIVATE-CALLER-AND-SECRET"
        with patch("app.exotel.phone_settings", return_value=AUTH), self.assertLogs("bachat.phone", level="INFO") as logs:
            with TestClient(create_app(self.store, self.connector)) as client:
                for path in ("/exotel/voice", "/", "/" + private):
                    response = client.get(path, params={"CallFrom": private, "token": private},
                                          headers={"authorization": private})
                    self.assertEqual(response.status_code, 404)
            output = "\n".join(logs.output)
            self.assertIn("phone_http_request", output)
            self.assertIn("websocket_required", output)
            self.assertIn("unsupported_http_route", output)
            self.assertNotIn(private, output)
            self.assertNotIn("CallFrom", output)
            self.assertNotIn("authorization", output)
            self.assertIn('"at_utc":', output)
            self.assertEqual(self.sent, [])

    def test_diagnostics_for_successful_relay_and_safe_provider_closure(self):
        with patch("app.exotel.phone_settings", return_value=AUTH), patch("app.voice.settings", return_value={"key": "SECRET-GEMINI-KEY", "model": DEFAULT_MODEL}), self.assertLogs("bachat.phone", level="INFO") as logs:
            with TestClient(create_app(self.store, self.connector)) as client:
                with client.websocket_connect("/exotel/voice?sample-rate=16000", headers=HEADER) as socket:
                    socket.send_json({"event": "start", "stream_sid": "PRIVATE-SID", "start": {}})
                    socket.receive_json(); socket.receive_json()
                    socket.send_json({"event": "stop", "stop": {"reason": "PRIVATE-CALLER-TEXT"}})
                    with self.assertRaises(WebSocketDisconnect): socket.receive_json()
            output = "\n".join(logs.output)
            for private in ("SECRET-GEMINI-KEY", "PRIVATE-SID", "PRIVATE-CALLER-TEXT"):
                self.assertNotIn(private, output)
            for event in ("start_validated", "gemini_connecting", "gemini_ready", "first_audio_sent_to_exotel", "provider_stop", "unspecified", "connection_closed"):
                self.assertIn(event, output)

    def test_diagnostics_invalid_audio_does_not_echo_payload(self):
        with patch("app.exotel.phone_settings", return_value=AUTH), patch("app.voice.settings", return_value={"key": "test-key", "model": DEFAULT_MODEL}), self.assertLogs("bachat.phone", level="INFO") as logs:
            with TestClient(create_app(self.store, self.connector)) as client:
                with client.websocket_connect("/exotel/voice?sample-rate=16000", headers=HEADER) as socket:
                    socket.send_json({"event": "start", "stream_sid": "PRIVATE-SID", "start": {}})
                    socket.receive_json(); socket.receive_json()
                    socket.send_json({"event": "media", "media": {"payload": "PRIVATE-AUDIO-PAYLOAD???"}})
                    with self.assertRaises(WebSocketDisconnect): socket.receive_json()
            output = "\n".join(logs.output)
            self.assertIn("invalid_base64", output)
            self.assertIn("invalid_provider_audio", output)
            self.assertNotIn("PRIVATE-AUDIO-PAYLOAD", output)
            self.assertNotIn("PRIVATE-SID", output)


if __name__ == "__main__": unittest.main()
