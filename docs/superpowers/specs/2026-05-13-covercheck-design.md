# CoverCheck — AI Voice Agent for Insurance Coverage

**Date:** 2026-05-13  
**Status:** Approved  

---

## Problem

Patients and healthcare staff spend hours on hold calling insurance companies to find out whether a specific medical procedure is covered, what it costs (copay, coinsurance, deductible), and whether prior authorization is required. This is a solved problem for automated voice AI — but no production-quality open-source solution exists for it.

---

## Goal

Build an AI voice agent that:
1. Accepts a procedure name and insurance company from the user
2. Calls the insurance company, navigates their IVR, waits on hold, speaks to a rep
3. Extracts: coverage status, copay, coinsurance, deductible status, prior auth requirement
4. Returns results in plain English + structured stat card to the user
5. Gets smarter with every call via a training loop

**Phase 1 (now):** Fully free — browser-based simulation, no real phone calls  
**Phase 2 (later):** Real outbound calls via Telnyx SIP at ~$0.004/min

---

## Tech Stack

| Layer | Tool | Why |
|---|---|---|
| Agent framework | LiveKit Agents (Python) | Open-source, 10k stars, native Gemini + SIP support |
| LLM + Voice | Gemini 2.5 Flash Native Audio | Single model handles speech in/out, <600ms latency, free tier |
| Storage | Cloud Firestore | Free tier (50K reads/20K writes/day), stores calls + training data |
| Frontend | React on Cloud Run | Google Material Design style |
| API | FastAPI on Cloud Run | Job queue, results, history endpoints |
| Telephony (Phase 2) | Telnyx SIP trunk | ~$0.004/min outbound, LiveKit-documented setup |
| Testing (Phase 1) | LiveKit browser WebRTC | No phone needed, fully free |

---

## Architecture

```
React Frontend (Cloud Run)
        │ WebSocket
LiveKit Agent (Python, Cloud Run)
  ├── Gemini 2.5 Flash Native Audio   ← conversation brain
  ├── Payer State Machine (YAML)      ← per-payer IVR routing
  ├── Hold Music Detector             ← VAD + audio classifier
  ├── DTMF Controller                 ← timed tone sending (RFC 2833)
  ├── Result Extractor                ← structured output from transcript
  └── Call Recorder + Transcriber     ← feeds training loop
        │
FastAPI (Cloud Run)
  ├── Job queue (check requests)
  ├── Results store
  └── Training review queue
        │
Cloud Firestore
  ├── call_history
  ├── payer_configs (YAML state machines)
  ├── training_examples
  └── user_profiles
        │ Phase 2
Telnyx SIP Trunk → Real phone calls
```

---

## UI Design

**Style:** Google Material Design — white background, `#1a73e8` blue, grey accents. No dark themes, no AI branding.

**Home screen:** Search-first layout with a large search bar and quick-select chips (MRI, Therapy, Surgery, Lab Work). Feels like Google Health.

**Live call view:** Real-time streaming of what the agent is doing (navigating IVR, waiting on hold, speaking to rep).

**Results screen:** Agent explains findings in plain English, with a stat bar below showing: Covered ✓ / Copay $X / Coinsurance X% / Prior Auth Required ⚠.

**History page:** Past checks with insurance provider, procedure, result, date.

**Admin review queue:** Failed/low-confidence calls surfaced for human correction.

---

## Payer State Machines

Each insurance company has a YAML file defining the exact sequence their IVR expects. This is the #1 hard problem — a single LLM prompt fails too often because each payer asks for information in a different order.

**Example: UHC**
```yaml
payer: uhc
phone: "1-866-892-5994"
steps:
  - say: "benefits"
  - wait_for: "provider NPI"
  - send: "{npi}"
  - wait_for: "member ID"
  - send: "{member_id}"
  - wait_for: "date of birth"
  - send: "{dob_dtmf}"
  - wait_for: "representative"
  - hold: true
```

**Example: Aetna**
```yaml
payer: aetna
phone: "1-800-624-0756"
steps:
  - say: "benefits"
  - wait_for: "CPT code"
  - send: "{cpt_code}"
  - wait_for: "member ID"
  - send: "{member_id}"
  - wait_for: "representative"
  - hold: true
```

**Fallback:** If the payer state machine fails 2 steps in a row, the agent falls back to LLM-guided freeform navigation.

**Phase 1 payers:** UHC, Aetna, BCBS, Cigna, Humana (covers ~80% of US commercially insured patients).

---

## Hold Music Detector

The agent must distinguish hold music from real conversation silence. Without this, the agent either:
- Speaks into hold music (sounds broken to the rep when they pick up)
- Times out and drops the call after 22+ minutes of hold

