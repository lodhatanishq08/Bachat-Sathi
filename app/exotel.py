"""Isolated Exotel Voicebot server: authenticated PCM WebSocket only.

Run one worker on 127.0.0.1:8001 and tunnel that port, never app.main.
Caller profiles and ledgers are separate from the browser demo. No audio/captions are saved.
"""
import asyncio
import base64
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import hmac
import json
import logging
import os
from pathlib import Path
import struct
import time
from uuid import uuid4

from dotenv import dotenv_values
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from websockets.exceptions import ConnectionClosed

from app.savings import SavingsStore
from app.voice import ROOT, session_config
from app.profiles import CallerProfiles
from app.onboarding import PersonalizedVoiceService

LOG = logging.getLogger("bachat.phone")
LOG.setLevel(logging.INFO)
LOG.propagate = False


def configure_diagnostics():
    if LOG.handlers: return
    folder = ROOT / "tmp"
    folder.mkdir(exist_ok=True)
    handler = logging.FileHandler(folder / "exotel-diagnostics.jsonl", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(message)s"))
    LOG.addHandler(handler)
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter("%(message)s"))
    LOG.addHandler(console)


class Trace:
    """Only fixed event/reason codes, safe numeric metrics and a random local ID.

    Never pass headers, URL, caller/stream IDs, event bodies, exception strings,
    transcripts or audio here. Metadata values are classified, not echoed.
    """
    def __init__(self):
        self.id = uuid4().hex[:12]
        self.started = time.monotonic()

    def log(self, event, **fields):
        LOG.info(json.dumps({"event": event, "connection": self.id,
                             "at_utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
                             "elapsed_ms": round((time.monotonic() - self.started) * 1000), **fields}))


class ProtocolFailure(ValueError):
    """Reason is an internal constant, never provider-supplied text."""
    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


def safe_close_code(code):
    return code if isinstance(code, int) and 1000 <= code <= 4999 else "unknown"


PCM_ENCODINGS = ("audio/x-l16", "audio/pcm", "pcm", "slin", "raw/slin", "linear16",
                 "audio/x-slin", "pcm_s16le", "raw", "audio/x-raw", "base64")
# Exotel StreamKit can declare "base64" (the transport encoding) while the
# underlying media is still PCM16LE. Decode once in ExotelPeer.receive_text;
# do not treat it as a compressed codec or decode the PCM bytes a second time.
# https://docs.exotel.com/exotel-agentstream/streamkit-cloud


def declared_encoding(value):
    """Inspect only codec names from a fixed vocabulary; never echo arbitrary text."""
    if value is None or value == "": return "unspecified"
    if not isinstance(value, str) or len(value) > 256: return "unrecognized"
    label = value.partition(";")[0].strip().lower()
    known = (*PCM_ENCODINGS, "audio/l16", "s16le", "pcm16", "pcm16le", "lpcm",
             "audio/x-mulaw", "audio/pcmu", "mulaw", "ulaw", "pcmu",
             "audio/x-alaw", "audio/pcma", "alaw", "pcma")
    return label if label in known else "unrecognized"


def pcm_encoding(value, rate):
    """Validate PCM aliases and MIME parameters before handling bytes as PCM16LE."""
    label = declared_encoding(value)
    if label == "unspecified": return "audio/x-l16"  # Exotel's documented default.
    if label not in PCM_ENCODINGS: raise ProtocolFailure("unsupported_audio_encoding")
    seen = set()
    for part in value.split(";")[1:]:
        key, separator, parameter = part.strip().lower().partition("=")
        if not separator or key in seen: raise ProtocolFailure("invalid_encoding_parameters")
        seen.add(key)
        # Exact vocabulary only: no loose coercion, unknown fields or endian guesses.
        allowed = {"rate": str(rate), "channels": "1"}
        if key not in allowed or parameter.strip() != allowed[key]:
            raise ProtocolFailure("unsupported_encoding_parameters")
    return label


def assistant_error_category(message):
    # VoiceService supplies redacted messages; still log categories only.
    text = message.lower()
    if "quota" in text: return "gemini_quota_exhausted"
    if "rejected this key" in text: return "gemini_access_rejected"
    if "rejected the live setup" in text or "did not finish voice setup" in text: return "gemini_setup_rejected"
    if "timed out" in text or "session limit" in text: return "assistant_timeout"
    if "add gemini_api_key" in text: return "gemini_key_missing"
    if "connection failed" in text: return "gemini_connection_failed"
    return "assistant_error"


