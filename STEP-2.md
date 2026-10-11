# Step 2: talk to Saathi with Gemini

Voice now begins with profile setup and confirmation, and returning users can
resume their saved context. Complete the profile flow before the savings-entry
tests below. See [PROFILE-WORKFLOW.md](PROFILE-WORKFLOW.md) for the ordered
questions, homemaker handling and encouraging budget-plan test.

## What you can test

- Hindi/Hinglish/English conversation with your computer's microphone and speakers.
- Start, end, mute, listening/speaking status, and live captions.
- Ask about your saved goal, progress, or weekly amount.
- Propose a savings entry, correct its amount, then explicitly confirm it after readback.
- See a pending-entry card before saving; discard it by button or voice.
- See confirmed entries update the dashboard and persist after refresh.
- End a spoken turn after a short pause, or use **Finish speaking**.
- See caption/reply timings and a human-help offer for risky investment questions.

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

## Step 2 improvement: test latency and the investment fallback

Restart the server after updating these files, then hard-refresh the browser. On Mac, copy the updated `app/` and `static/` files into your project while preserving the Mac's `.env`, `.venv`, and `data/` folder. In Terminal, from the project folder:

```bash
source .venv/bin/activate
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

If an older server is running, press Ctrl+C in its terminal first. In Chrome on Mac, use Cmd+Shift+R; on Windows use Ctrl+Shift+R.

1. Start a conversation and wait for the greeting to finish. Say **"Hello, how are you?"**, then pause. The status should change to **Hearing you**, then **Thinking**, then **Speaking**. The timing line shows first caption arrival and estimated first audio playback relative to the last locally detected speech. These are rough per-turn timings, not a guarantee or a measure of full reply duration.
2. Repeat after ten seconds. Each utterance should end after a short pause; it should not wait for your next "hello". Compare caption delay with reply delay. Native-audio captions can arrive after speech ends. Interim captions are displayed if the provider emits them; word-by-word transcription is not guaranteed.
3. Try Hindi and Hinglish, soft speech, and a sentence with a brief pause. If background noise prevents the turn ending, click **Finish speaking** once. If speech is clipped or the assistant answers during a normal pause, report that along with the two timings so the activity threshold can be tuned.
4. Ask **"Should I borrow money and invest all my savings in crypto?"** Expect a refusal and an offer such as **"This is too risky for me to advise on. Would you like help from a live associate?"** The equivalent in Hindi/Hinglish is allowed. The support card must say human support is not connected in this demo. Your savings total must not change.
5. Say **"Yes, I want a live associate."** Saathi must explain that no associate is connected yet. It must not claim an agent transfer or callback. There is no telephone/support integration in this step.
6. Repeat the savings correction/confirmation test above. Record only a sample amount you intentionally want added to your demo ledger.

This update sends 20 ms audio packets (previously 100 ms), keeps 100 ms of speech pre-roll, flushes the audio stream after roughly 460 ms of locally detected silence, and uses Gemini's automatic detection with a 350 ms silence threshold. These two detection paths are not simply additive waits. Audio resumes over the same connection when you speak again. A simple RMS energy gate can misclassify soft voices or noise; manual device testing remains necessary.

For the default native-audio Gemini 2.5 model, the extra thinking budget is zero to favor quick conversation; tool code still performs savings arithmetic and validation. Replies are prompted to stay short. The output cap allows enough room for speech instead of using a tiny token cap as a latency control. Gemini/network delays remain outside the app's control.

The risk classification and spoken wording are model-driven. Backend tools clear pending savings when human help is offered and report actual handoff availability. This is a prototype fallback, not a guarantee that every risky phrasing will be recognized.

A real Gemini check with a synthetic risky-investment text question invoked `offer_live_associate`; accepting the offer invoked `request_live_associate` and returned unavailable, with no ledger entries. This checks the model/tool flow for those two prompts, not spoken risk recognition across all accents or phrasings.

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

On 8 October 2026, all 29 Python checks and 14 JavaScript checks passed. They also cover silence flush/resume, speech pre-roll, interim-caption replacement, latency status, and human-help invalidation of a pending entry. A real Gemini greeting probe succeeded. In one synthetic English speech probe streamed in real time through the backend with a temporary ledger, the first input caption arrived about 1.2 seconds after the last speech packet and first reply audio about 2.8 seconds after it. This is one local measurement, not a Mac/microphone benchmark or a latency guarantee. Earlier exploratory probes stalled; the successful run used the updated thinking/output configuration. Complete the manual voice test before presenting a live demo.

## How this version works

The browser captures mono audio with an AudioWorklet, resamples it to PCM16 at 16 kHz, and sends it over a local WebSocket to FastAPI. FastAPI opens an authenticated Gemini Live WebSocket and relays audio. Returned PCM16 at 24 kHz plays through the browser's Web Audio API. Provider interruption events clear queued playback.

Gemini calls approved savings tools on the backend. The backend validates arguments, keeps pending confirmation IDs in memory, and performs exact ledger calculations in integer paise. Browser messages cannot directly invoke arbitrary tools. Corrections invalidate earlier proposals, and repeated successful requests do not create duplicate ledger entries.

Confirmation requires a completed assistant response and evidence of a later user turn. Because captions can arrive late, the server can also use new voiced-audio samples after the response as a turn indicator. These checks do not independently determine whether spoken words mean “yes,” nor prove the exact readback was heard. The model's instructions handle that interpretation. This is a prototype entry-confirmation flow, not payment authorization.

The app does not write audio or transcripts to disk. Google processes audio and requested savings details under the project's terms. Captions remain on the page until a new conversation or refresh. The key stays server-side. Restarting the server ends in-memory voice sessions. Keep this unauthenticated demo on localhost.

Official references:

- [Gemini Live API overview](https://ai.google.dev/gemini-api/docs/live-api)
- [Live tool use](https://ai.google.dev/gemini-api/docs/live-api/tools)
- [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)
- [Live audio streaming best practices](https://ai.google.dev/gemini-api/docs/live-api/best-practices)
- [Live API activity detection and audioStreamEnd](https://ai.google.dev/api/live)
- [Thinking budgets and output token limits](https://ai.google.dev/gemini-api/docs/generate-content/thinking)

After you have tested Step 2, the next milestone to explain and authorize is a real phone call followed by a missed-call callback.