**Implementation:**
- Voice Activity Detection (VAD) tuned to ignore sustained tonal audio
- Secondary audio classifier: short sliding window of audio features (spectral centroid, tempo regularity) to fingerprint hold music patterns
- When hold music detected: agent stays silent, keeps connection alive, polls every 500ms
- When hold music stops + human speech detected within 1s: agent responds immediately

---

## Training Loop

Every call feeds the system's improvement cycle:

```
1. CALL MADE       → Recording + full transcript saved to Firestore
2. AUTO-SCORE      → Gemini grades the call: did it get coverage? cost? prior auth?
                     Score: success / partial / fail + confidence %
3. REVIEW QUEUE    → Calls scoring below 80% confidence flagged for human review
4. FIX + LABEL     → Human corrects wrong extractions, marks where IVR navigation failed
5. UPDATE AGENT    → Two things update:
                     a) Payer YAML state machine corrected for that step
                     b) Successful call transcript added as few-shot example
                        in Gemini system prompt for that payer
```

**Result over time:** Each payer's state machine becomes more accurate. Gemini's few-shot context includes real successful call transcripts, making extraction more reliable. The agent improves without retraining any model weights.

**Evaluation metrics tracked per payer:**
- Success rate (got all required fields)
- IVR navigation success rate (reached a live rep)
- Average call duration
- Prior auth detection accuracy (compared against manual verification)

---

## Data Model (Firestore)

```
calls/{call_id}
  procedure: string
  payer: string
  member_id: string (encrypted)
  status: "success" | "partial" | "failed"
  result: { covered, copay, coinsurance, deductible_met, prior_auth_required }
  transcript: string
  recording_url: string
  score: float
  reviewed: bool
  created_at: timestamp

payer_configs/{payer_id}
  yaml: string  (state machine definition)
  version: int
  updated_at: timestamp
  success_rate: float

training_examples/{example_id}
  payer: string
  call_id: string
  type: "good" | "corrected"
  transcript: string
  correct_result: object
  created_at: timestamp

user_profiles/{user_id}
  insurance_company: string
  member_id: string (encrypted)
  plan_type: string
  saved_procedures: array
```

---

## API Endpoints (FastAPI)

```
POST /checks              → Start a new coverage check
                            Creates a LiveKit room, dispatches the agent,
                            returns room token for frontend to join
GET  /checks/{id}         → Poll check status + result
GET  /checks              → List check history
GET  /payers              → List supported payers
POST /training/review     → Submit human correction for a call
GET  /training/queue      → Get calls needing human review
```

**Flow:** User submits a check → FastAPI creates a LiveKit room + dispatches agent → frontend joins the LiveKit room (via LiveKit JS SDK) to stream real-time transcripts + agent status → when agent finishes, result is written to Firestore → frontend polls `GET /checks/{id}` for final structured result.

---

## Cloud Run Gotcha

LiveKit agents have a known WebSocket timeout issue on Cloud Run (agent drops after ~4 minutes — GitHub issue livekit/agents#1692). Fix: configure Cloud Run with a custom health check on the agent's HTTP health endpoint, set `--min-instances=1` to avoid cold starts, and set `--timeout=3600`.

---

## Folder Structure

```
aivoice/
├── frontend/              # React app
│   ├── src/
│   │   ├── pages/         # Home, Results, History, Admin
│   │   ├── components/    # SearchBar, ResultCard, CallProgress
│   │   └── styles/        # Google Material tokens
│   └── Dockerfile
├── agent/                 # LiveKit Python agent
│   ├── main.py            # Agent entry point
│   ├── payers/            # Per-payer YAML state machines
│   │   ├── uhc.yaml
│   │   ├── aetna.yaml
│   │   ├── bcbs.yaml
│   │   ├── cigna.yaml
│   │   └── humana.yaml
│   ├── hold_detector/     # VAD + hold music classifier
│   ├── result_extractor/  # Structured output from transcript
│   ├── training/          # Auto-scorer, review queue writer
│   └── Dockerfile
├── api/                   # FastAPI
│   ├── main.py
│   ├── routers/
│   └── Dockerfile
├── infra/
│   └── cloud-run/         # Health check config, deploy scripts
└── docs/
    └── superpowers/specs/
```

---

## Phase 1 Test Plan

Since Phase 1 uses browser WebRTC (no real calls), testing works as follows:

1. **Mock IVR server** — a small Python script that plays back pre-scripted IVR audio and expects specific DTMF/speech inputs, simulating UHC/Aetna/BCBS phone trees
2. **Agent connects via LiveKit browser room** — same code path as production, just no SIP
3. **Run 10 scenarios per payer** — happy path, wrong member ID, silence on hold, IVR menu change
4. **Training loop runs on test calls** — verify auto-scorer grades correctly, review queue populates
5. **Frontend end-to-end** — user types procedure, sees live call progress, gets results card

Phase 2 readiness gate: ≥85% success rate on mock IVR before enabling Telnyx SIP.
