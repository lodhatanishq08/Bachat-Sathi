# Step 2: talk to Saathi with Gemini

## What you can test

- Hindi/Hinglish/English conversation with your computer's microphone and speakers.
- Start, end, mute, listening/speaking status, and live captions.
- Ask about your saved goal, progress, or weekly amount.
- Propose a savings entry, correct its amount, then explicitly confirm it after readback.
- See a pending-entry card before saving; discard it by button or voice.
- See confirmed entries update the dashboard and persist after refresh.

This is a single-user localhost prototype. It records self-reported savings, does not move money, and does not make telephone calls. Create your goal through the form first. Use sample information.

## 1. Add your Gemini key locally

1. Open [Google AI Studio](https://aistudio.google.com/apikey) and create a Gemini API key in your own project.
2. To try free usage, use a project with available free-tier model access and quota. Do not enable paid billing just to follow this demo. If your project already uses paid billing, its rates apply.
3. Open `D:\Bachat-Sathi\.env` in your local editor. It already exists. Fill in these settings, keeping the actual key private:

```dotenv
GEMINI_API_KEY=your_key_here
GEMINI_LIVE_MODEL=gemini-2.5-flash-native-audio-preview-12-2025
```

4. Save the file. Do not paste the actual key into chat or browser JavaScript. `.env` is ignored by Git. Old OpenAI settings are ignored by this version.

Google lists free-tier input/output for this native-audio model, subject to project access and quotas. Free-tier content may be used to improve Google's products. Use sample data. There is no automatic paid-provider fallback; that does not prevent charges on a billing-enabled Google project. See [Google's pricing and data-use table](https://ai.google.dev/gemini-api/docs/pricing).

## 2. Start the updated application

If an older application is running in a terminal, stop it with Ctrl+C first. Open PowerShell and run:

```powershell
cd D:\Bachat-Sathi
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

Open [Bachat Saathi](http://127.0.0.1:8000) in Chrome or Edge. Hard-refresh with Ctrl+Shift+R to replace old scripts. Keep the server terminal running.

Click **Check setup** under **Gemini setup**. “Ready to connect” means the key was found locally; a real connection still needs to verify access and quota. The server rereads the key at setup checks and new sessions, so changing just the key does not require a restart.

Click **Talk to Saathi**, then allow microphone access. Headphones help prevent echo. If playback is blocked, click **Enable Saathi's audio**.

## 3. Test the conversation

Use your existing sample goal and note the current total. You do not need to replace the goal or delete its history.

1. Say **“Maine kitna bachaya?”** The spoken total should match the dashboard.
2. Say **“Aaj pachaas rupaye bachaye.”** Expect a **₹50.00 awaiting confirmation** card. The saved total must remain unchanged.
3. Say **“Nahi, tees rupaye.”** Expect the pending amount to change to **₹30.00**. Wait for Saathi to read it back and ask for confirmation.
4. Say **“Haan, record kar do.”** Expect exactly one ₹30 entry and a total increase of ₹30.
5. Ask **“Har hafte kitna bachana padega?”** Compare the answer with the weekly amount on the dashboard.
6. Propose another amount, then say **“Cancel kar do.”** No new entry should appear. Also try **Discard pending entry**.
7. Ask a question and interrupt the answer. Saathi should stop queued playback and listen. Captions can contain generated text that was not spoken; interrupted text is labelled.
8. Try **Mute microphone**, then unmute. End with **End conversation** and check that the browser's microphone indicator turns off.
9. Refresh the page. Only confirmed entries should remain.

Sessions end after at most five minutes. An unfinished proposal is discarded when the session ends; confirmed entries remain saved.

## If something fails

| What you see | What to do |
| --- | --- |
| Setup needed | Save GEMINI_API_KEY in the local .env, then click Check setup |
| Microphone denied | Allow microphone access for localhost in the browser's site permissions |
| No sound | Use Enable Saathi's audio and check the output device/volume |
| Quota exhausted | Check AI Studio usage and retry after quota resets; no paid fallback starts |
| Key or access rejected | Check the key's project and API restrictions in AI Studio |
| Model/setup rejected | Check the configured Live model and your project's access |
| Server unavailable or old provider UI | Restart the server and hard-refresh the browser |
| Another session open | End the other tab's conversation, or wait for its five-minute cap |

If reporting an error, share the visible message only, never the API key.

## Automated checks and their limits

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --test tests/voice-client.test.cjs
```

Checks use temporary ledgers and mocked Gemini/browser events. They cover prepare/correct/confirm/cancel, duplicate prevention, key redaction, cross-origin rejection, audio relay, interruption cleanup, microphone cleanup, quota errors, and microphone resampling. They do not prove real model access, Hindi recognition, naturalness, latency, or device audio quality. Complete the manual voice test before presenting a live demo.

On 8 October 2026, all 26 Python checks and 11 JavaScript checks passed. A separate real Gemini greeting probe also succeeded: the backend received audio, captions, and a completed response using the configured key and a temporary ledger. This verifies access and response streaming; the microphone conversation above still needs your manual test.

## How this version works

The browser captures mono audio with an AudioWorklet, resamples it to PCM16 at 16 kHz, and sends it over a local WebSocket to FastAPI. FastAPI opens an authenticated Gemini Live WebSocket and relays audio. Returned PCM16 at 24 kHz plays through the browser's Web Audio API. Provider interruption events clear queued playback.

Gemini calls approved savings tools on the backend. The backend validates arguments, keeps pending confirmation IDs in memory, and performs exact ledger calculations in integer paise. Browser messages cannot directly invoke arbitrary tools. Corrections invalidate earlier proposals, and repeated successful requests do not create duplicate ledger entries.

Confirmation requires a completed assistant response and evidence of a later user turn. Because captions can arrive late, the server can also use new voiced-audio samples after the response as a turn indicator. These checks do not independently determine whether spoken words mean “yes,” nor prove the exact readback was heard. The model's instructions handle that interpretation. This is a prototype entry-confirmation flow, not payment authorization.

The app does not write audio or transcripts to disk. Google processes audio and requested savings details under the project's terms. Captions remain on the page until a new conversation or refresh. The key stays server-side. Restarting the server ends in-memory voice sessions. Keep this unauthenticated demo on localhost.

Official references:

- [Gemini Live API overview](https://ai.google.dev/gemini-api/docs/live-api)
- [Live tool use](https://ai.google.dev/gemini-api/docs/live-api/tools)
- [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)

After you have tested Step 2, the next milestone to explain and authorize is a real phone call followed by a missed-call callback.
