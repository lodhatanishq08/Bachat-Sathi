# Exotel Voicebot adapter — first phone integration

The phone server runs separately from the browser app. It exposes only
`/exotel/voice` as an authenticated WebSocket. Dashboard, static files, savings
HTTP API, OpenAPI and documentation routes return 404 on the phone port.

## Current public connection

- Local port: **8001**, bound to **127.0.0.1**.
- Public endpoint: `wss://HOST/exotel/voice?sample-rate=16000`. The launcher prints
  the current HOST. Quick Tunnel addresses from an earlier session may no longer
  work; always use the current private connection file.
- **The endpoint alone will reject a connection.** Open the locally generated
  `tmp/exotel-connection.txt` and copy its entire single line into Exotel.
  That line includes the dedicated authentication credentials.
- The complete URL has the form
  `wss://USER:PASSWORD@HOST/exotel/voice?sample-rate=16000`.
  Exotel sends these credentials as the HTTP Basic Authorization header during
  the WebSocket handshake. We reject absent/wrong credentials before connecting
  to Gemini. Credentials in a query parameter are not accepted.
- Connection credentials are `EXOTEL_WS_USER` and `EXOTEL_WS_PASSWORD` in `.env`.
  These are **our adapter's credentials**, not Exotel REST API credentials or the
  Gemini API key. Do not paste them in chat/screenshots.

The tunnel is temporary: keep the adapter and cloudflared processes running and
this Windows computer awake/online. Creating another quick tunnel changes its
hostname. This URL is hosted on this Windows machine; launching a copy on Mac
does not move the existing tunnel there.

## Windows launch

Recommended for the jury/demo: start both phone processes in the background with
one command. They continue when the launching terminal/chat closes. Running it
again reuses the live adapter/tunnel and preserves credentials and saved data:

```powershell
cd D:\Bachat-Sathi
powershell -ExecutionPolicy Bypass -File .\start-phone-demo.ps1
```

The launcher prints the public host and writes the complete authenticated URL to
`tmp/exotel-connection.txt` without printing credentials. It prints **READY** only
after authenticated local and public WebSocket checks pass. These checks do not
start Gemini, consume a call slot, or interrupt a connected caller. READY proves
the adapter/tunnel respond; Gemini availability and Exotel's saved flow still
need a real call. It exposes only port
8001, uses HTTP/2 over IPv4, and stores non-secret process IDs in
`tmp/exotel-runtime.json`. Startup logs are in `tmp/phone-server-*.err.log` and
`tmp/phone-tunnel-*.log`; call diagnostics remain in `tmp/exotel-diagnostics.jsonl`.
Info-level tunnel logging is enforced to avoid debug request/header logging.

If the tunnel died or the PC restarted, rerun the launcher and copy the updated
connection file into Exotel's Voicebot URL, then save the flow. Quick Tunnel
hostnames change on a fresh tunnel. Keep the PC awake and connected to the
internet. The launcher does not install a Windows service or run after reboot.

Restarting only the adapter, or rerunning the launcher while its tunnel is alive,
keeps the same hostname. Each newly created Quick Tunnel requires updating
Exotel's **entire** Voicebot URL and saving the flow again. See
[Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).
For an unchanged hostname, use a named Cloudflare Tunnel with a permanent public
hostname, or host the adapter on an always-on server with a stable WebSocket URL.
A stable hostname by itself cannot keep a sleeping laptop's backend available.

Before testing after waking the laptop, run:

```powershell
powershell -ExecutionPolicy Bypass -File .\start-phone-demo.ps1 -Status
```

This checks readiness without starting/stopping processes or changing the URL.
If it fails, restore internet access and rerun the normal launcher. It allows the
existing tunnel time to reconnect before reporting NOT READY; it does not replace
a live tunnel just because a network check failed. If a reused server is running
old adapter code after an update, restart that phone server while preserving the
tunnel before launching again.

