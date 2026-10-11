# Bachat Saathi

A local savings-coach prototype, built one visible step at a time.

## Step 1 — savings foundation

Create one goal, record savings, and see progress and history. SQLite persists the entries across refreshes and restarts. Amounts are stored as integer paise. Repeating a savings request with the same request ID does not duplicate it.

This is a single-user local demo with sample data. It does not move money, provide bank balances, or authenticate users. Keep it bound to localhost; authentication and user separation must be added before sharing it publicly.

## Step 2 — browser voice

The Gemini Live voice controls, captions, and savings tools are implemented. Live voice needs a Gemini API key with access and available quota for the configured model. Eligible projects can try the model's free tier; this is not unlimited free usage. Read [STEP-2.md](STEP-2.md) for setup and the manual conversation test. No telephone provider is needed yet.

Step 2 now uses smaller audio packets, faster turn detection, a **Finish speaking** button, and separate caption/reply timings. Risky investment questions offer a live associate, with an explicit message that human support is not connected to this demo. Follow the latency and fallback checks in [STEP-2.md](STEP-2.md).

Voice now collects and confirms a first-conversation profile, resumes returning
users, and calculates encouraging savings timelines from a comfortable budget.
Phone callers have separate private ledgers; the existing browser ledger is
preserved. See [PROFILE-WORKFLOW.md](PROFILE-WORKFLOW.md) for the flow and manual
tests, including homemakers with zero personal income and challenging deadlines.

## Start on Windows

Open PowerShell in `D:\Bachat-Sathi` and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\start.ps1
```

Open http://127.0.0.1:8000. Keep the terminal running. Press Ctrl+C to stop. After updating application code, stop the old server and run the script again; hard-refresh the browser with Ctrl+Shift+R.

The script creates `.venv` if needed and installs the current dependencies from `requirements.txt`. If dependency installation was interrupted, run `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` and restart.

## Manual checks

1. Create a goal named `School fees`, with target `6000`, and a date after today.
2. Click `₹50`, then `Record savings`. Expect ₹50 saved, ₹5,950 remaining, and one history entry.
3. Record ₹20. Expect ₹70 saved, ₹5,930 remaining, and two history entries.
4. Refresh. The goal and both entries should remain.
5. Try a negative amount or more than two decimal places. The form should reject it.

No microphone or API key is needed for the savings forms. Voice uses separate controls and leaves manual entry available.

## Tests

The authenticated Exotel phone adapter is a separate server on port **8001**.
Launch the adapter and tunnel together with
`powershell -ExecutionPolicy Bypass -File .\start-phone-demo.ps1`.
The background processes continue when the launching terminal/chat closes.
After a fresh tunnel starts, update Exotel using `tmp/exotel-connection.txt`.
Wait for **READY**, which verifies the authenticated adapter and public tunnel
without starting Gemini. Check again after a network interruption with the same
command plus `-Status`. Keep the laptop awake: closing its lid can put it to sleep.
See [EXOTEL.md](EXOTEL.md) for its private connection URL, tunnel and manual call
test. Only this adapter is exposed; the browser demo stays on localhost:8000.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --test tests/voice-client.test.cjs
```

## Next visible milestones

- Complete the real handset profile, returning-caller and encouraging-plan tests in [PROFILE-WORKFLOW.md](PROFILE-WORKFLOW.md).
- Next phone milestone: missed-call callback integration; direct phone conversation is already implemented.

The database is at `data/bachat.sqlite3` and is ignored by Git. Keep credentials in a local `.env` when needed later; never paste API keys into chat or browser code.
