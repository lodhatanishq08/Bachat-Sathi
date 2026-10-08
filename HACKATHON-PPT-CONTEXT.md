# Bachat Saathi: Full Project Context for Hackathon PPT Generation

Prepared: 8 October 2026  
Project: Bachat Saathi / बचत साथी  
Category: FinTech, financial inclusion, conversational AI  
Original problem statement: Micro-Savings Goal Planner for Domestic Workers via Missed-Call Interface  
Purpose: A self-contained source brief for generating a hackathon presentation, speaker notes, demo narrative, and judge Q&A.

## 1. How to use this document

Use this brief to build a presentation about the problem, product vision, prototype, and next milestones. It incorporates the supplied Bachat-Saathi.pdf, the user's decision to add natural voice conversation, and the code currently present in the project.

Keep these three labels distinct throughout the presentation:

- **Implemented:** present in the local prototype; validation limits are stated below.
- **In validation:** code exists, but the complete live experience has not been demonstrated successfully.
- **Planned:** part of the product vision or future work, not a delivered feature.

The original PDF is a concept and hackathon guide, not evidence that every feature has been built. Its original keypad-first approach has been extended by the user's request for conversational AI. The selected voice provider is now **Gemini Live**. The README and Step 2 setup guide have been updated for Gemini.

This document is a PPT source brief, not an instruction to implement or deploy future features. Do not invent users, partnerships, revenue, market figures, performance measurements, or successful telephone demonstrations.

## 2. Project identity and pitch

### One-line description

Bachat Saathi is a voice-based savings companion designed to help domestic workers set goals, record small amounts they have saved, and understand their progress through simple conversations.

### Product vision

A worker gives a missed call, receives a callback, and speaks to an AI savings companion in familiar language. She can ask about a goal, record money already set aside, correct a misunderstood amount, and hear what remains to save.

### Current prototype description

A local web application supports one savings goal, a persistent savings ledger, and progress calculations. A Gemini Live browser voice integration has been written and is undergoing validation. Real phone calls and missed-call callbacks are the next delivery channel to build.

### Tagline options

- Small savings. Meaningful goals.
- आपकी बचत, आपका कल
- A savings companion, one conversation at a time.

### 30-second pitch

“For a domestic worker with irregular income, saving for school fees can mean putting aside a little whenever money is available. Bachat Saathi makes that progress easier to follow through conversation. It records self-reported savings, explains how much remains, and asks for confirmation before adding an entry. Our local savings prototype is working, and we are validating its Gemini voice layer. The next step is missed-call access, so the same experience can reach people through a basic phone.”

## 3. The problem

The design starts with domestic workers who may face a combination of irregular income, limited reading confidence, shared phone access, and little time to learn another application. These are design assumptions drawn from the project concept, not findings from a completed user study.

The central problem is maintaining a clear connection between small savings today and an important expense in the future.

Relevant difficulties to investigate with users:

- Irregular income makes a fixed contribution difficult to maintain.
- Small amounts set aside on different days are easy to lose track of.
- A person may know the target but not the remaining amount or weekly pace required.
- Forms and unfamiliar menus can create friction.
- Shared phones make private access and spoken balance disclosures important design concerns.
- A missed week can discourage someone if the product responds with pressure or judgement.

The product hypothesis is that a short, understandable conversation can make recording savings and checking progress easier. Whether this improves saving behaviour must be tested.

## 4. Target users and illustrative persona

### Primary audience

Domestic workers who want to save towards a concrete household goal and would prefer spoken interaction to a complex app.

### Possible later audiences

Street vendors, construction workers, other informal workers, and self-help group members. These are expansion possibilities, not current customer segments with validated demand.

### Illustrative persona: Sunita

Sunita is a fictional domestic worker with variable income who wants to save for her daughter's school fees. She has access to a basic or shared family phone and prefers speaking in Hindi to entering information in forms.

For an illustrative story, use a ₹12,000 goal over six months. These are scenario values, not a real customer's finances. Avoid copying the PDF's July deadline into a current demo; use a future date when setting up the actual application.