For the demo, keep the laptop plugged in with the lid open. Alternatively, go to
Control Panel > Hardware and Sound > Power Options > Choose what closing the lid
does, set **Plugged in: Do nothing**, and save. Also check plugged-in sleep timeouts
in Windows power settings. Closing the terminal is different from closing the
lid: background processes survive the former, but sleep interrupts networking.
No Windows power settings are changed by these scripts.

If the first attempt only rings, note its exact time and compare it with
`websocket_accepted` in the safe diagnostics. Without that event, the attempt did
not reach this adapter; inspect Exotel's saved flow, test number/PIN and call
record. Do not treat a second successful call as proof that the first one warmed
up Gemini. With an accepted connection, use `gemini_ready`, audio events and
closure reasons to identify the failing stage.

To stop only the processes recorded by this launcher (checked against process
creation times and identities), leaving the browser app running:

```powershell
powershell -ExecutionPolicy Bypass -File .\start-phone-demo.ps1 -Stop
```

The foreground adapter-only option is also available. Its terminal and a
separate tunnel terminal must stay running:

From the project directory:

```powershell
cd D:\Bachat-Sathi
powershell -ExecutionPolicy Bypass -File .\start-exotel.ps1
```

Or use the explicit server command (after local credential/demo initialization):

```powershell
.\.venv\Scripts\python.exe scripts/exotel_setup.py
.\.venv\Scripts\python.exe -m uvicorn app.exotel:app --host 127.0.0.1 --port 8001 --workers 1 --ws-max-size 262144 --ws-max-queue 8 --no-access-log --log-level warning
```

In another terminal, expose **only port 8001**:

```powershell
.\tmp\cloudflared.exe tunnel --url http://127.0.0.1:8001 --protocol http2 --no-autoupdate --logfile tmp/exotel-tunnel.log
```

The agent downloaded the Windows cloudflared binary from Cloudflare's official
GitHub releases into the ignored `tmp/` folder. It is not a system service.
After starting a new tunnel, substitute its printed HTTPS base address here:

```powershell
.\.venv\Scripts\python.exe scripts/exotel_setup.py --public-url https://YOUR-NEW-HOST.trycloudflare.com
```

This rewrites the private connection file without displaying the password.
Keep the browser app on localhost:8000; do not tunnel that port.

## Mac launch, if you choose to host it there

Copy `app/`, `scripts/`, and the current dependency files into the Mac project.
Preserve the Mac's `.env` and `.venv`. From that folder:

```bash
source .venv/bin/activate
python scripts/exotel_setup.py
python -m uvicorn app.exotel:app --host 127.0.0.1 --port 8001 --workers 1 --ws-max-size 262144 --ws-max-queue 8 --no-access-log --log-level warning
```

Use a Mac installation of cloudflared from the official distribution and start:

```bash
cloudflared tunnel --url http://127.0.0.1:8001 --protocol http2 --no-autoupdate
```

Then run `python scripts/exotel_setup.py --public-url https://YOUR-NEW-HOST.trycloudflare.com`
to produce a URL matching the Mac credentials and tunnel.

## Manual Exotel setup and test

1. In the **Voicebot** applet settings, paste the entire single line from
   `tmp/exotel-connection.txt` into its static URL field. Preserve the username,
   password, path and `sample-rate=16000`. Never paste the Gemini key here.
2. Select **Hangup** as the next applet after Voicebot. Leave call recording off
   for the demo. Save the flow.
3. Use Exotel's **Test out** option for this saved flow and follow the dashboard's
   trial-number/PIN instructions. Or associate an available ExoPhone with this
   flow and call it. Do not assume a shared trial number is a dedicated number.
4. Listen for Saathi's AI introduction and first-profile question. Answer name,
   age, profession, personal income, goal/purpose, unnecessary spending and any
   additional information. Optional answers can be skipped. Confirm the summary
   only after it finishes playing. See [PROFILE-WORKFLOW.md](PROFILE-WORKFLOW.md).
5. Ask to track your own goal, supplying its target and timeframe. New phone
   callers have their own empty ledger, independent of the browser and legacy
   sample ledger. Ask “Maine kitna bachaya?” after setting the goal.