def phone_settings():
    local = dotenv_values(ROOT / ".env")
    return {name: (os.environ.get(name) or local.get(name) or "").strip()
            for name in ("EXOTEL_WS_USER", "EXOTEL_WS_PASSWORD", "EXOTEL_PHONE_DB")}


def authenticated(header, config):
    user, password = config["EXOTEL_WS_USER"], config["EXOTEL_WS_PASSWORD"]
    if not user or len(password) < 32 or not header or len(header) > 2048:
        return False
    try:
        scheme, encoded = header.split(" ", 1)
        if scheme.lower() != "basic": return False
        credentials = base64.b64decode(encoded, validate=True)
        expected = f"{user}:{password}".encode()
        return hmac.compare_digest(credentials, expected)
    except (ValueError, TypeError):
        return False


class PCMResampler:
    """Streaming weighted averaging, including packet-boundary state.

    For phone-band audio: averaging for downsampling, sample hold for upsampling.
    Does not depend on audioop (removed in Python 3.13).
    """
    def __init__(self, source_rate, target_rate):
        self.source_rate, self.target_rate = source_rate, target_rate
        self.weight = 0
        self.total = 0

    def feed(self, data):
        if len(data) % 2: raise ValueError("Odd PCM length")
        if self.source_rate == self.target_rate: return data
        output = bytearray()
        for (sample,) in struct.iter_unpack("<h", data):
            remaining = self.target_rate
            while remaining:
                take = min(remaining, self.source_rate - self.weight)
                self.total += sample * take
                self.weight += take
                remaining -= take
                if self.weight == self.source_rate:
                    output.extend(struct.pack("<h", max(-32768, min(32767, round(self.total / self.source_rate)))))
                    self.weight = self.total = 0
        return bytes(output)


def phone_config(model):
    config = session_config(model)
    config["systemInstruction"]["parts"].append({"text": """You are speaking over a telephone, not a browser. There is no web form available to the caller. Profile setup and a personal savings goal are available through tools when the session supplies a profile. If no financial goal exists, ask for a target and timeframe after profile completion and use create_personal_goal; never tell the phone caller to use a browser form. Caller ID is demo recognition, not verified identity. Bank access, missed-call callbacks and live human transfers are not implemented. Never claim those actions occurred. All saved figures track self-reported savings, not a bank balance. Never claim the legacy sample goal belongs to a caller."""})
    return config