Her desired experience:

1. Name the purpose of saving.
2. Record a small amount when she can afford it.
3. Hear the amount repeated before it is recorded.
4. Ask how much she has saved and how much remains.
5. Receive respectful encouragement if she falls behind.

Do not present Sunita as an interviewed user or use a stock image as a customer testimonial.

## 5. The proposed solution

Bachat Saathi combines goal tracking, a conversational interface, and a planned telephone access channel.

| User need | Product response | Current status |
| --- | --- | --- |
| A clear purpose for saving | Goal name, target amount, deadline | Implemented through a browser form |
| Flexible contributions | Record any valid supported amount, with quick amount buttons | Implemented |
| Visible progress | Saved total, remaining amount, percentage, history | Implemented |
| A simple plan | Weekly amount based on remaining target and time | Implemented |
| Spoken interaction | Gemini voice conversation with captions | In validation |
| Correct a misunderstood amount | Prepare, read back, correct, then confirm | Tool logic implemented; live speech validation pending |
| Access using a basic phone | Missed-call callback and voice session | Planned |
| Privacy on a shared phone | User verification before revealing personal details | Planned |
| Continued encouragement | Opt-in reminder or summary calls | Planned |

The current ledger records what a person says they have already set aside. It does not hold funds, debit an account, move money, verify deposits, or read a bank balance.

## 6. User journeys

### Current browser journey

1. Open the local Bachat Saathi page.
2. Create one goal using a name, target amount, and future date.
3. Record savings manually or, after successful voice setup, start a conversation.
4. Ask about progress or propose a savings entry.
5. For a voice entry, hear the readback and correct the amount if necessary.
6. Explicitly confirm the latest amount in a later conversational turn.
7. See the dashboard and history update.
8. End the conversation; confirmed entries remain after refresh.

### Planned telephone journey

1. A worker gives a missed call to an appropriate local service number.
2. The service initiates a callback through a telephony provider.
3. The worker receives an AI disclosure and completes the required identity/privacy checks.
4. She speaks about her savings goal or enters a keypad choice if a fallback is available.
5. The system reads back a proposed entry and requests confirmation.
6. It records the confirmed entry and gives a short progress update.
7. The worker can opt into suitable reminder times and end the call.

This telephone flow remains planned. The caller may not need mobile data in this design, but the service backend still needs internet connectivity, AI access, and a telephony provider. Do not describe the current browser prototype as working on every phone.

## 7. The AI layer

### Purpose

The user requested an assistant that can reason about basic requests and speak naturally, allowing corrections and follow-up questions without requiring a rigid menu for every action.

The AI interprets conversational intent, asks for clarification, manages short replies, and chooses an approved backend action. It should identify itself as AI even when its voice sounds natural.

### Example requests

| User says | Intended behaviour |
| --- | --- |
| “Maine kitna bachaya?” | Fetch and explain the saved total |
| “Aaj pachaas rupaye bachaye.” | Prepare a ₹50 entry and ask for confirmation |
| “Nahi, tees rupaye.” | Replace the pending amount with ₹30 and ask again |
| “Haan, record kar do.” | Confirm the latest proposal after readback |
| “Har hafte kitna bachana padega?” | Read the backend's weekly amount |
| “Cancel kar do.” | Discard the pending entry |
| “Is hafte bachat nahi hui.” | Respond respectfully without inventing a transaction |

### Division of responsibility

**Gemini handles:** spoken language, conversational context, clarification, tool selection, and a concise spoken response.

**The backend handles:** amount validation, exact arithmetic, goal data, proposal identifiers, confirmation state, duplicate prevention, and database writes.

The system prompt directs the model to retrieve financial figures through `get_progress`. The model should not invent totals or calculate the ledger independently. This design reduces opportunities for incorrect figures; it does not prove that hallucinations are impossible.

### Approved tools in the current code

| Tool | Role | Persistent write? |
| --- | --- | --- |
| `get_progress` | Read the current goal and calculated progress | No |
| `prepare_savings` | Validate an amount and create a pending proposal | No |
| `confirm_savings` | Record the latest proposal after confirmation checks | Yes |
| `cancel_savings` | Discard a pending proposal | No |