6. Say “Aaj tees rupaye bachaye.” Wait for the amount and confirmation question
   to finish playing, then say “Haan, record kar do.” Ask the total again. Expect
   one ₹30 entry. This intentionally writes only your phone caller's ledger.
7. Interrupt a reply: Exotel should clear queued audio. Hang up, call again,
   say the same preferred name and verify your personal total persists.
8. Ask a risky investment question and accept human help. Expect the existing
   risk fallback and a clear statement that a live associate is unavailable.

One caller at a time, five-minute assistant session limit. Profiles are persisted
using an opaque lookup key from authenticated Exotel caller metadata; returning
callers confirm their name before stored details are used. This is demo
recognition, not strong user authentication. Missing caller metadata or a name
mismatch uses a temporary profile/ledger for that call. Existing sample data is
preserved. The adapter still does not make outbound calls, access a bank, transfer
to a live associate or implement missed-call callbacks.

## Audio and confirmation handling

- Reuses `VoiceService`, the Gemini model/settings/key, approved savings tools,
  exact ledger calculations, short responses and investment fallback.
- Accepts Exotel connected/start/media/mark/dtmf/stop messages. Negotiates mono
  signed PCM16 little-endian at 8, 16 or 24 kHz from start metadata, defaulting to
  URL rate then 8 kHz. Unsupported codecs/rates are rejected.
- Supports Exotel's `base64` start encoding label: this describes transport of
  PCM16LE, not a compressed audio codec. Payloads are base64-decoded exactly once;
  the existing PCM resampler handles rate conversion. Also accepts the provider's
  `raw`, `audio/x-raw` and signed-linear PCM aliases. Labels are normalized for
  case/whitespace; optional MIME `rate`/`channels` must match negotiated settings.
  Unknown codecs and conflicting/unknown MIME parameters still fail closed.
- Converts incoming audio to Gemini's 16 kHz and outgoing 24 kHz audio to the
  negotiated phone rate. Uses streaming weighted averaging without `audioop`.
- Uses the browser's short-pause energy policy: 100 ms pre-roll, 40 ms activation,
  460 ms silence before flushing Gemini audio. Soft speech/noise needs real
  handset testing. Carrier audio may already be narrowband even when 16 kHz is
  requested; resampling cannot restore lost detail.
- Outgoing audio packets are at least 3200 bytes and multiples of 320, including
  zero-padding the final partial packet. This is 100 ms at 16 kHz / 200 ms at 8 kHz.
- Gemini interruption sends Exotel `clear` and discards locally buffered output.
- Outgoing `sequence_number`, media `chunk` and `timestamp` are JSON strings,
  matching Exotel's official Gemini bridge, including control-event sequences.
- Sends playback `mark` at response completion. A pending savings or profile readback only
  becomes confirmable after its matching Exotel mark returns. Interrupted or
  superseded marks cannot validate an old proposal. The model still interprets
  the caller's affirmative words; this remains a demo, not payment authorization.
- No recordings, captions, caller numbers or ledger state are sent as extra
  events to the phone socket. Application errors are logged in redacted form.

## Diagnosing a call that disconnects

Safe structured diagnostics are written to `tmp/exotel-diagnostics.jsonl` and the
phone adapter's terminal, even with Uvicorn at warning level. Restart the phone
adapter after changing `app/exotel.py`; keep the existing tunnel running so its
URL stays the same. Watch the diagnostic file in a separate PowerShell terminal:

```powershell
Get-Content -LiteralPath D:\Bachat-Sathi\tmp\exotel-diagnostics.jsonl -Tail 15 -Wait
```

Each attempt has a random local `connection` label, unrelated to caller/call IDs.
Logs include fixed event/reason codes, UTC timestamps, elapsed milliseconds, validated audio rate,
packet counts and numeric WebSocket close codes. `audio_encoding_declared` records
only a codec label from a fixed vocabulary and whether MIME parameters exist;
unknown labels become `unrecognized`. Parameter values are never echoed.
Logs do not include URLs,
Authorization headers, passwords, API keys, caller numbers, provider IDs, custom
parameters, transcripts, audio payloads or raw exception/remote close strings.

