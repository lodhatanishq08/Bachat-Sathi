# Profile setup and encouraging savings plans

Gemini Live now uses ordered profile tools and deterministic budget calculations.
The audio model, authenticated Exotel URL, port 8001 and audio packet format are
unchanged. This is an application behavior change, not model training.

## First conversation

Saathi identifies itself as an AI and briefly explains whether the optional
profile answers will be remembered. It asks one question at a time:

1. Name or preferred alias.
2. Age (optional).
3. Profession, including homemaking.
4. Personal monthly income (optional). Explicit zero income is valid; homemaking
   alone does not imply zero income. Household savings are discussed separately.
5. Savings goal or purpose.
6. Where the user feels money is spent unnecessarily.
7. Additional information, with “nothing else” treated as a skipped field.

It saves only answers supplied by the user, resumes unfinished profiles, then
reads a brief summary and asks whether it is correct. Completion requires a
separate affirmative reply. On the phone, the summary must finish playing and its
Exotel playback mark must return before confirmation is allowed. Corrections
invalidate the old confirmation. A confirmed profile ends with:

“Aapka profile tayyar hai. Aaj aap mujhse kya madad chahte hain?”

The goal/purpose answer is not a financial ledger goal. When the user wants to
track it, Saathi asks for a target and timeframe, then creates a personal goal.
Saving entries still require the existing amount readback and explicit agreement.
Completing a profile never records savings or transfers money.

## Returning callers and storage

For direct inbound calls, the adapter uses Exotel's authenticated `start.from`
metadata for a private HMAC lookup key (see the official
[Exotel start-event protocol](https://developer.exotel.com/docs/agentstream/websocket-protocol)).
Neither the number nor profile answers are
logged. Profile answers and completion state are stored in the configured phone
database (default `data/phone-demo.sqlite3`). Personal ledgers are under
`data/phone-demo.callers/`, named using opaque keys. Existing legacy sample entries
remain intact and are not assigned to new callers.

A returning caller first says their name. A matching name restores the saved
profile or its next unfinished question; completed profiles do not repeat setup.
A mismatched name starts a temporary profile and ledger for the current call and
leaves the original untouched. Name comparison ignores case and extra spaces;
different spellings or transliterations can result in a mismatch. If caller
metadata is missing/invalid, the profile and ledger are temporary and are removed
when the conversation ends. No caller number is requested aloud as a workaround.

Caller ID and a name check are demo recognition, not strong identity
authentication. Shared/reassigned phone numbers need stronger user verification
before production. The lookup salt is stored in the profile database independently
of WebSocket credentials; preserve that database when backing up profiles.
Do not delete the database or callers folder to reset a demo with saved data.

Browser conversations have their own local profile in `data/bachat.sqlite3` and
preserve the existing browser ledger. Browser and phone profiles are independent.
Profile data is sent to Gemini to support the conversation; raw recordings and
transcripts are not stored by this application. Fields are optional except a
preferred name, and user-provided notes cannot override assistant instructions.

## Encouragement with calculated timelines

The assistant acknowledges the goal, explains a shortfall gently and asks about
existing savings, essential expenses and a comfortable saving budget. It never
assumes the full salary can be saved or promises extra income or investment
returns. A difficult deadline alone does not trigger the risky-investment fallback.

For a ₹1,00,000 target in 3 months, starting from zero, the calculation is about
₹33,333 per month. With ₹20,000 monthly resources, Saathi explains that the deadline
is challenging and offers to find a practical timeline. It asks what the caller
can comfortably save after essentials. At a user-confirmed ₹5,000 per month, the
estimate is 20 months, conditional on regular saving and unchanged circumstances.
Existing savings and additional funds explicitly supplied by the user change the
calculation. Unknown values remain unknown or are labelled as illustrative
assumptions. No plan tool writes savings to the ledger.

Example tone:

“Aapka goal achha hai. Teen mahine ka target thoda challenging hai. Agar aap
har mahine ₹5,000 aaraam se bacha paate hain, toh lagbhag 20 mahine ka plan
banta hai. Kya hum isse shuru karein?”

Risky investments still trigger the offer of human help, with an honest statement
that no live associate is connected. Bank access and missed-call callbacks are
not added by this change.

## Manual test

After loading the updated phone server, keep the tunnel running and use the same
saved Exotel URL. For browser testing, restart the browser backend and refresh.

1. Call and answer the questions with fictional demo details. Test a homemaker
   with zero personal income; Saathi must not keep asking for a salary.
2. Skip an optional question. Give “nothing else” for additional information.
3. Correct one answer during the summary. Agree only after the corrected summary
   finishes playing. Expect the completion message and today's-help question.
4. Hang up and call again from the same number. Say the same preferred name;
   expect welcome/resume instead of all seven questions.
5. Ask: “Meri aamdani ₹20,000 hai; mujhe teen mahine mein ek lakh bachana hai.”
   Give zero existing savings, ₹15,000 monthly expenses and a ₹5,000 savings
   budget when asked. Expect a supportive explanation and approximately 20
   months; no guaranteed 3-month outcome or 5-month salary-only claim.
6. Ask to create your financial goal and record a small fictional amount. Confirm
   only after the amount readback finishes. Reconnect and verify your own total.
7. Test a different caller or a different name. Saved details from the original
   profile must not be disclosed or assigned to them.

Automated checks cover field order, skips, zero income, restart persistence,
separate caller ledgers, anonymous cleanup, profile and savings confirmation,
playback acknowledgements, risky-help cancellation and budget arithmetic. These
checks do not prove speech recognition or wording for every accent/phrasing.

Validation on 2026-10-09: 68 Python tests and 14 JavaScript tests passed. A real
Gemini session using fictional text inputs saved all seven profile answers,
confirmed the profile and used calculate_savings_plan to return 20 months, with
no tool errors. A synthetic Exotel-shaped client through the public tunnel
received greeting and reply audio and two playback marks; unauthenticated
connections were rejected and browser routes returned 404. These are not a
substitute for the handset onboarding and returning-caller tests above.