The tool set does not currently create goals by voice, transfer funds, query bank accounts, or provide investment recommendations.

### Conversation design

- Begin with a short AI introduction.
- Start in simple Hindi; follow the user's Hindi, Hinglish, or English.
- Keep replies brief and ask one question at a time.
- Ask when an amount is unclear.
- Repeat the exact proposed amount before recording.
- Allow corrections and interruption.
- Never shame a missed savings day.
- Never request a bank PIN, OTP, or payment credential.

Language quality, accent handling, background noise tolerance, and perceived naturalness still need live evaluation with speakers from the intended audience.

## 8. Technology and architecture

### Current stack

| Layer | Technology in the code | Purpose |
| --- | --- | --- |
| Interface | HTML, CSS, vanilla JavaScript | Forms, progress, history, captions, voice controls |
| Browser audio | Web Audio API and AudioWorklet | Microphone processing and audio playback |
| Backend | Python, FastAPI, Uvicorn | HTTP endpoints, audio relay, tool execution |
| AI connection | Gemini Live over WebSocket | Streaming voice and function-call events |
| Database | SQLite | Persistent local goal and savings entries |
| Configuration | Local `.env` and environment variables | Server-side API settings |
| Automated checks | Python unittest and Node test runner | Ledger, relay, tools, and browser-controller checks |

### Current architecture diagram

```mermaid
flowchart LR
    U[User with microphone and speakers] <--> B[Browser dashboard and voice controls]
    B <-->|HTTP: goal and savings| F[FastAPI backend]
    B <-->|Local WebSocket: audio and events| F
    F <-->|Authenticated WSS| G[Gemini Live]
    F --> T[Validated savings tools]
    T <--> D[(SQLite ledger)]
    F -->|Progress, captions, pending and saved state| B
```

The application relays browser audio through its own backend. Gemini tool calls are handled on the server. The standard API key remains on the server and is not sent to browser JavaScript.

The current audio implementation sends PCM16 audio at 16 kHz and plays received PCM16 audio at 24 kHz. Gemini's official documentation describes streaming voice over WebSockets, transcription, interruption, and tool use. These provider capabilities support the design; they do not establish measured performance for this prototype. [Google Live API overview](https://ai.google.dev/gemini-api/docs/live-api)

### Planned telephone extension

```mermaid
flowchart LR
    P[Worker's basic phone] <-->|Voice call| V[Telephony provider]
    V <-->|Webhooks and audio media stream| A[Telephone adapter]
    A <--> C[Conversation service]
    C <--> G[Gemini Live]
    C --> T[Validated savings tools]
    T <--> D[(User-specific ledger)]
    W[Dashboard] <--> T
```

A telephony provider must support the required call and media-stream behaviour. Its audio format may need conversion. Provider selection, telephone authentication, public HTTPS endpoints, retries, call consent, and operating costs remain implementation decisions. No telephony vendor has been integrated in the current code.

## 9. Data and deterministic savings logic

### Current persistent records

- `goal`: one local goal with its name, target in paise, and deadline.
- `savings`: amount in paise, unique request identifier, and timestamp.

Pending voice proposals and conversation state are held in memory. The local app does not persist audio or captions. Restarting the service ends those in-memory sessions.

### Calculations

```text
saved = sum of recorded savings entries
remaining = max(0, target - saved)
days_left = max(0, deadline - today's date in India)
weeks_left = ceiling(days_left / 7)
weekly_amount = remaining / weeks_left, rounded up to the next paise
progress_percentage = saved / target × 100
```

The code returns no weekly amount when no weeks remain. The percentage is rounded to one decimal place. A displayed progress bar can reach its maximum while the numeric total continues to reflect entries above the target.

Illustrative example: a ₹6,000 target with ₹600 recorded and exactly 12 weeks remaining gives ₹5,400 left and a weekly amount of ₹450. These are example values, not a claim about the current database.

