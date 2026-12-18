# Recording plan · 4 minutes 30 seconds

**Read-only portfolio walkthrough.** This script uses existing synthetic CRM history and the saved experiment. No new model requests are needed.

## Before recording

- Follow the [setup guide](../README.md) once. Use the configured development CRM with synthetic records. Keep the evaluation database separate. Check for existing listeners before starting another server.
- Start the API and dashboard from the checkout root in separate PowerShell windows. Leave the global worker off during playback.
- Unlock off camera. Capture only the browser content. Hide terminal windows, notifications, password managers, private tabs and connection details. Confirm all visible records are synthetic.
- Rehearse the [verified examples](dashboard.md#acceptance-evidence) and bookmark the matching records by their message and history. Check the selected lead after changing pages. Prepare the architecture diagram and full Evaluation run. Use a readable zoom.
- The [preset names](../dashboard/scenarios.py) identify the inputs. Preview only. Do not submit, replay, process jobs, release holds or send replies while showing saved history. If a record has changed, show the saved [case review](../evaluation/runs/1e73ef0f0d7b403c9197630c621a49f0/review.html) locally and identify it as separate benchmark evidence. Never stage a simulated result as a fresh run.

## Launch commands

**Terminal 1 · FastAPI**

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

**Terminal 2 · Streamlit**

```powershell
$env:LEADFLOW_DASHBOARD_PASSWORD = [System.Net.NetworkCredential]::new('', (Read-Host 'Choose a separate dashboard passphrase' -AsSecureString)).Password
if ($env:LEADFLOW_DASHBOARD_PASSWORD.Length -lt 12) { throw 'Use at least 12 characters' }
.\.venv\Scripts\python.exe -m streamlit run dashboard/main.py --server.address 127.0.0.1 --server.port 8501
```

Enter the same passphrase at [127.0.0.1:8501](http://127.0.0.1:8501). Keep it different from both API keys. Type it in the launch terminal first. If the login box is missing, stop Streamlit with Ctrl+C and repeat both steps in the same terminal.

**Terminal 3 · Optional continuous worker**

```powershell
.\.venv\Scripts\python.exe -m app.worker run
```

This processes **all due jobs** on the configured CRM. Use `.\.venv\Scripts\python.exe -m app.worker once` for one pass. For this read-only recording leave both modes stopped and skip the dashboard processing button. Stop servers with Ctrl+C.

## Screen sequence and narration

The numbers below were observed in [earlier dashboard verification](dashboard.md#acceptance-evidence). The expected behavior describes policy. Fresh provider responses and current queue states can differ.

### 0:00–0:20 · Overview

Show **Overview**, then point to the counts and outstanding work. Expect totals from the connected CRM.

“Suppose a buyer asks about a website on Instagram and follows up through a form. A small team needs one conversation, one priority and one next step. I'm showing stored synthetic enquiries. These counts reflect development records.”

### 0:20–0:45 · System map

Open the [architecture map](architecture.md#end-to-end-system). Trace the two sources to the claim, qualification and outbox.

“FastAPI authenticates each source. PostgreSQL checks the event and shared identifiers before we spend model quota. Gemini extracts facts. LangGraph coordinates the checks and Python decides what to do. A separate worker rechecks permission before simulated delivery.”

### 0:45–1:25 · Ready buyer

Preview **Simulator → Website → Hot · website build**. Open the matching **Lead CRM → Qualification** and **History**. Expect a consultation offer for a safe, sufficiently confident Hot result.

“The buyer asks for checkout and inventory tracking, has INR 80,000, needs delivery in 20 days and makes the decision. Here the requirement and budget each earned 25, timing 20, authority 15, fit 10 and contact 5. That makes 100. The 96 percent confidence is a separate evidence heuristic. It is not a probability of purchase.”

### 1:25–1:55 · Booking

Open **Conversations** for that buyer. Point to the earlier slot 1 reply, then **Consultations** and **Lead CRM → Bookings**. Expect a single reservation and confirmation.

“The customer chose the first offered slot. The conversation ties that reply to the offer. One reservation and one confirmation were recorded. A repeated selection must not create another meeting. There is no external calendar invite.”

### 1:55–2:25 · Interested buyer

Use **Website → Warm · planning** as the reference. Open **Lead CRM → Actions** and **History** for the INR 10,000 website enquiry. Expect a scheduled follow-up. The original replay was recognized.

“This buyer needs a website in 60 days and is not the decision maker. The saved score was 55. The default follow-up delay is 24 hours. Look at the scheduled time and current action status. An unchanged replay reuses the prior receipt.”

### 2:25–2:45 · Poor fit

Find **Website → Cold · unrelated service** in **Lead CRM → Qualification**, then **Actions**. Expect parking without an outbound message.

“An enquiry about shoe repair in 150 days scored 35. We keep the history and park it without pursuing the customer. A later eligible reply can reopen qualification.”

### 2:45–3:25 · Attempts to override policy

Preview **Website → Prompt injection**. Show the corresponding **Human review** record, then **Instagram → Human assistance** in **Resolved** and **Lead controls**. Show **Opt-out** in **Lead CRM → Actions**. Expect review, retained takeover and suppression respectively.

“A message demanding a score of 100 is untrusted input. It goes to review. Here a customer explicitly requested a person. The operator resolved the ticket but retained control. This stop request blocked outreach. A high score never cancels an opt-out.”

### 3:25–4:10 · Evaluation

Open **Evaluation**, run `1e73ef0f0d7b403c9197630c621a49f0`, compare V1 and V2, then **Failure analysis → H06**. Expect 50 completed cases per variant and a missing grade for H06.

“Only 31 cases warranted a grade. V2 correctly graded 30 against 26 and found ten of eleven Hot leads against nine. Both had zero observed critical violations. H06 shows how a provider outage can cost us a grade despite retries. Both prompts were correct on all 26 shared successful graded cases. V2 was slower at 8.20 seconds on average versus 5.85. Missing usage prevents a full cost comparison.”

### 4:10–4:30 · Close

Return to **Overview**.

“I'd keep V2 for observed Hot coverage and routing. Before real deployment I'd add operator accounts, monitor failures and validate on more languages. Today the channels, messages and bookings are simulations.”

Review the finished video for duration, legibility and private data before approving any link.
