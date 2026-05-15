# CoverCheck

AI voice agent that calls insurance companies to verify patient benefits — automatically.

## What it does

CoverCheck submits a patient's insurance details, dials the payer's provider services line, navigates the IVR, talks to a benefits rep, and returns structured coverage data in minutes — no human on hold required.

**Extracts:** covered (yes/no), copay, coinsurance, deductible met, prior auth required.

## Architecture

```
Frontend (React) → API (FastAPI) → LiveKit Agent (Gemini Native Audio)
                                          ↓
                               Mock IVR / Real SIP (Twilio)
                                          ↓
                            Result Extractor + Scorer → Firestore
```

- **Agent**: LiveKit Agents 1.5.9 with Google Gemini 2.5 Flash Native Audio (`Aoede` voice)
- **IVR simulation**: Per-payer mock scripts with TTS playback for local dev
- **Result extraction**: Regex + LLM parsing → scored call record
- **Storage**: Firestore (emulated locally)

## Supported Payers

| Payer | ID |
|---|---|
| Aetna | `aetna` |
| UnitedHealthcare | `uhc` |
| BCBS | `bcbs` |
| Cigna | `cigna` |
| Humana | `humana` |
| ISO Student Health (SISCO) | `isoa` |

## Quick Start

### Prerequisites

- Python 3.11+
- Node 18+
- Docker (for Firestore emulator)
- Google API key (Gemini)
- LiveKit server (local or cloud)

### 1. Clone and install

```bash
git clone https://github.com/svreddy-design/covercheck.git
cd covercheck
python3 -m venv .venv && source .venv/bin/activate
pip install -r agent/requirements.txt
pip install -r api/requirements.txt
cd frontend && npm install && cd ..
```

### 2. Configure environment

```bash
cp .env.example .env
# Fill in: GOOGLE_API_KEY, LIVEKIT_API_KEY, LIVEKIT_API_SECRET, LIVEKIT_URL
# Set DEV_MOCK_IVR=true for local development (no real phone calls)
```

### 3. Start services

```bash
# Terminal 1 — Firestore emulator
docker run -p 8080:8080 google/cloud-sdk gcloud emulators firestore start --host-port=0.0.0.0:8080

# Terminal 2 — API server
uvicorn api.main:app --port 8002 --reload

# Terminal 3 — LiveKit server
livekit-server --dev

# Terminal 4 — Agent worker
python -m agent.main dev

# Terminal 5 — Frontend
cd frontend && npm run dev
```

Open [http://localhost:5173](http://localhost:5173)

### 4. Run a test call

```bash
curl -X POST http://localhost:8002/checks \
  -H "Content-Type: application/json" \
  -d '{"payer": "aetna", "procedure": "MRI", "member_id": "W123456789"}'
```

## Project Structure

```
agent/
  main.py              # LiveKit agent — Sarah voice persona
  payer_runner.py      # Executes per-payer IVR navigation steps
  result_extractor.py  # Parses transcript → structured result
  mock_ivr/
    server.py          # Mock IVR subprocess (TTS + scripted responses)
    scripts/           # Per-payer IVR conversation scripts
  payers/              # Per-payer YAML configs (phone number, IVR steps)
  training/
    recorder.py        # Captures transcript + WAV per call
    scorer.py          # Scores extraction quality (0.0–1.0)

api/
  main.py              # FastAPI app
  routers/checks.py    # POST /checks, GET /checks/:id
  db.py                # Firestore async client

frontend/
  src/
    components/
      CallProgress.jsx  # Live call status via LiveKit data channel
      ResultCard.jsx    # Coverage result display

infra/
  livekit.yaml          # LiveKit server config
  livekit-sip.yaml      # SIP trunk config (for real PSTN calls)
```

## Real Phone Calls (Production)

To call real insurance payer lines:

1. Set `DEV_MOCK_IVR=false` in `.env`
2. Set up a Twilio account with Elastic SIP Trunking
3. Configure `infra/livekit-sip.yaml` with your trunk credentials
4. Run `python scripts/setup_sip_trunk.py` to register the trunk with LiveKit

## License

MIT