This is a deadline-based calculation. A prediction based on historical saving pace, household income analysis, and adaptive budgeting are future features.

### Confirmation sequence

```text
User proposes amount
    -> prepare pending entry
    -> assistant reads amount back
    -> user confirms or corrects in a later turn
    -> validate current proposal identifier
    -> record once
    -> return updated ledger
```

Corrections invalidate the previous pending proposal. Repeating a saved request identifier does not create a duplicate entry. Interpreting whether speech expresses agreement still depends on the model; this prototype's confirmation mechanism is not a secure payment authorization system.

## 10. Delivery status and evidence

Snapshot date: 8 October 2026. Update this section after subsequent implementation and live tests.

| Capability | Evidence/status |
| --- | --- |
| Goal form, savings form, progress, history | Implemented locally |
| Persistent amounts and duplicate protection | Implemented; automated ledger checks pass |
| Gemini server relay and approved tools | Implemented; mocked integration checks pass |
| Browser microphone, playback, captions, mute, end, pending card | Implemented; browser-controller tests cover these paths with mocks |
| Complete live Gemini conversation | Not yet verified in this project record |
| Real Gemini connection and greeting | Verified through the backend relay: audio, captions, and a completed response; temporary ledger unchanged |
| Five-minute voice session cap | Implemented locally |
| Real inbound/outbound telephone calls | Planned |
| Missed-call callback | Planned |
| Keypad fallback | Planned |
| PIN/user authentication and separate accounts | Planned |
| NGO or employer dashboard | Planned |
| Reminder/summary calls | Planned |
| Bank or payment integration | Planned; no funds moved by this prototype |
| Real users, pilot results, revenue, partnerships | No evidence supplied |

### Engineering evidence for presenter notes

Checks rerun while preparing this brief:

- Python suite: **26 of 26 tests passed**.
- JavaScript suite: **11 of 11 tests passed**. The fractional-rate resampling check allows one PCM quantization step of rounding and checks every output sample.
- A real Gemini greeting check received audio, captions, and a completed response through the backend using a temporary empty ledger. It created no savings entries.
- Automated conversation tests use mocked provider events. The real greeting confirms access and audio output, but does not establish microphone quality, Hindi recognition quality, latency, or live correction/confirmation and interruption behaviour.

Suggested slide wording: **“Local savings prototype built; Gemini browser voice in validation; telephone access next.”**

Avoid presenting the test details as product benefits. Keep them available for technical Q&A. Passing automated checks and a greeting probe do not establish the complete live user journey.

## 11. Differentiation and value proposition

The proposed value comes from combining an accessible interaction channel with a goal-focused savings workflow:

- Progress is attached to a meaningful household goal.
- Contributions can be recorded in small, irregular amounts.
- Conversation supports questions and corrections.
- Amounts are read back before recording.
- The backend owns ledger calculations and persistence.
- The planned telephone channel aims to reach users beyond smartphone apps.

The project does not claim to have invented missed-call services or voice interfaces. It also does not claim that existing financial products have no goal or savings features.

For a comparison slide, compare **interaction approaches**, not unverified vendor feature lists:

| Approach | Benefit | Tradeoff relevant to this project |
| --- | --- | --- |
| Manual notebook or memory | Familiar and independent of an API | Progress must be maintained and calculated manually |
| Screen-based form | Precise, visible input and history | Requires navigating a visual interface |
| Fixed keypad flow | Predictable choices | Flexible questions and corrections need more menu steps |
| Conversational voice | Natural questions and follow-up | Speech errors, API dependency, and variable cost require handling |

Payment infrastructure and savings coaching can be complementary. Any reference to UPI123Pay, e-Shram, banks, or welfare programmes should be framed as ecosystem context or a possible future relationship, never an existing integration or endorsement.

## 12. Market, distribution, and business model

### Initial distribution hypothesis

Start with a small, consent-based pilot through a domestic-worker organisation, NGO, or self-help group. Learn whether users can record an amount, understand the readback, and interpret progress without staff assistance. Expand only after usability and operating costs are understood.

