import asyncio
from contextlib import asynccontextmanager
import json
import unittest

from scripts.exotel_check import probe


class ReadinessTests(unittest.IsolatedAsyncioTestCase):
    async def test_authenticated_probe_uses_header_and_no_provider_or_gemini_start(self):
        sent = []
        class Socket:
            async def recv(self): return '{"event":"adapter_ready"}'
            async def send(self, data): sent.append(data)
        @asynccontextmanager
        async def connector(url, **kwargs):
            self.assertNotIn('PRIVATE', url)
            self.assertEqual(kwargs['additional_headers']['authorization'], 'Basic PRIVATE')
            self.assertEqual(kwargs['additional_headers']['x-bachat-health-check'], '1')
            yield Socket()
        self.assertTrue((await probe('wss://example.test/exotel/voice', 'Basic PRIVATE', connector=connector))['ready'])
        self.assertEqual(sent, [])

    async def test_failures_do_not_echo_private_exception_or_server_content(self):
        @asynccontextmanager
        async def failing(url, **kwargs):
            raise OSError('PRIVATE-URL-PASSWORD')
            yield
        result = await probe('wss://example.test', 'Basic PRIVATE', connector=failing)
        self.assertEqual(result, {'ready': False, 'reason': 'network_or_protocol_unavailable'})
        class Socket:
            async def recv(self): return '{"private":"PRIVATE-CALLER"}'
        @asynccontextmanager
        async def unexpected(url, **kwargs): yield Socket()
        result = await probe('wss://example.test', 'Basic PRIVATE', connector=unexpected)
        self.assertEqual(result['reason'], 'unexpected_readiness_response')
        self.assertNotIn('PRIVATE', json.dumps(result))

    async def test_probe_has_bounded_timeout(self):
        class Socket:
            async def recv(self): await asyncio.Event().wait()
        @asynccontextmanager
        async def waiting(url, **kwargs): yield Socket()
        result = await probe('wss://example.test', 'Basic PRIVATE', connector=waiting, timeout=.01)
        self.assertEqual(result, {'ready': False, 'reason': 'readiness_timeout'})