| Last diagnostic | What it establishes |
| --- | --- |
| No new event for the call | The call did not reach this route; check the saved Voicebot flow, URL and tunnel |
| `phone_http_request` with `websocket_required` | Exotel requested `/exotel/voice` using HTTP(S); use the authenticated `wss://` URL in static mode. HTTP still returns 404 |
| `phone_http_request` with `unsupported_http_route` | An HTTP request reached the phone server at the root or another route; no path/query/header values are retained |
| `authentication_rejected` | Authorization header is missing/invalid or local credentials are unconfigured; keep authentication enabled |
| `websocket_accepted` then `invalid_start` | Provider connected but start metadata/event validation failed; the fixed reason identifies the field |
| `audio_encoding_declared` | Safe encoding classification; Exotel's `base64` label means base64-wrapped PCM16LE on this integration |
| `gemini_connecting` then `assistant_error` | Gemini setup failed; reason distinguishes quota, access, model/setup, timeout or generic connection error |
| `gemini_ready` and `first_audio_sent_to_exotel` | AI audio was generated and delivered to the provider socket |
| `provider_stop` / `provider_disconnected` | Exotel/peer stopped the stream or closed the socket; the adapter does not know the carrier reason |
| `invalid_audio` | Provider message/audio format failed validation; no payload is logged |
| `connection_closed` | Final reason and input/output counts for that attempt |

Place one test call and note whether the greeting was the Exotel Greeting applet
or Saathi's generated AI introduction. If there are no incoming logs, inspect the
flow/provider call result with credentials and phone numbers hidden. An Exotel
Greeting applet completing is not evidence that the Voicebot connected.

If the phone keeps ringing without being answered and there is no new adapter
connection, retry via **App Bazaar → saved Bachat-Saathi flow → Test out**, using
the trial number/PIN currently displayed there. Keep the authenticated Voicebot
URL unchanged. That attempt has not yet reached the WebSocket or Gemini; check
Exotel's call result/account routing rather than changing the AI key or codec.

## Automated checks

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --test tests/voice-client.test.cjs
```

Tests cover authentication rejection, hidden HTTP routes, session limits,
resampling across packet boundaries, stream conversion, silence flush/resume,
audio interruption and playback acknowledgements. Real provider/carrier calling
must still be tested using the steps above.

On 9 October 2026, all **46 Python and 14 JavaScript checks passed**. A synthetic
Exotel-shaped client connected through the actual public WSS tunnel using Basic
authentication and the real configured Gemini assistant: it received greeting
audio and a reply to synthetic English speech, with two completed playback marks.
Unauthenticated WSS was rejected and public dashboard/API/static routes returned
404. This verifies the public adapter/Gemini path, not a completed Exotel PSTN call.

The real Exotel diagnostic call declared **`base64`, 16000 Hz, mono**. After
supporting that label it reached Gemini readiness and generated media, but Exotel
stopped approximately 130 ms after the first outgoing media packet. We then
corrected outgoing sequence/chunk fields to strings, as in Exotel's official
Gemini bridge. A fresh synthetic test through the public tunnel using `base64`
received **106 greeting media packets, 56 reply packets and two completed marks**;
unauthenticated connections and hidden HTTP routes remained blocked. The next
phone attempt rang without connecting and produced no adapter connection, so
PSTN playback after the string-field correction is still unverified.

Official references:

- [Exotel Voicebot protocol, Basic authentication and sample rates](https://support.exotel.com/support/solutions/articles/3000108630-working-with-the-stream-and-voicebot-applet)
- [Exotel StreamKit start example declaring base64 with PCM16 media](https://docs.exotel.com/exotel-agentstream/streamkit-cloud)
- [Exotel's official Gemini bridge packet format](https://github.com/exotel/Agent-Stream/blob/main/integrations/gemini-live/server.js)
- [Cloudflare temporary Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)
- [Official cloudflared downloads](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/)