Potential channels include NGOs, worker associations, employer networks, and community organisations. These are proposed routes, not confirmed partners.

### Market sizing

The source PDF includes domestic-worker population estimates, a TAM/SAM/SOM table, and telephony cost estimates. It also acknowledges uncertainty and missing verification. Do not copy those figures into a final presentation as established facts.

A defensible market slide can instead show:

1. Initial audience: domestic workers reached through one local organisation.
2. Pilot objective: establish usability, repeat engagement, and cost per active user.
3. Expansion opportunity: additional organisations and language groups after evidence is collected.

If the hackathon requires a numerical market estimate, add an independently verified source, publication date, population definition, and calculation before inserting the number. Separate total population from people who are reachable and likely to use the service.

### Proposed payer model

| Participant | Proposed role |
| --- | --- |
| Worker | Uses the savings companion |
| NGO or CSR sponsor | May fund access and assisted onboarding |
| Employer network | May sponsor access, subject to worker consent and privacy |
| Financial institution | Possible later partner for regulated financial services |

Possible revenue structures include programme subscriptions or sponsorship per active user. No price, contract, or willingness-to-pay result has been validated.

Employer funding must not imply that an employer can inspect a worker's private finances. Any future sponsor reporting should be designed around consent, limited access, and appropriate aggregation.

## 13. Costs and Gemini free-tier framing

Gemini was selected after the user requested an alternative to a paid OpenAI API setup. The current code's default model is `gemini-2.5-flash-native-audio-preview-12-2025`; it can be changed through `GEMINI_LIVE_MODEL`.

Google's pricing page lists free-tier input and output for this native-audio model. This is subject to available project access and quotas, not a promise of unlimited free operation. The same page indicates that free-tier content may be used to improve Google's products. Use sample information for prototype testing. A billing-enabled project can incur its applicable charges. [Google Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)

There is no automatic switch to another paid provider in the current application. That does not mean all usage of the configured Google project is free.

### Production cost model to validate

```text
Monthly operating cost =
  AI audio and text usage
  + telephone minutes and number/platform fees
  + hosting and database
  + messaging, if introduced
  + onboarding, support, and monitoring
```

Useful measures are cost per completed conversation, cost per correctly recorded entry, and cost per active user per month. Short replies, sensible session limits, and an appropriate non-AI fallback may help control costs. No measured cost per call or per user is available yet.

Do not repeat the PDF's estimated call costs as a price for the new Gemini architecture: AI processing adds a separate cost component, and telephony pricing still needs provider verification.

## 14. Trust, privacy, and limitations

### Present in the prototype

- Visible practice-mode disclosure: money is tracked, not transferred or held.
- API key kept on the backend.
- Local host restrictions and a WebSocket origin check.
- Approved tool names and validated arguments.
- Pending proposal before confirmation.
- Duplicate request protection.
- Session time limit and microphone cleanup.
- No local persistence of audio or transcripts.

### Required before a real multi-user pilot

- Authentication, account separation, and appropriate shared-phone verification.
- Consent for AI processing and any outbound calls.
- Appropriate data retention, deletion, and provider settings.
- Public deployment security, abuse controls, and operating budgets.
- User testing for language, accessibility, and accidental confirmations.
- Clear handling of interrupted calls, retries, and uncertain save outcomes.

Local non-retention does not mean audio stays on the device: audio and requested savings context are processed by Google during a live session.

This is a savings tracking and coaching prototype. Any future movement of real funds needs a separately designed and reviewed partner integration. Do not imply regulatory approval, bank-level security certification, or financial returns.

## 15. Impact hypotheses and evaluation plan

Expected benefits are hypotheses to evaluate, not achieved outcomes:

- Users may find spoken recording easier than forms.
- Visible and spoken progress may improve awareness of a goal.
- Flexible entries may fit irregular income better than a rigid daily requirement.
- Supportive language may encourage users to return after a missed week.