class ExotelPeer:
    """Translate provider messages to/from the existing VoiceService interface."""
    def __init__(self, socket, stream_id, rate, trace=None):
        self.socket, self.stream_id, self.rate = socket, stream_id, rate
        self.incoming = PCMResampler(rate, 16000)
        self.outgoing = PCMResampler(24000, rate)
        self.input_packets = deque()
        self.input_buffer = bytearray()
        self.pre_roll = deque(maxlen=5)
        self.speech_active = False
        self.voiced_ms = self.silence_ms = 0
        self.output_buffer = bytearray()
        self.sequence = 0
        self.chunk = 0
        self.samples_sent = 0
        self.closed = False
        self.marks = 0
        self.last_error = None
        self.session = None
        self.pending_marks = {}
        self.trace = trace or Trace()
        self.close_reason = "assistant_session_ended"
        self.gemini_ready = False
        self.received_media = 0
        self.received_marks = 0

    def invalid_audio(self, reason):
        self.close_reason = "invalid_provider_audio"
        self.trace.log("invalid_audio", reason=reason)
        raise ProtocolFailure(reason)

    async def accept(self): pass  # Endpoint already authenticated and accepted.

    async def close(self, code=1000):
        if not self.closed:
            self.closed = True
            await self.socket.close(code=code)

    async def receive_text(self):
        while not self.input_packets:
            try: message = json.loads(await self.socket.receive_text())
            except json.JSONDecodeError: self.invalid_audio("invalid_json")
            if not isinstance(message, dict): self.invalid_audio("event_not_object")
            if message.get("stream_sid") not in (None, self.stream_id):
                self.invalid_audio("stream_mismatch")
            event = message.get("event")
            if event == "stop":
                reason = message.get("stop", {}).get("reason") if isinstance(message.get("stop"), dict) else None
                reason = reason if reason in ("stopped", "callended") else "unspecified"
                self.close_reason = "provider_stop"
                self.trace.log("provider_stop", reason=reason)
                return '{"type":"end"}'
            if event == "mark":
                mark = message.get("mark", {})
                if not isinstance(mark, dict) or not isinstance(mark.get("name"), str): self.invalid_audio("invalid_mark")
                self.received_marks += 1
                self.trace.log("playback_acknowledged", count=self.received_marks)
                confirmation = self.pending_marks.pop(mark.get("name"), None)
                if self.session:
                    for pending in (self.session.pending, self.session.profile_confirmation):
                        if confirmation and pending and pending["confirmation_id"] == confirmation:
                            pending["readback_complete"] = True
                            pending["readback_speech_samples"] = self.session.speech_samples
                continue
            if event in ("dtmf", "connected"): continue
            if event != "media": self.invalid_audio("unexpected_event")
            media = message.get("media", {})
            if not isinstance(media, dict): self.invalid_audio("media_not_object")
            payload = media.get("payload")
            if not isinstance(payload, str) or not 0 < len(payload) <= 140000:
                self.invalid_audio("invalid_payload_size_or_type")
            try: pcm = base64.b64decode(payload, validate=True)
            except (ValueError, TypeError): self.invalid_audio("invalid_base64")
            if not pcm or len(pcm) > 100000 or len(pcm) % 2:
                self.invalid_audio("invalid_pcm_size")
            self.received_media += 1
            if self.received_media == 1: self.trace.log("first_provider_audio")
            self.input_buffer.extend(self.incoming.feed(pcm))
            # Split incoming provider frames to meet the existing relay limits.
            while len(self.input_buffer) >= 640:
                packet = bytes(self.input_buffer[:640])
                del self.input_buffer[:640]
                self.capture(packet)
        return self.input_packets.popleft()

    def queue_audio(self, packet):
        self.input_packets.append(json.dumps({"type": "audio", "data": base64.b64encode(packet).decode()}))

    def capture(self, packet):
        # Same short-pause policy as browser voice: 40 ms activation, 100 ms
        # pre-roll, stream flush after 460 ms silence. No audio recording.
        samples = struct.unpack("<320h", packet)
        voiced = sum(value * value for value in samples) / 320 >= 400 ** 2
        if not self.speech_active:
            self.pre_roll.append(packet)
            self.voiced_ms = self.voiced_ms + 20 if voiced else 0
            if self.voiced_ms < 40: return
            self.speech_active = True
            self.silence_ms = 0
            for buffered in self.pre_roll: self.queue_audio(buffered)
            self.pre_roll.clear()
            return
        self.queue_audio(packet)
        self.silence_ms = 0 if voiced else self.silence_ms + 20
        if self.silence_ms >= 460:
            self.input_packets.append('{"type":"finish"}')
            self.speech_active = False
            self.voiced_ms = self.silence_ms = 0

    async def event(self, name, **fields):
        self.sequence += 1
        await self.socket.send_json({"event": name, "sequence_number": str(self.sequence), "stream_sid": self.stream_id, **fields})
        if name == "media" and self.chunk == 1: self.trace.log("first_audio_sent_to_exotel")

    async def flush_audio(self, final=False):
        # Exotel recommends >=3200 bytes, multiples of 320. At 16k this is 100 ms.
        if final and self.output_buffer:
            self.output_buffer.extend(b"\0" * (-len(self.output_buffer) % 3200))
        while len(self.output_buffer) >= 3200:
            pcm = bytes(self.output_buffer[:3200])
            del self.output_buffer[:3200]
            self.chunk += 1
            await self.event("media", media={"chunk": str(self.chunk), "timestamp": str(self.samples_sent * 1000 // self.rate), "payload": base64.b64encode(pcm).decode()})
            self.samples_sent += len(pcm) // 2

    async def send_json(self, message):
        if message["type"] == "ready":
            self.gemini_ready = True
            self.trace.log("gemini_ready")
            return
        if message["type"] == "error":
            self.last_error = message["message"]
            reason = assistant_error_category(self.last_error)
            if self.close_reason == "assistant_session_ended": self.close_reason = reason
            self.trace.log("assistant_error", reason=reason)
            return
        if message["type"] != "content": return  # No ledger, key or caption events on phone socket.
        content = message["content"]
        if content.get("interrupted"):
            self.trace.log("playback_interrupted")
            self.output_buffer.clear()
            self.pending_marks.clear()
            self.outgoing = PCMResampler(24000, self.rate)
            await self.event("clear")
        else:
            for part in content.get("modelTurn", {}).get("parts", []):
                audio = part.get("inlineData", {})
                if not audio.get("data"): continue
                mime = audio.get("mimeType", "audio/pcm;rate=24000")
                if mime not in ("audio/pcm;rate=24000", "audio/pcm"):
                    raise ValueError("Unsupported Gemini audio")
                pcm = base64.b64decode(audio["data"], validate=True)
                self.output_buffer.extend(self.outgoing.feed(pcm))
                await self.flush_audio()
        if content.get("turnComplete") and not content.get("interrupted"):
            await self.flush_audio(final=True)
            self.marks += 1
            name = f"reply-{self.marks}"
            if self.session and self.session.pending and self.session.readback_seen:
                self.pending_marks[name] = self.session.pending["confirmation_id"]
            if self.session and self.session.profile_confirmation and self.session.profile_confirmation["readback_seen"]:
                self.pending_marks[name] = self.session.profile_confirmation["confirmation_id"]
            await self.event("mark", mark={"name": name})


class PhoneVoiceService(PersonalizedVoiceService):
    async def from_browser(self, peer, upstream, session):
        peer.session = session
        try:
            await super().from_browser(peer, upstream, session)
        except WebSocketDisconnect as error:
            peer.close_reason = "provider_websocket_disconnected"
            peer.trace.log("provider_disconnected", close_code=safe_close_code(error.code))
            raise

    async def from_gemini(self, peer, upstream, session):
        try:
            await super().from_gemini(peer, upstream, session)
            peer.close_reason = "gemini_stream_ended"
            peer.trace.log("gemini_stream_ended")
        except ConnectionClosed as error:
            peer.close_reason = "gemini_websocket_closed"
            code = error.rcvd.code if error.rcvd else None
            peer.trace.log("gemini_disconnected", close_code=safe_close_code(code))
            raise

    def observe_content(self, session, content):
        super().observe_content(session, content)
        if content.get("turnComplete") and session.pending:
            # Generation completing does not mean Exotel played the readback.
            # A matching provider playback mark opens the confirmation gate.
            session.pending["readback_complete"] = False
        if content.get("turnComplete") and session.profile_confirmation:
            session.profile_confirmation["readback_complete"] = False


def create_app(store=None, connector=None):
    configure_diagnostics()
    config = phone_settings()
    # No import of app.main: no dashboard/static/savings API can enter this server.
    store = store or SavingsStore(config["EXOTEL_PHONE_DB"] or ROOT / "data" / "phone-demo.sqlite3")
    profiles = CallerProfiles(store.path)
    options = {"config_factory": phone_config,
               "profile_factory": lambda peer: peer.profile_context,
               "greeting": "Greet me briefly in Hindi. Introduce yourself as Bachat Saathi, an AI savings assistant. Say this is a demo using a sample savings goal and ask how you can help. Do not mention a browser."}
    if connector: options["connector"] = connector
    service = PhoneVoiceService(store, **options)
    connections = set()

    @asynccontextmanager
    async def lifespan(app):
        Trace().log("adapter_started", port=8001)
        yield
        for socket in list(connections):
            try: await socket.close(code=1001)
            except (RuntimeError, WebSocketDisconnect): pass

    app = FastAPI(title="Bachat Saathi phone adapter", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.voice = service
    app.state.connections = connections
    app.state.profiles = profiles

    @app.middleware("http")
    async def diagnose_http_request(request, call_next):
        # Exotel's HTTPS resolver mode expects JSON containing a WSS URL. This
        # adapter intentionally provides only WSS, so retain 404 and classify
        # HTTP attempts without logging any path, query, headers or caller data.
        target = "voice_endpoint" if request.url.path == "/exotel/voice" else "root" if request.url.path == "/" else "other"
        Trace().log("phone_http_request", target=target,
                    reason="websocket_required" if target == "voice_endpoint" else "unsupported_http_route")
        return await call_next(request)

    @app.websocket("/exotel/voice")
    async def voice(socket: WebSocket):
        trace = Trace()
        config = phone_settings()
        if not authenticated(socket.headers.get("authorization"), config):
            reason = "credentials_not_configured" if not config["EXOTEL_WS_USER"] or len(config["EXOTEL_WS_PASSWORD"]) < 32 else "missing_authorization" if not socket.headers.get("authorization") else "invalid_authorization"
            trace.log("authentication_rejected", reason=reason)
            await socket.close(code=1008)  # Reject before handshake / Gemini usage.
            return
        # Authenticated startup check only; no caller/session/Gemini allocation.
        # It can verify readiness while the single permitted call is active.
        if socket.headers.get("x-bachat-health-check") == "1":
            await socket.accept()
            trace.log("startup_probe_accepted")
            await socket.send_json({"event": "adapter_ready"})
            await socket.close(code=1000)
            return
        # One caller across handshake and Gemini setup, not just after start.
        if connections:
            trace.log("connection_rejected", reason="another_call_active")
            await socket.close(code=1013)
            return
        connections.add(socket)
        peer = None
        stage = "start"
        close_reason = "session_ended"
        try:
            await socket.accept()
            trace.log("websocket_accepted")
            async with asyncio.timeout(10):
                message = json.loads(await socket.receive_text())
                if not isinstance(message, dict): raise ProtocolFailure("event_not_object")
                if message.get("event") == "connected":
                    trace.log("provider_connected")
                    message = json.loads(await socket.receive_text())
                if not isinstance(message, dict): raise ProtocolFailure("event_not_object")
                if message.get("event") != "start": raise ProtocolFailure("expected_start")
                start = message.get("start", {})
                if not isinstance(start, dict): raise ProtocolFailure("start_not_object")
                stream = start.get("stream_sid") or message.get("stream_sid")
                if not isinstance(stream, str) or not 1 <= len(stream) <= 128:
                    raise ProtocolFailure("missing_or_invalid_stream_id")
                if message.get("stream_sid") not in (None, stream): raise ProtocolFailure("stream_mismatch")
                fmt = start.get("media_format", {})
                if not isinstance(fmt, dict): raise ProtocolFailure("media_format_not_object")
                raw_encoding = fmt.get("encoding")
                trace.log("audio_encoding_declared", encoding=declared_encoding(raw_encoding),
                          has_parameters=isinstance(raw_encoding, str) and ";" in raw_encoding)
                try: rate = int(fmt.get("sample_rate") or socket.query_params.get("sample-rate") or 8000)
                except (ValueError, TypeError): raise ProtocolFailure("sample_rate_not_numeric") from None
                if rate not in (8000, 16000, 24000): raise ProtocolFailure("unsupported_sample_rate")
                try: channels = int(fmt.get("channels", 1))
                except (ValueError, TypeError): raise ProtocolFailure("channels_not_numeric") from None
                if channels != 1: raise ProtocolFailure("unsupported_channel_count")
                pcm_encoding(raw_encoding, rate)
                trace.log("start_validated", sample_rate=rate, channels=1, encoding="pcm16")
            stage = "assistant"
            peer = ExotelPeer(socket, stream, rate, trace)
            peer.profile_context = profiles.bind(start.get("from"))
            profile_state = peer.profile_context.state()["status"]
            trace.log("profile_selected", status="returning" if profile_state == "confirm_returning_name" else "first_call" if peer.profile_context.key else "anonymous")
            trace.log("gemini_connecting")
            await service.handle(peer)
        except WebSocketDisconnect as error:
            close_reason = "provider_disconnected_before_start"
            trace.log("provider_disconnected", close_code=safe_close_code(error.code))
        except (ValueError, TypeError, KeyError, TimeoutError) as error:
            reason = error.reason if isinstance(error, ProtocolFailure) else "start_timeout" if isinstance(error, TimeoutError) else "malformed_event_or_metadata"
            close_reason = "invalid_start" if stage == "start" else "adapter_error"
            trace.log(close_reason, reason=reason)
            try: await socket.close(code=1008)
            except (RuntimeError, WebSocketDisconnect): pass
        finally:
            trace.log("connection_closed", reason=peer.close_reason if peer else close_reason,
                      gemini_ready=peer.gemini_ready if peer else False,
                      received_media=peer.received_media if peer else 0,
                      sent_media=peer.chunk if peer else 0)
            connections.discard(socket)
            if peer and not peer.closed:
                try: await peer.close()
                except (RuntimeError, WebSocketDisconnect): pass

    return app


app = create_app()
