"""Verify phone readiness without Gemini usage, audio, or credential output."""
import argparse
import asyncio
import base64
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlsplit, unquote, parse_qs

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dotenv import dotenv_values
from websockets.asyncio.client import connect
from websockets.exceptions import InvalidStatus
from app.voice import ROOT, SOCKET_LOGGER


def configuration(local=False):
    values = dotenv_values(ROOT / '.env')
    user, password = [(os.environ.get(name) or values.get(name) or '').strip()
                      for name in ('EXOTEL_WS_USER', 'EXOTEL_WS_PASSWORD')]
    if not user or len(password) < 32:
        return None, None, 'credentials_not_configured'
    if local:
        url = 'ws://127.0.0.1:8001/exotel/voice?sample-rate=16000'
    else:
        saved = ROOT / 'tmp' / 'exotel-connection.txt'
        if not saved.exists(): return None, None, 'connection_file_missing'
        try:
            address = urlsplit(saved.read_text(encoding='utf-8').strip())
            if (address.scheme != 'wss' or not address.hostname or address.path != '/exotel/voice'
                    or address.fragment or parse_qs(address.query).get('sample-rate') != ['16000']):
                return None, None, 'invalid_connection_file'
            if unquote(address.username or '') != user or unquote(address.password or '') != password:
                return None, None, 'connection_file_credentials_mismatch'
            # No credentials in the network URL, logs or exception strings.
            url = f'wss://{address.hostname}/exotel/voice?sample-rate=16000'
        except (ValueError, OSError):
            return None, None, 'invalid_connection_file'
    header = 'Basic ' + base64.b64encode(f'{user}:{password}'.encode()).decode()
    return url, header, None


async def probe(url, authorization, *, connector=connect, timeout=8):
    try:
        async with asyncio.timeout(timeout):
            async with connector(url, additional_headers={'authorization': authorization,
                                  'x-bachat-health-check': '1'}, logger=SOCKET_LOGGER,
                                  open_timeout=timeout) as socket:
                message = json.loads(await socket.recv())
                if message != {'event': 'adapter_ready'}:
                    return {'ready': False, 'reason': 'unexpected_readiness_response'}
                return {'ready': True, 'reason': 'authenticated_phone_ready'}
    except InvalidStatus as error:
        status = error.response.status_code
        reason = 'authentication_rejected' if status in (401, 403) else 'wrong_route' if status == 404 else 'tunnel_or_server_unavailable'
        return {'ready': False, 'reason': reason}
    except TimeoutError:
        return {'ready': False, 'reason': 'readiness_timeout'}
    except Exception:
        return {'ready': False, 'reason': 'network_or_protocol_unavailable'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local', action='store_true', help='Check localhost instead of the public tunnel')
    args = parser.parse_args()
    url, header, error = configuration(args.local)
    result = {'ready': False, 'reason': error} if error else asyncio.run(probe(url, header))
    print(json.dumps(result))
    return 0 if result['ready'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