| Metric | What it helps assess |
| --- | --- |
| Goal creation completion | Whether onboarding is understandable |
| Correctly recorded amount rate | Whether speech, readback, and confirmation work together |
| Correction success rate | Whether a user can recover from a misunderstood amount |
| Unintended entry rate | Whether the flow records something the user did not intend |
| Repeat weekly use | Whether people find ongoing value |
| End-of-speech to first-audio latency | Whether conversation feels responsive |
| Conversation completion rate | Reliability across network and provider conditions |
| Cost per completed session | Sustainability of the access model |
| User-reported clarity and comfort | Whether the tone and explanations work |

Self-reported entries measure recording behaviour. They do not independently prove that a user's actual savings increased. A pilot needs a clear evaluation design before making impact claims.

## 16. Roadmap with visible milestones

| Stage | Deliverable | Visible acceptance test |
| --- | --- | --- |
| 1. Savings foundation | Goal, ledger, progress, persistence | Record amounts and refresh; totals and history remain correct |
| 2. Browser voice | Gemini audio, readback, correction, confirmation | Say ₹50, correct to ₹30, confirm; exactly one ₹30 entry appears |
| 3. Telephone access | Real voice call, then missed-call callback | A test phone connects and completes the same savings flow |
| 4. Pilot readiness | Accounts, privacy checks, consent, deployment | Two test users see only their own records |
| 5. Engagement | Opt-in summaries, reminders, language expansion | Users control whether and when they receive a reminder |
| 6. Partner services | Appropriate regulated integrations | Separate partner-approved validation before real-money use |

Stage 1 is implemented. Stage 2 is in validation. Stages 3–6 are planned. This is a sequence of milestones, not a promise that all will be delivered during the hackathon.

## 17. Hackathon demo script

### Preconditions

Use sample data and note the starting saved total. Before presenting voice live, complete a real Gemini conversation, resolve outstanding checks, verify audio on the presentation device, and rehearse the correction flow. Use the latest restarted application; an older running process may still serve previous code.

### Approximately 90-second browser demonstration

| Moment | Presenter/user action | Expected evidence |
| --- | --- | --- |
| 0–15 sec | Show a sample goal and current progress | Goal, target, saved total, remaining amount |
| 15–30 sec | Start voice and ask “Maine kitna bachaya?” | Spoken figure matches the dashboard |
| 30–45 sec | Say “Aaj pachaas rupaye bachaye.” | ₹50 pending; saved total unchanged |
| 45–60 sec | Say “Nahi, tees rupaye.” | Proposal changes to ₹30 and is read back |
| 60–75 sec | Say “Haan, record kar do.” after readback | One ₹30 entry; total increases by ₹30 |
| 75–90 sec | End conversation and refresh | Microphone released; saved entry persists |

Presenter line: “The assistant interprets the conversation. The backend validates the amount and records the confirmed entry.”

### Fallback if voice is unavailable

Demonstrate the manual savings flow and its persistence. Explain that the voice integration is being validated. A previously recorded successful demo may be used only if it actually exists and is labelled as a recording. A storyboard of the planned telephone journey must be labelled as a concept.

Do not simulate a successful call and present it as a live provider connection.

## 18. Suggested 12-slide presentation

This outline fits a roughly 5–7 minute pitch depending on demo length. Keep detailed implementation and Q&A material in notes or backup slides. If the hackathon specifies a different limit, combine slides rather than shrinking all the text.

| Slide | Title | Main content | Suggested visual / speaker emphasis |
| --- | --- | --- | --- |
| 1 | Bachat Saathi | Voice-based savings companion; tagline; team placeholder | Minimal title with a goal-and-conversation motif |
| 2 | Saving with irregular income | Small amounts, meaningful goals, tracking friction | Sunita's illustrative story; label her fictional |
| 3 | The savings companion | Set a goal, record savings, hear progress | Three-step product journey |
| 4 | A conversation about savings | ₹50 proposal → ₹30 correction → confirmation | Short dialogue, clearly marked illustrative |
| 5 | Prototype demonstration | Dashboard, pending entry, saved history | Actual screenshots or a rehearsed live demo |
| 6 | AI and backend responsibilities | AI interprets; backend validates and calculates | Simple architecture diagram |
| 7 | Confirmation before recording | Readback, correction, confirmation, duplicate protection | Four-step sequence |
| 8 | Missed-call access | Planned callback journey and basic-phone goal | Phone journey labelled “Planned” |
| 9 | Pilot and distribution | Domestic-worker organisations; learn before scaling | Proposed partner-led pilot, no invented logos |
| 10 | Sustainable delivery | Sponsor hypothesis and operating cost components | User/payer roles; no unsupported price claims |
| 11 | Progress and roadmap | Savings built; voice validating; calls next | Three milestones with explicit status |
| 12 | Pilot invitation | What the team wants to validate and who can help | Closing line and team/contact placeholders |

### Optional backup slides

- Technical stack and endpoints.
- Demo validation status and limitations.
- Privacy on shared phones.
- Impact metrics and pilot methodology.
- Market sizing with verified sources, if later supplied.
- Judge Q&A.

## 19. Slide design direction

- Format: 16:9 widescreen.
- Tone: warm, clear, credible, and respectful.
- Visual palette: cream background, deep green headings, restrained warm accent, inspired by the existing application.
- Typography: readable sans serif with Devanagari support where needed.
- Keep one principal message on each slide.
- Use short English headings and occasional Hindi dialogue to convey the user experience.
- Prefer actual application screenshots for implemented features.
- Label illustrations of future telephone behaviour as planned.
- Keep architecture diagrams to a few readable components on the main slides.
- Use numerical charts only when data and provenance are supplied.
- Avoid fabricated testimonials, partner logos, stock-photo “customers,” and generic AI-brain graphics.
- Put supporting references in speaker notes or a source appendix; retain important status labels visibly on the slide.

## 20. Judge Q&A

### What does the AI add?

It enables flexible spoken requests, follow-up questions, and corrections. The backend remains responsible for ledger calculations and validated writes.

### Where is the money?

The prototype records self-reported amounts already set aside by the user. Bachat Saathi does not hold or transfer funds and cannot independently verify those savings.

### Can someone use a basic phone today?

The intended telephone service is designed for that access pattern. The current prototype is a local browser application; real calls and missed-call callbacks are still planned.

### Why Gemini?

The user chose it to explore a free-tier voice API option. The current integration uses Gemini Live, and available access, quotas, data terms, and paid-project costs must be checked for the actual project.

### Is this free forever?

No such claim is made. A prototype may use available free API quota, while a deployed voice service has AI, telephony, hosting, and support costs. Sponsor funding is a business hypothesis.

### What if speech recognition gets the amount wrong?

The intended flow reads the amount back, permits correction, and waits for confirmation. The pending amount is also visible in the browser. Live error rates and the robustness of spoken confirmation still need testing.

### Is the confirmation sufficient for payments?

No. It is a prototype safeguard for recording self-reported savings. It is not a payment authorization mechanism.

### How do you prevent invented balances?

The assistant is instructed to fetch figures using `get_progress`; the backend calculates them from stored entries. This constrains the workflow, but model behaviour must still be evaluated.

### Does it work without internet?

Local manual tracking can operate while the local application is running without calling the AI service. Gemini voice needs internet. The planned phone user could connect through a normal voice call, while the backend would still need connectivity.

### How is a shared phone handled?

Shared-phone privacy is a design requirement for the future service. The present demo has no user authentication or per-person accounts, so it should use sample data and stay local.

### What is innovative here?

The proposed combination is a goal-focused savings experience, flexible spoken interaction, confirmation before recording, and planned basic-phone access. Market-wide uniqueness has not been established.

### What evidence do you have that it improves savings?

There is no completed user-impact study yet. The current evidence concerns software behaviour. A pilot should measure usability, repeat use, error rates, and whether users understand and follow their goals.

### What is the next milestone?

Finish validating Gemini browser voice with a real conversation and the correction/confirmation demo. Then implement a real telephone call and missed-call callback.

## 21. Ready-to-paste prompt for a PPT generator

```text
Create a 12-slide, 16:9 hackathon pitch presentation for Bachat Saathi using
the attached project-context Markdown as the factual source.

Audience: hackathon judges assessing problem clarity, social value,
technical execution, AI usefulness, feasibility, and demo quality.

Tell this story:
1. A domestic worker wants to save small, irregular amounts for a meaningful goal.
2. Bachat Saathi connects those entries to understandable progress.
3. Conversational AI allows questions, corrections, and explicit confirmation.
4. The backend owns exact savings arithmetic and persistent records.
5. The local savings prototype is built, Gemini browser voice is in validation,
   and missed-call telephone access is planned.
6. A partner-led pilot will test usability, repeat use, privacy, and costs.

Use the 12-slide outline in the context file. Include concise speaker notes
and a 90-second demo plan. Keep technical detail and judge Q&A in notes or
suggested backup material without increasing the 12-slide main-deck count.

Use a warm cream and deep-green visual style, readable typography, generous
spacing, and occasional short Hindi dialogue. Use actual product screenshots
when supplied. Label conceptual visuals and planned features visibly.

Do not invent statistics, users, revenue, partners, phone-call success,
latency, accuracy, regulatory approval, or cost savings. Do not claim the
app moves money. Do not describe the complete voice journey as fully validated;
37 automated checks and a real greeting probe pass, while the microphone
conversation still needs manual validation. Do not include old OpenAI setup instructions.

Present the persona as fictional, business model as a hypothesis, and market
size as unverified unless a separate credible source is supplied. Preserve
the distinction between the current browser demo and future basic-phone access.

Use placeholders only for team name, members, institution, hackathon name,
and contact/demo/repository links that have not been supplied. Do not
fabricate them. Include source links in relevant speaker notes.

End with a concrete invitation to test the prototype and help validate a
small domestic-worker pilot. Keep the language clear and avoid hype.
```

## 22. Manual steps before generating or presenting the PPT

1. Upload this Markdown file to your PPT generator or paste its contents along with the prompt above.
2. Fill in team name, member names, institution, hackathon name, and any genuine repository/demo link.
3. Add current application screenshots using sample data. Capture a pending proposal and a confirmed entry only when those states have actually been demonstrated.
4. If you plan a live voice demo, complete the Gemini setup and manual correction/confirmation test first. Update the status section only after it passes.
5. Keep phone calls, missed-call callbacks, shared-phone authentication, reminders, and partner integrations labelled as planned until built and tested.
6. Review every slide for unsupported numbers or invented partnerships introduced by the generator.
7. Rehearse with the actual presentation device, microphone, speakers, and network. Keep the manual savings flow ready as the fallback.

## 23. Sources and provenance

### Project sources

- Supplied concept document: `C:\Users\DELL\Downloads\Bachat-Saathi.pdf`, “Bachat Saathi: Hackathon Guide, 0 to 100.” Pages 1–3 support the original problem, persona, product concept, and proposed telephone journey. Pages 3–6 describe proposed architecture and business assumptions. Pages 7–9 cover demo planning, Q&A, risks, and source caveats. These are concept inputs, not evidence of implementation or verified market research.
- User directions in this project: build in visible, testable steps; add a natural conversational AI layer; switch Step 2 from OpenAI to Gemini.
- Current implementation: `app/main.py`, `app/savings.py`, `app/voice.py`, `static/index.html`, `static/voice.js`, `static/audio.js`, and `static/pcm-worklet.js` under `D:\Bachat-Sathi`.
- Validation: `tests/test_savings.py`, `tests/test_voice.py`, and `tests/voice-client.test.cjs`, rerun on 8 October 2026 with the results recorded in section 10.

### Official external references checked for this brief

- [Gemini Live API overview](https://ai.google.dev/gemini-api/docs/live-api): provider capabilities and streaming audio architecture.
- [Gemini Developer API pricing](https://ai.google.dev/gemini-api/docs/pricing): native-audio free/paid tier framing and data-use distinction.

No market population figure, telephony tariff, current competitor feature list, or regulatory claim has been independently verified for this brief. Do not turn the source PDF's estimates into asserted facts.
