# CoverCheck Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an AI voice agent that calls insurance companies, navigates their IVR, waits on hold, speaks to a rep, and returns structured coverage details (covered, copay, coinsurance, prior auth) — with a training loop that improves the agent on every call.

**Architecture:** Phase 1 is fully free: the "phone call" is simulated inside a LiveKit room where the agent and a Mock IVR server communicate via audio. The FastAPI backend creates LiveKit rooms and dispatches agents. The React frontend joins the room and streams real-time transcripts. Phase 2 swaps the mock IVR for a Telnyx SIP trunk with zero changes to agent logic.

**Tech Stack:** Python 3.11, LiveKit Agents, Gemini 2.5 Flash Native Audio (livekit-plugins-google), FastAPI, Cloud Firestore, React 18 + Vite, LiveKit JS SDK, Google Material Design tokens

---

## Prerequisites

Before starting, install these on your machine:
- Python 3.11+: `brew install python@3.11`
- Node 20+: `brew install node`
- Docker Desktop (for Cloud Run local testing)
- LiveKit CLI: `brew install livekit`
- Google Cloud CLI: `brew install google-cloud-sdk`

Create a `.env` file at project root (never commit this):
```
LIVEKIT_URL=ws://localhost:7880
LIVEKIT_API_KEY=devkey
LIVEKIT_API_SECRET=secret
GOOGLE_API_KEY=<your Gemini API key from aistudio.google.com>
FIRESTORE_PROJECT_ID=<your GCP project id>
```

---

## Phase 1: Project Foundation

### Task 1: Repo Scaffold + LiveKit Local Server

**Files:**
- Create: `docker-compose.yml`
- Create: `agent/requirements.txt`
- Create: `api/requirements.txt`
- Create: `frontend/package.json`
- Create: `.env.example`
- Create: `.gitignore`

- [ ] **Step 1: Create root .gitignore**

```
.env
__pycache__/
*.pyc
node_modules/
dist/
.venv/
*.egg-info/
.superpowers/
```

- [ ] **Step 2: Create docker-compose.yml to run LiveKit locally**

```yaml
version: "3"
services:
  livekit:
    image: livekit/livekit-server:latest
    ports:
      - "7880:7880"
      - "7881:7881"
      - "7882:7882/udp"
    environment:
      - LIVEKIT_KEYS=devkey:secret
    command: --dev
```

- [ ] **Step 3: Start LiveKit**

```bash
docker-compose up -d livekit
```

Expected: LiveKit server running at ws://localhost:7880

- [ ] **Step 4: Create agent/requirements.txt**

```
livekit-agents>=1.0
livekit-plugins-google>=1.0
google-cloud-firestore>=2.19
pyyaml>=6.0
python-dotenv>=1.0
numpy>=1.26
websockets>=12.0
fastapi>=0.115
uvicorn>=0.30
httpx>=0.27
pytest>=8.0
pytest-asyncio>=0.23
```

- [ ] **Step 5: Create api/requirements.txt**

```
fastapi>=0.115
uvicorn>=0.30
google-cloud-firestore>=2.19
livekit>=0.17
python-dotenv>=1.0
httpx>=0.27
pytest>=8.0
pytest-asyncio>=0.23
```

- [ ] **Step 6: Set up Python virtualenvs**

```bash
cd agent && python3.11 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cd ../api && python3.11 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
```

Expected: Both install without errors

- [ ] **Step 7: Create .env.example**

```
LIVEKIT_URL=ws://localhost:7880
LIVEKIT_API_KEY=devkey
LIVEKIT_API_SECRET=secret
GOOGLE_API_KEY=
FIRESTORE_PROJECT_ID=
FIRESTORE_EMULATOR_HOST=localhost:8080
```

- [ ] **Step 8: Create frontend with Vite + React**

```bash
cd frontend && npm create vite@latest . -- --template react && npm install
npm install livekit-client @livekit/components-react
```

- [ ] **Step 9: Commit**

```bash
git init
git add docker-compose.yml agent/requirements.txt api/requirements.txt frontend/package.json .env.example .gitignore
git commit -m "feat: project scaffold with LiveKit local server"
```

---

### Task 2: Firestore Emulator + Schema

**Files:**
- Create: `api/db.py`
- Create: `api/tests/test_db.py`

- [ ] **Step 1: Start Firestore emulator**

```bash
gcloud emulators firestore start --host-port=localhost:8080
```

In a new terminal, set the env var:
```bash
export FIRESTORE_EMULATOR_HOST=localhost:8080
```

- [ ] **Step 2: Write the failing test**

Create `api/tests/test_db.py`:
```python
import pytest
import asyncio
import os
os.environ["FIRESTORE_EMULATOR_HOST"] = "localhost:8080"

from api.db import save_call, get_call, save_payer_config, get_payer_config

@pytest.mark.asyncio
async def test_save_and_get_call():
    call = {
        "id": "test-call-1",
        "procedure": "MRI Scan",
        "payer": "aetna",
        "member_id": "encrypted:ABC123",
        "status": "success",
        "result": {
            "covered": True,
            "copay": 200,
            "coinsurance": 20,
            "deductible_met": True,
            "prior_auth_required": False,
        },
        "transcript": "Agent: Hello...",
        "score": 0.95,
        "reviewed": False,
    }
    await save_call(call)
    fetched = await get_call("test-call-1")
    assert fetched["procedure"] == "MRI Scan"
    assert fetched["result"]["copay"] == 200

@pytest.mark.asyncio
async def test_save_and_get_payer_config():
    await save_payer_config("aetna", {"phone": "1-800-624-0756", "steps": []}, version=1)
    config = await get_payer_config("aetna")
    assert config["phone"] == "1-800-624-0756"
```

- [ ] **Step 3: Run test to verify it fails**

```bash
cd api && source .venv/bin/activate
pytest tests/test_db.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'api.db'`

- [ ] **Step 4: Implement db.py**

Create `api/db.py`:
```python
import os
from google.cloud import firestore

_client = None

def _get_client():
    global _client
    if _client is None:
        _client = firestore.AsyncClient(project=os.getenv("FIRESTORE_PROJECT_ID", "covercheck-dev"))
    return _client

async def save_call(call: dict):
    db = _get_client()
    await db.collection("calls").document(call["id"]).set(call)

async def get_call(call_id: str) -> dict | None:
    db = _get_client()
    doc = await db.collection("calls").document(call_id).get()
    return doc.to_dict() if doc.exists else None

async def save_payer_config(payer: str, config: dict, version: int):
    db = _get_client()
    await db.collection("payer_configs").document(payer).set({
        "config": config,
        "version": version,
    })

async def get_payer_config(payer: str) -> dict | None:
    db = _get_client()
    doc = await db.collection("payer_configs").document(payer).get()
    if not doc.exists:
        return None
    return doc.to_dict()["config"]

async def save_training_example(example: dict):
    db = _get_client()
    await db.collection("training_examples").add(example)

async def get_review_queue(limit: int = 20) -> list[dict]:
    db = _get_client()
    query = (
        db.collection("calls")
        .where("reviewed", "==", False)
        .where("score", "<", 0.80)
        .limit(limit)
    )
    docs = await query.get()
    return [d.to_dict() for d in docs]
```

- [ ] **Step 5: Run test to verify it passes**

```bash
pytest tests/test_db.py -v
```

Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add api/db.py api/tests/test_db.py
git commit -m "feat: Firestore schema with save/get for calls and payer configs"
```

---

## Phase 2: LiveKit Agent Core

### Task 3: Agent Entry Point + Gemini Integration

**Files:**
- Create: `agent/main.py`
- Create: `agent/tests/test_agent_connects.py`

- [ ] **Step 1: Write a smoke test that the agent can connect to LiveKit**

Create `agent/tests/test_agent_connects.py`:
```python
import pytest
import os
os.environ.setdefault("LIVEKIT_URL", "ws://localhost:7880")
os.environ.setdefault("LIVEKIT_API_KEY", "devkey")
os.environ.setdefault("LIVEKIT_API_SECRET", "secret")

from agent.main import create_agent_session

def test_create_agent_session_returns_session():
    session = create_agent_session()
    assert session is not None
```

- [ ] **Step 2: Run test to verify it fails**

```bash
cd agent && source .venv/bin/activate
pytest tests/test_agent_connects.py -v
```

Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 3: Implement agent/main.py**

Create `agent/main.py`:
```python
import os
import asyncio
import logging
from dotenv import load_dotenv

from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    RoomInputOptions,
    WorkerOptions,
    cli,
)
from livekit.plugins import google
from livekit.plugins import noise_cancellation

from agent.payer_runner import PayerRunner
from agent.result_extractor import extract_result
from agent.training.recorder import CallRecorder

load_dotenv()
logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a benefits verification specialist calling an insurance company on behalf of a patient.
Your job is to:
1. Navigate the IVR phone system using the steps provided
2. Wait patiently on hold without speaking
3. When a live representative answers, politely verify benefits for the specified procedure
4. Ask clearly about: coverage status, copay amount, coinsurance percentage, deductible status, prior authorization requirements
5. Be professional, clear, and concise

Current task will be provided when the call starts."""

def create_agent_session() -> AgentSession:
    return AgentSession(
        llm=google.beta.realtime.RealtimeModel(
            model="gemini-2.5-flash-preview-native-audio-dialog",
            voice="Charon",
            system_instruction=SYSTEM_PROMPT,
        )
    )

class InsuranceCallAgent(Agent):
    def __init__(self, job_data: dict):
        super().__init__(instructions=SYSTEM_PROMPT)
        self.job_data = job_data
        self.recorder = CallRecorder(job_data["call_id"])

    async def on_enter(self):
        payer = self.job_data["payer"]
        procedure = self.job_data["procedure"]
        member_id = self.job_data["member_id"]

        # Wire transcript events to recorder
        self.session.on("agent_speech_committed", lambda e: self.recorder.add_utterance("agent", e.text))
        self.session.on("user_speech_committed", lambda e: self.recorder.add_utterance("ivr", e.text))

        runner = PayerRunner(payer, self.session)
        await runner.execute(member_id=member_id, procedure=procedure)

        # Score and save the completed call
        transcript = self.recorder.get_transcript()
        result = extract_result(transcript, procedure=procedure)

        from agent.training.scorer import score_call
        score = score_call(result.to_dict(), transcript=transcript)

        await self.recorder.finish(
            payer=payer,
            procedure=procedure,
            result=result.to_dict(),
            score=score,
        )

async def entrypoint(ctx: JobContext):
    await ctx.connect()
    job_data = ctx.job.metadata  # JSON string with payer, procedure, member_id, call_id
    import json
    data = json.loads(job_data) if isinstance(job_data, str) else job_data

    session = create_agent_session()
    await session.start(
        room=ctx.room,
        agent=InsuranceCallAgent(data),
        room_input_options=RoomInputOptions(
            noise_cancellation=noise_cancellation.BVC(),
        ),
    )

if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
```

- [ ] **Step 4: Run test to verify it passes**

```bash
pytest tests/test_agent_connects.py -v
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agent/main.py agent/tests/test_agent_connects.py
git commit -m "feat: LiveKit agent entry point with Gemini 2.5 Flash Native Audio"
```

---

### Task 4: Payer State Machine Loader

**Files:**
- Create: `agent/payer_runner.py`
- Create: `agent/payers/aetna.yaml`
- Create: `agent/payers/uhc.yaml`
- Create: `agent/payers/bcbs.yaml`
- Create: `agent/payers/cigna.yaml`
- Create: `agent/payers/humana.yaml`
- Create: `agent/tests/test_payer_runner.py`

- [ ] **Step 1: Write failing tests**

Create `agent/tests/test_payer_runner.py`:
```python
import pytest
from agent.payer_runner import load_payer_config, PayerRunner

def test_load_aetna_config():
    config = load_payer_config("aetna")
    assert config["phone"] is not None
    assert len(config["steps"]) > 0

def test_load_uhc_config():
    config = load_payer_config("uhc")
    assert config["phone"] is not None

def test_unknown_payer_raises():
    with pytest.raises(ValueError, match="Unknown payer"):
        load_payer_config("unknown_payer_xyz")

def test_payer_runner_builds_task_prompt():
    config = load_payer_config("aetna")
    prompt = PayerRunner._build_task_prompt(
        config,
        member_id="XYZ123",
        procedure="MRI Scan",
        npi="1234567890",
    )
    assert "MRI Scan" in prompt
    assert "XYZ123" in prompt
```

- [ ] **Step 2: Run to verify failing**

```bash
pytest tests/test_payer_runner.py -v
```

Expected: FAIL

- [ ] **Step 3: Create Aetna YAML**

Create `agent/payers/aetna.yaml`:
```yaml
payer: aetna
name: Aetna
phone: "1-800-624-0756"
steps:
  - type: say
    text: "benefits"
  - type: wait_for
    phrase: "CPT code"
  - type: send_dtmf
    value: "{cpt_code}"
  - type: wait_for
    phrase: "member ID"
  - type: send_dtmf
    value: "{member_id}"
  - type: wait_for
    phrase: "date of birth"
  - type: send_dtmf
    value: "{dob_dtmf}"
  - type: wait_for
    phrase: "representative"
  - type: hold
```

- [ ] **Step 4: Create UHC YAML**

Create `agent/payers/uhc.yaml`:
```yaml
payer: uhc
name: UnitedHealthcare
phone: "1-866-892-5994"
steps:
  - type: say
    text: "benefits"
  - type: wait_for
    phrase: "provider NPI"
  - type: send_dtmf
    value: "{npi}"
  - type: wait_for
    phrase: "member ID"
  - type: send_dtmf
    value: "{member_id}"
  - type: wait_for
    phrase: "date of birth"
  - type: send_dtmf
    value: "{dob_dtmf}"
  - type: wait_for
    phrase: "representative"
  - type: hold
```

- [ ] **Step 5: Create BCBS YAML**

Create `agent/payers/bcbs.yaml`:
```yaml
payer: bcbs
name: Blue Cross Blue Shield
phone: "1-800-786-2583"
steps:
  - type: say
    text: "provider services"
  - type: wait_for
    phrase: "member ID"
  - type: send_dtmf
    value: "{member_id}"
  - type: wait_for
    phrase: "date of birth"
  - type: send_dtmf
    value: "{dob_dtmf}"
  - type: wait_for
    phrase: "representative"
  - type: hold
```

- [ ] **Step 6: Create Cigna YAML**

Create `agent/payers/cigna.yaml`:
```yaml
payer: cigna
name: Cigna
phone: "1-800-244-6224"
steps:
  - type: say
    text: "benefits verification"
  - type: wait_for
    phrase: "member ID"
  - type: send_dtmf
    value: "{member_id}"
  - type: wait_for
    phrase: "date of birth"
  - type: send_dtmf
    value: "{dob_dtmf}"
  - type: wait_for
    phrase: "representative"
  - type: hold
```

- [ ] **Step 7: Create Humana YAML**

Create `agent/payers/humana.yaml`:
```yaml
payer: humana
name: Humana
phone: "1-800-448-6262"
steps:
  - type: say
    text: "benefits"
  - type: wait_for
    phrase: "member ID"
  - type: send_dtmf
    value: "{member_id}"
  - type: wait_for
    phrase: "date of birth"
  - type: send_dtmf
    value: "{dob_dtmf}"
  - type: wait_for
    phrase: "representative"
  - type: hold
```

- [ ] **Step 8: Implement payer_runner.py**

Create `agent/payer_runner.py`:
```python
import os
import yaml
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from livekit.agents import AgentSession

PAYERS_DIR = Path(__file__).parent / "payers"

def load_payer_config(payer: str) -> dict:
    path = PAYERS_DIR / f"{payer}.yaml"
    if not path.exists():
        raise ValueError(f"Unknown payer: {payer}. Add {payer}.yaml to agent/payers/")
    with open(path) as f:
        return yaml.safe_load(f)

class PayerRunner:
    def __init__(self, payer: str, session: "AgentSession"):
        self.config = load_payer_config(payer)
        self.session = session
        self._failed_steps = 0

    @staticmethod
    def _build_task_prompt(config: dict, member_id: str, procedure: str, npi: str = "", dob: str = "") -> str:
        payer_name = config.get("name", config["payer"])
        steps_description = "\n".join(
            f"  {i+1}. {step['type']}: {step.get('text') or step.get('phrase') or step.get('value') or ''}"
            for i, step in enumerate(config["steps"])
        )
        return (
            f"You are calling {payer_name} to verify benefits for procedure: {procedure}\n"
            f"Member ID: {member_id}\n"
            f"Provider NPI: {npi or 'not provided'}\n"
            f"Follow this exact sequence:\n{steps_description}\n"
            f"After reaching a representative, ask about:\n"
            f"1. Is {procedure} covered under this plan?\n"
            f"2. What is the copay?\n"
            f"3. What is the coinsurance percentage?\n"
            f"4. Has the deductible been met?\n"
            f"5. Is prior authorization required?\n"
            f"Listen carefully and note all amounts and requirements."
        )

    async def execute(self, member_id: str, procedure: str, npi: str = "", dob: str = ""):
        prompt = self._build_task_prompt(
            self.config, member_id=member_id, procedure=procedure, npi=npi, dob=dob
        )
        await self.session.generate_reply(instructions=prompt)
```

- [ ] **Step 9: Run tests to verify passing**

```bash
pytest tests/test_payer_runner.py -v
```

Expected: PASS (4 tests)

- [ ] **Step 10: Commit**

```bash
git add agent/payer_runner.py agent/payers/
git commit -m "feat: payer state machine loader with YAML configs for 5 major payers"
```

---

### Task 5: Hold Music Detector

**Files:**
- Create: `agent/hold_detector/detector.py`
- Create: `agent/tests/test_hold_detector.py`

- [ ] **Step 1: Write failing tests**

Create `agent/tests/test_hold_detector.py`:
```python
import pytest
import numpy as np
from agent.hold_detector.detector import HoldMusicDetector

def make_audio(freq_hz: float, duration_s: float = 1.0, sample_rate: int = 16000) -> bytes:
    """Generate a pure tone as 16-bit PCM bytes."""
    t = np.linspace(0, duration_s, int(sample_rate * duration_s))
    wave = (np.sin(2 * np.pi * freq_hz * t) * 32767).astype(np.int16)
    return wave.tobytes()

def make_silence(duration_s: float = 1.0, sample_rate: int = 16000) -> bytes:
    return bytes(int(sample_rate * duration_s) * 2)

def make_speech_like(duration_s: float = 1.0, sample_rate: int = 16000) -> bytes:
    """Generate noise-like audio simulating speech."""
    t = np.linspace(0, duration_s, int(sample_rate * duration_s))
    wave = np.zeros_like(t)
    for freq in [200, 400, 800, 1600, 3200]:
        wave += np.sin(2 * np.pi * freq * t + np.random.random())
    wave = (wave / wave.max() * 16000).astype(np.int16)
    return wave.tobytes()

def test_pure_tone_is_hold_music():
    detector = HoldMusicDetector()
    audio = make_audio(440)  # A4 note, common in hold music
    assert detector.is_hold_music(audio) is True

def test_silence_is_not_hold_music():
    detector = HoldMusicDetector()
    audio = make_silence()
    assert detector.is_hold_music(audio) is False

def test_speech_like_audio_is_not_hold_music():
    detector = HoldMusicDetector()
    audio = make_speech_like()
    assert detector.is_hold_music(audio) is False
```

- [ ] **Step 2: Run to verify failing**

```bash
pytest tests/test_hold_detector.py -v
```

Expected: FAIL

- [ ] **Step 3: Implement detector.py**

Create `agent/hold_detector/__init__.py` (empty)

Create `agent/hold_detector/detector.py`:
```python
import numpy as np

SAMPLE_RATE = 16000
BYTES_PER_SAMPLE = 2  # 16-bit PCM

class HoldMusicDetector:
    """
    Detects hold music by looking for sustained tonal audio with
    low spectral entropy (hold music is periodic; speech is not).
    """

    def __init__(self, silence_threshold: float = 0.01, entropy_threshold: float = 3.5):
        self.silence_threshold = silence_threshold
        self.entropy_threshold = entropy_threshold

    def is_hold_music(self, pcm_bytes: bytes) -> bool:
        if len(pcm_bytes) < BYTES_PER_SAMPLE:
            return False

        samples = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0

        rms = float(np.sqrt(np.mean(samples ** 2)))
        if rms < self.silence_threshold:
            return False  # silence, not hold music

        fft = np.abs(np.fft.rfft(samples))
        fft_norm = fft / (fft.sum() + 1e-10)
        entropy = float(-np.sum(fft_norm * np.log2(fft_norm + 1e-10)))

        # Hold music has low entropy (concentrated frequency content)
        # Speech has high entropy (spread across many frequencies)
        return entropy < self.entropy_threshold
```

- [ ] **Step 4: Run tests to verify passing**

```bash
pytest tests/test_hold_detector.py -v
```

Expected: PASS (3 tests)

- [ ] **Step 5: Commit**

```bash
git add agent/hold_detector/
git commit -m "feat: hold music detector using spectral entropy"
```

---

### Task 6: Result Extractor

**Files:**
- Create: `agent/result_extractor.py`
- Create: `agent/tests/test_result_extractor.py`

- [ ] **Step 1: Write failing tests**

Create `agent/tests/test_result_extractor.py`:
```python
import pytest
from agent.result_extractor import extract_result, CoverageResult

def test_extract_covered_with_copay():
    transcript = """
    Agent: Is MRI Scan covered under this plan?
    Rep: Yes, MRI scans are covered as an in-network benefit.
    Agent: What is the copay?
    Rep: Your copay is $200 per visit.
    Agent: And the coinsurance?
    Rep: After your deductible, you pay 20% coinsurance.
    Agent: Has the deductible been met?
    Rep: Yes, your deductible has been met for this year.
    Agent: Is prior authorization required?
    Rep: Yes, you will need a prior authorization before the procedure.
    """
    result = extract_result(transcript, procedure="MRI Scan")
    assert result.covered is True
    assert result.copay == 200
    assert result.coinsurance == 20
    assert result.deductible_met is True
    assert result.prior_auth_required is True

def test_extract_not_covered():
    transcript = """
    Rep: I'm sorry, that procedure is not covered under your current plan.
    """
    result = extract_result(transcript, procedure="Experimental Surgery")
    assert result.covered is False

def test_extract_returns_coverage_result_type():
    result = extract_result("", procedure="MRI")
    assert isinstance(result, CoverageResult)
```

- [ ] **Step 2: Run to verify failing**

```bash
pytest tests/test_result_extractor.py -v
```

Expected: FAIL

- [ ] **Step 3: Implement result_extractor.py**

Create `agent/result_extractor.py`:
```python
import json
import os
import re
from dataclasses import dataclass, field, asdict
from typing import Optional

import google.generativeai as genai

genai.configure(api_key=os.getenv("GOOGLE_API_KEY", ""))

@dataclass
class CoverageResult:
    covered: Optional[bool] = None
    copay: Optional[float] = None
    coinsurance: Optional[float] = None
    deductible_met: Optional[bool] = None
    prior_auth_required: Optional[bool] = None
    notes: str = ""
    confidence: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)

EXTRACTION_PROMPT = """Extract insurance coverage information from this call transcript.
Procedure: {procedure}

Transcript:
{transcript}

Return ONLY valid JSON with these exact keys (use null if not mentioned):
{{
  "covered": true/false/null,
  "copay": number or null,
  "coinsurance": number or null,
  "deductible_met": true/false/null,
  "prior_auth_required": true/false/null,
  "notes": "any important caveats",
  "confidence": 0.0-1.0
}}"""

def extract_result(transcript: str, procedure: str) -> CoverageResult:
    if not transcript.strip():
        return CoverageResult(confidence=0.0)

    model = genai.GenerativeModel("gemini-2.5-flash")
    prompt = EXTRACTION_PROMPT.format(procedure=procedure, transcript=transcript)

    try:
        response = model.generate_content(
            prompt,
            generation_config=genai.GenerationConfig(
                response_mime_type="application/json",
                temperature=0,
            ),
        )
        data = json.loads(response.text)
        return CoverageResult(
            covered=data.get("covered"),
            copay=data.get("copay"),
            coinsurance=data.get("coinsurance"),
            deductible_met=data.get("deductible_met"),
            prior_auth_required=data.get("prior_auth_required"),
            notes=data.get("notes", ""),
            confidence=float(data.get("confidence", 0.0)),
        )
    except Exception:
        return CoverageResult(confidence=0.0)
```

- [ ] **Step 4: Run tests**

```bash
pytest tests/test_result_extractor.py -v
```

Expected: PASS (note: test_extract_covered_with_copay and test_extract_not_covered call Gemini API — ensure GOOGLE_API_KEY is set)

- [ ] **Step 5: Commit**

```bash
git add agent/result_extractor.py agent/tests/test_result_extractor.py
git commit -m "feat: result extractor using Gemini structured JSON output"
```

---

## Phase 3: Training Loop

### Task 7: Call Recorder

**Files:**
- Create: `agent/training/__init__.py`
- Create: `agent/training/recorder.py`
- Create: `agent/tests/test_recorder.py`

- [ ] **Step 1: Write failing tests**

Create `agent/tests/test_recorder.py`:
```python
import pytest
import os
os.environ["FIRESTORE_EMULATOR_HOST"] = "localhost:8080"

from agent.training.recorder import CallRecorder

@pytest.mark.asyncio
async def test_recorder_saves_transcript():
    recorder = CallRecorder("test-call-record-1")
    recorder.add_utterance(speaker="agent", text="Hello, I'm calling about benefits.")
    recorder.add_utterance(speaker="ivr", text="Please enter your member ID.")
    transcript = recorder.get_transcript()
    assert "Hello, I'm calling about benefits." in transcript
    assert "Please enter your member ID." in transcript

@pytest.mark.asyncio
async def test_recorder_finish_saves_to_firestore():
    recorder = CallRecorder("test-call-record-2")
    recorder.add_utterance(speaker="agent", text="Test utterance")
    await recorder.finish(
        payer="aetna",
        procedure="MRI Scan",
        result={"covered": True, "copay": 200},
    )
    # If no exception, Firestore write succeeded
```

- [ ] **Step 2: Run to verify failing**

```bash
pytest tests/test_recorder.py -v
```

Expected: FAIL

- [ ] **Step 3: Implement recorder.py**

Create `agent/training/__init__.py` (empty)

Create `agent/training/recorder.py`:
```python
import asyncio
import sys
import os
from datetime import datetime, timezone

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent.parent / "api"))
from db import save_call

class CallRecorder:
    def __init__(self, call_id: str):
        self.call_id = call_id
        self._utterances: list[dict] = []

    def add_utterance(self, speaker: str, text: str):
        self._utterances.append({"speaker": speaker, "text": text})

    def get_transcript(self) -> str:
        return "\n".join(f"{u['speaker'].title()}: {u['text']}" for u in self._utterances)

    async def finish(self, payer: str, procedure: str, result: dict, score: float = 0.0):
        call = {
            "id": self.call_id,
            "payer": payer,
            "procedure": procedure,
            "status": "success" if score >= 0.8 else "partial" if score >= 0.5 else "failed",
            "result": result,
            "transcript": self.get_transcript(),
            "score": score,
            "reviewed": False,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        await save_call(call)
```

- [ ] **Step 4: Run tests to verify passing**

```bash
pytest tests/test_recorder.py -v
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agent/training/ agent/tests/test_recorder.py
git commit -m "feat: call recorder that saves transcripts to Firestore"
```

---

### Task 8: Auto-Scorer

**Files:**
- Create: `agent/training/scorer.py`
- Create: `agent/tests/test_scorer.py`

- [ ] **Step 1: Write failing tests**

Create `agent/tests/test_scorer.py`:
```python
import pytest
from agent.training.scorer import score_call

def test_full_result_scores_high():
    result = {
        "covered": True,
        "copay": 200,
        "coinsurance": 20,
        "deductible_met": True,
        "prior_auth_required": False,
    }
    score = score_call(result, transcript="Agent successfully obtained all benefits information.")
    assert score >= 0.8

def test_empty_result_scores_zero():
    result = {"covered": None, "copay": None, "coinsurance": None, "deductible_met": None, "prior_auth_required": None}
    score = score_call(result, transcript="")
    assert score == 0.0

def test_partial_result_scores_medium():
    result = {"covered": True, "copay": 200, "coinsurance": None, "deductible_met": None, "prior_auth_required": None}
    score = score_call(result, transcript="Partial info obtained.")
    assert 0.3 <= score <= 0.7
```

- [ ] **Step 2: Run to verify failing**

```bash
pytest tests/test_scorer.py -v
```

Expected: FAIL

- [ ] **Step 3: Implement scorer.py**

Create `agent/training/scorer.py`:
```python
FIELDS = ["covered", "copay", "coinsurance", "deductible_met", "prior_auth_required"]
WEIGHTS = {"covered": 0.35, "copay": 0.25, "coinsurance": 0.15, "deductible_met": 0.15, "prior_auth_required": 0.10}

def score_call(result: dict, transcript: str) -> float:
    if not result or not any(result.get(f) is not None for f in FIELDS):
        return 0.0

    score = sum(
        WEIGHTS[field]
        for field in FIELDS
        if result.get(field) is not None
    )
    return round(min(score, 1.0), 3)
```

- [ ] **Step 4: Run tests to verify passing**

```bash
pytest tests/test_scorer.py -v
```

Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agent/training/scorer.py agent/tests/test_scorer.py
git commit -m "feat: weighted auto-scorer for call results"
```

---

## Phase 4: FastAPI Backend

### Task 9: FastAPI Checks Endpoints

**Files:**
- Create: `api/main.py`
- Create: `api/routers/checks.py`
- Create: `api/routers/training.py`
- Create: `api/tests/test_checks_api.py`

- [ ] **Step 1: Write failing tests**

Create `api/tests/test_checks_api.py`:
```python
import pytest
import os
os.environ["FIRESTORE_EMULATOR_HOST"] = "localhost:8080"
os.environ.setdefault("LIVEKIT_URL", "ws://localhost:7880")
os.environ.setdefault("LIVEKIT_API_KEY", "devkey")
os.environ.setdefault("LIVEKIT_API_SECRET", "secret")

from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)

def test_list_payers():
    response = client.get("/payers")
    assert response.status_code == 200
    payers = response.json()
    assert any(p["id"] == "aetna" for p in payers)
    assert any(p["id"] == "uhc" for p in payers)

def test_create_check_returns_call_id():
    response = client.post("/checks", json={
        "procedure": "MRI Scan",
        "payer": "aetna",
        "member_id": "TEST123",
    })
    assert response.status_code == 200
    data = response.json()
    assert "call_id" in data
    assert "room_token" in data

def test_get_check_status():
    # First create a check
    create_resp = client.post("/checks", json={
        "procedure": "MRI Scan",
        "payer": "aetna",
        "member_id": "TEST123",
    })
    call_id = create_resp.json()["call_id"]

    # Then get status
    status_resp = client.get(f"/checks/{call_id}")
    assert status_resp.status_code == 200
    data = status_resp.json()
    assert data["call_id"] == call_id
    assert "status" in data
```

- [ ] **Step 2: Run to verify failing**

```bash
cd api && source .venv/bin/activate
pytest tests/test_checks_api.py -v
```

Expected: FAIL

- [ ] **Step 3: Implement api/routers/checks.py**

Create `api/routers/checks.py`:
```python
import uuid
import json
from fastapi import APIRouter
from pydantic import BaseModel
from livekit import api as livekit_api
import os

from api.db import save_call, get_call, get_payer_config

router = APIRouter()

SUPPORTED_PAYERS = [
    {"id": "aetna", "name": "Aetna"},
    {"id": "uhc", "name": "UnitedHealthcare"},
    {"id": "bcbs", "name": "Blue Cross Blue Shield"},
    {"id": "cigna", "name": "Cigna"},
    {"id": "humana", "name": "Humana"},
]

class CheckRequest(BaseModel):
    procedure: str
    payer: str
    member_id: str
    npi: str = ""
    dob: str = ""

@router.get("/payers")
async def list_payers():
    return SUPPORTED_PAYERS

@router.post("/checks")
async def create_check(req: CheckRequest):
    call_id = str(uuid.uuid4())
    room_name = f"check-{call_id}"

    lk = livekit_api.LiveKitAPI(
        url=os.getenv("LIVEKIT_URL"),
        api_key=os.getenv("LIVEKIT_API_KEY"),
        api_secret=os.getenv("LIVEKIT_API_SECRET"),
    )

    token = (
        livekit_api.AccessToken(
            os.getenv("LIVEKIT_API_KEY"),
            os.getenv("LIVEKIT_API_SECRET"),
        )
        .with_identity("user")
        .with_name("User")
        .with_grants(livekit_api.VideoGrants(room_join=True, room=room_name))
        .to_jwt()
    )

    job_metadata = json.dumps({
        "call_id": call_id,
        "payer": req.payer,
        "procedure": req.procedure,
        "member_id": req.member_id,
        "npi": req.npi,
        "dob": req.dob,
        "room_name": room_name,
    })

    await lk.agent.create_dispatch(
        livekit_api.CreateAgentDispatchRequest(
            room=room_name,
            agent_name="insurance-agent",
            metadata=job_metadata,
        )
    )
    await lk.aclose()

    await save_call({
        "id": call_id,
        "procedure": req.procedure,
        "payer": req.payer,
        "member_id": f"encrypted:{req.member_id}",
        "status": "pending",
        "result": None,
        "transcript": "",
        "score": 0.0,
        "reviewed": False,
    })

    return {"call_id": call_id, "room_token": token, "room_name": room_name}

@router.get("/checks/{call_id}")
async def get_check(call_id: str):
    call = await get_call(call_id)
    if not call:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Check not found")
    return {"call_id": call_id, **call}

@router.get("/checks")
async def list_checks():
    from api.db import _get_client
    db = _get_client()
    docs = await db.collection("calls").order_by("created_at", direction="DESCENDING").limit(50).get()
    return [d.to_dict() for d in docs]
```

- [ ] **Step 4: Implement api/routers/training.py**

Create `api/routers/training.py`:
```python
from fastapi import APIRouter
from pydantic import BaseModel
from api.db import get_review_queue, save_call, save_training_example
from datetime import datetime, timezone

router = APIRouter()

class ReviewSubmission(BaseModel):
    call_id: str
    correct_result: dict
    notes: str = ""

@router.get("/training/queue")
async def get_queue():
    return await get_review_queue()

@router.post("/training/review")
async def submit_review(submission: ReviewSubmission):
    await save_training_example({
        "call_id": submission.call_id,
        "type": "corrected",
        "correct_result": submission.correct_result,
        "notes": submission.notes,
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    await save_call({"id": submission.call_id, "reviewed": True, "score": 1.0})
    return {"status": "ok"}
```

- [ ] **Step 5: Implement api/main.py**

Create `api/main.py`:
```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from api.routers.checks import router as checks_router
from api.routers.training import router as training_router

app = FastAPI(title="CoverCheck API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(checks_router)
app.include_router(training_router)

@app.get("/health")
async def health():
    return {"status": "ok"}
```

- [ ] **Step 6: Run tests to verify passing**

```bash
pytest tests/test_checks_api.py -v
```

Expected: PASS (3 tests)

- [ ] **Step 7: Start the API and verify manually**

```bash
uvicorn api.main:app --reload --port 8000
```

Open http://localhost:8000/payers — should return the 5 payers as JSON.

- [ ] **Step 8: Commit**

```bash
git add api/main.py api/routers/ api/tests/test_checks_api.py
git commit -m "feat: FastAPI endpoints for checks, payers, and training queue"
```

---

## Phase 5: Mock IVR Server

### Task 10: Mock IVR Server

The Mock IVR server simulates an insurance company phone tree so you can test the agent without making real calls. It connects to the LiveKit room as a participant and plays scripted IVR prompts, expecting specific responses.

**Files:**
- Create: `agent/mock_ivr/server.py`
- Create: `agent/mock_ivr/scripts/aetna.py`
- Create: `agent/tests/test_mock_ivr.py`

- [ ] **Step 1: Write failing test**

Create `agent/tests/test_mock_ivr.py`:
```python
import pytest
from agent.mock_ivr.scripts.aetna import AETNA_SCRIPT

def test_aetna_script_has_required_steps():
    step_types = [s["type"] for s in AETNA_SCRIPT]
    assert "prompt" in step_types   # IVR says something
    assert "expect" in step_types   # IVR expects a response
    assert "rep" in step_types      # Rep answers benefits questions

def test_aetna_script_ends_with_result():
    last = AETNA_SCRIPT[-1]
    assert last["type"] == "rep"
    assert "covered" in last["text"].lower() or "benefit" in last["text"].lower()
```

- [ ] **Step 2: Run to verify failing**

```bash
pytest tests/test_mock_ivr.py -v
```

Expected: FAIL

- [ ] **Step 3: Create Aetna mock script**

Create `agent/mock_ivr/scripts/__init__.py` (empty)

Create `agent/mock_ivr/scripts/aetna.py`:
```python
AETNA_SCRIPT = [
    {"type": "prompt", "text": "Thank you for calling Aetna. For benefits, press 1."},
    {"type": "expect", "value": "1", "timeout_s": 10},
    {"type": "prompt", "text": "Please enter your CPT code followed by pound."},
    {"type": "expect", "value": "any_dtmf", "timeout_s": 15},
    {"type": "prompt", "text": "Please enter your member ID followed by pound."},
    {"type": "expect", "value": "any_dtmf", "timeout_s": 15},
    {"type": "prompt", "text": "Please enter the member date of birth as month day year."},
    {"type": "expect", "value": "any_dtmf", "timeout_s": 15},
    {"type": "prompt", "text": "Please hold while we connect you to a representative."},
    {"type": "hold", "duration_s": 5},
    {
        "type": "rep",
        "text": (
            "Thank you for holding. This is Sarah with Aetna provider services. "
            "How can I help you today?"
        ),
    },
    {
        "type": "rep_answer",
        "trigger": "covered",
        "text": (
            "Yes, that procedure is covered under this plan as an in-network benefit. "
            "The member's copay is $200 per procedure. "
            "After the deductible, which has been met, there is 20% coinsurance. "
            "Prior authorization is required for this procedure. "
            "Is there anything else I can help you with?"
        ),
    },
]
```

- [ ] **Step 4: Implement mock IVR server**

Create `agent/mock_ivr/__init__.py` (empty)

Create `agent/mock_ivr/server.py`:
```python
import asyncio
import logging
import os
from livekit import rtc
from agent.mock_ivr.scripts.aetna import AETNA_SCRIPT

logger = logging.getLogger(__name__)

SCRIPTS = {"aetna": AETNA_SCRIPT}

async def run_mock_ivr(room_name: str, payer: str = "aetna"):
    """Connect to a LiveKit room as the mock IVR and run the script."""
    script = SCRIPTS.get(payer, AETNA_SCRIPT)

    room = rtc.Room()
    token = _make_ivr_token(room_name)

    await room.connect(os.getenv("LIVEKIT_URL", "ws://localhost:7880"), token)
    logger.info(f"Mock IVR connected to room {room_name}")

    source = rtc.AudioSource(sample_rate=16000, num_channels=1)
    track = rtc.LocalAudioTrack.create_audio_track("ivr-audio", source)
    await room.local_participant.publish_track(track)

    for step in script:
        if step["type"] == "prompt":
            await _speak(source, step["text"])
        elif step["type"] == "expect":
            await asyncio.sleep(step.get("timeout_s", 5))
        elif step["type"] == "hold":
            await _play_hold_music(source, duration_s=step.get("duration_s", 5))
        elif step["type"] in ("rep", "rep_answer"):
            await _speak(source, step["text"])
            await asyncio.sleep(2)

    await room.disconnect()

def _make_ivr_token(room_name: str) -> str:
    from livekit import api as livekit_api
    token = (
        livekit_api.AccessToken(
            os.getenv("LIVEKIT_API_KEY", "devkey"),
            os.getenv("LIVEKIT_API_SECRET", "secret"),
        )
        .with_identity("mock-ivr")
        .with_name("Mock IVR")
        .with_grants(livekit_api.VideoGrants(room_join=True, room=room_name))
        .to_jwt()
    )
    return token

async def _speak(source: "rtc.AudioSource", text: str):
    """Send TTS audio to the room using Google TTS."""
    import google.cloud.texttospeech as tts
    import numpy as np

    client = tts.TextToSpeechClient()
    response = client.synthesize_speech(
        input=tts.SynthesisInput(text=text),
        voice=tts.VoiceSelectionParams(language_code="en-US", name="en-US-Neural2-F"),
        audio_config=tts.AudioConfig(
            audio_encoding=tts.AudioEncoding.LINEAR16,
            sample_rate_hertz=16000,
        ),
    )
    pcm = np.frombuffer(response.audio_content, dtype=np.int16)
    frame = rtc.AudioFrame(
        data=pcm.tobytes(),
        sample_rate=16000,
        num_channels=1,
        samples_per_channel=len(pcm),
    )
    await source.capture_frame(frame)

async def _play_hold_music(source: "rtc.AudioSource", duration_s: float = 5.0):
    """Play a simple tone as simulated hold music."""
    import numpy as np
    sample_rate = 16000
    total_samples = int(sample_rate * duration_s)
    t = np.linspace(0, duration_s, total_samples)
    tone = (np.sin(2 * np.pi * 440 * t) * 8000).astype(np.int16)
    frame = rtc.AudioFrame(
        data=tone.tobytes(),
        sample_rate=sample_rate,
        num_channels=1,
        samples_per_channel=total_samples,
    )
    await source.capture_frame(frame)


if __name__ == "__main__":
    import sys
    room_name = sys.argv[1] if len(sys.argv) > 1 else "test-room"
    payer = sys.argv[2] if len(sys.argv) > 2 else "aetna"
    asyncio.run(run_mock_ivr(room_name, payer))
```

- [ ] **Step 5: Run tests to verify passing**

```bash
pytest tests/test_mock_ivr.py -v
```

Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add agent/mock_ivr/ agent/tests/test_mock_ivr.py
git commit -m "feat: mock IVR server with Aetna script for Phase 1 testing"
```

---

## Phase 6: React Frontend

### Task 11: App Shell + Routing

**Files:**
- Create: `frontend/src/main.jsx`
- Create: `frontend/src/App.jsx`
- Create: `frontend/src/styles/tokens.css`
- Modify: `frontend/index.html`

- [ ] **Step 1: Install dependencies**

```bash
cd frontend
npm install react-router-dom @livekit/components-react livekit-client
```

- [ ] **Step 2: Create Google Material token CSS**

Create `frontend/src/styles/tokens.css`:
```css
:root {
  --color-primary: #1a73e8;
  --color-primary-dark: #1557b0;
  --color-primary-light: #e8f0fe;
  --color-success: #34a853;
  --color-warning: #fbbc04;
  --color-error: #ea4335;
  --color-surface: #ffffff;
  --color-background: #f8f9fa;
  --color-border: #dadce0;
  --color-text-primary: #202124;
  --color-text-secondary: #5f6368;
  --color-text-hint: #80868b;
  --radius-sm: 4px;
  --radius-md: 8px;
  --radius-lg: 24px;
  --shadow-sm: 0 1px 2px rgba(0,0,0,0.1);
  --shadow-md: 0 2px 6px rgba(0,0,0,0.12);
  font-family: 'Google Sans', 'Roboto', system-ui, sans-serif;
}

* { box-sizing: border-box; margin: 0; padding: 0; }
body { background: var(--color-background); color: var(--color-text-primary); }
```

- [ ] **Step 3: Create App.jsx with routing**

Create `frontend/src/App.jsx`:
```jsx
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import './styles/tokens.css'
import Home from './pages/Home'
import CheckDetail from './pages/CheckDetail'
import History from './pages/History'
import AdminQueue from './pages/AdminQueue'
import NavBar from './components/NavBar'

export default function App() {
  return (
    <BrowserRouter>
      <NavBar />
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/checks/:callId" element={<CheckDetail />} />
        <Route path="/history" element={<History />} />
        <Route path="/admin" element={<AdminQueue />} />
      </Routes>
    </BrowserRouter>
  )
}
```

- [ ] **Step 4: Create NavBar component**

Create `frontend/src/components/NavBar.jsx`:
```jsx
import { Link, useLocation } from 'react-router-dom'

const styles = {
  nav: {
    background: '#fff',
    borderBottom: '1px solid var(--color-border)',
    padding: '0 24px',
    display: 'flex',
    alignItems: 'center',
    height: 56,
    gap: 32,
  },
  logo: {
    fontWeight: 600,
    fontSize: 18,
    color: 'var(--color-primary)',
    textDecoration: 'none',
  },
  link: {
    fontSize: 14,
    textDecoration: 'none',
    color: 'var(--color-text-secondary)',
    padding: '4px 0',
  },
  activeLink: {
    color: 'var(--color-primary)',
    borderBottom: '2px solid var(--color-primary)',
  },
}

export default function NavBar() {
  const { pathname } = useLocation()
  const navLink = (to, label) => ({
    ...styles.link,
    ...(pathname === to ? styles.activeLink : {}),
  })
  return (
    <nav style={styles.nav}>
      <Link to="/" style={styles.logo}>CoverCheck</Link>
      <Link to="/" style={navLink('/')}>Home</Link>
      <Link to="/history" style={navLink('/history')}>History</Link>
      <Link to="/admin" style={navLink('/admin')}>Review Queue</Link>
    </nav>
  )
}
```

- [ ] **Step 5: Create placeholder pages so routing works**

Create `frontend/src/pages/Home.jsx`:
```jsx
export default function Home() { return <div style={{padding:24}}>Home</div> }
```

Create `frontend/src/pages/CheckDetail.jsx`:
```jsx
export default function CheckDetail() { return <div style={{padding:24}}>Check Detail</div> }
```

Create `frontend/src/pages/History.jsx`:
```jsx
export default function History() { return <div style={{padding:24}}>History</div> }
```

Create `frontend/src/pages/AdminQueue.jsx`:
```jsx
export default function AdminQueue() { return <div style={{padding:24}}>Admin Queue</div> }
```

- [ ] **Step 6: Start frontend and verify routing works**

```bash
cd frontend && npm run dev
```

Open http://localhost:5173 — nav bar visible, pages render at each route.

- [ ] **Step 7: Commit**

```bash
git add frontend/src/
git commit -m "feat: React app shell with routing and Google Material tokens"
```

---

### Task 12: Search-First Home Screen

**Files:**
- Modify: `frontend/src/pages/Home.jsx`
- Create: `frontend/src/components/SearchBar.jsx`
- Create: `frontend/src/api.js`

- [ ] **Step 1: Create api.js for backend calls**

Create `frontend/src/api.js`:
```js
const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'

export async function getPayers() {
  const res = await fetch(`${BASE}/payers`)
  return res.json()
}

export async function createCheck({ procedure, payer, memberId }) {
  const res = await fetch(`${BASE}/checks`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ procedure, payer, member_id: memberId }),
  })
  return res.json()
}

export async function getCheck(callId) {
  const res = await fetch(`${BASE}/checks/${callId}`)
  return res.json()
}

export async function getHistory() {
  const res = await fetch(`${BASE}/checks`)
  return res.json()
}

export async function getReviewQueue() {
  const res = await fetch(`${BASE}/training/queue`)
  return res.json()
}

export async function submitReview({ callId, correctResult, notes }) {
  const res = await fetch(`${BASE}/training/review`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ call_id: callId, correct_result: correctResult, notes }),
  })
  return res.json()
}
```

- [ ] **Step 2: Implement Home page**

Replace `frontend/src/pages/Home.jsx`:
```jsx
import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { getPayers, createCheck } from '../api'

const QUICK_CHIPS = ['MRI Scan', 'Therapy', 'Surgery', 'Lab Work', 'X-Ray', 'Physical Therapy']

export default function Home() {
  const [payers, setPayers] = useState([])
  const [procedure, setProcedure] = useState('')
  const [payer, setPayer] = useState('')
  const [memberId, setMemberId] = useState('')
  const [loading, setLoading] = useState(false)
  const navigate = useNavigate()

  useEffect(() => { getPayers().then(setPayers) }, [])

  async function handleSubmit(e) {
    e.preventDefault()
    if (!procedure || !payer || !memberId) return
    setLoading(true)
    try {
      const data = await createCheck({ procedure, payer, memberId })
      navigate(`/checks/${data.call_id}`, { state: { roomToken: data.room_token, roomName: data.room_name } })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{ maxWidth: 600, margin: '64px auto', padding: '0 24px' }}>
      <h1 style={{ fontSize: 28, fontWeight: 400, color: 'var(--color-text-primary)', marginBottom: 8 }}>
        Check your coverage
      </h1>
      <p style={{ color: 'var(--color-text-secondary)', marginBottom: 32 }}>
        We'll call your insurance company and get the details for you.
      </p>

      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <input
          value={procedure}
          onChange={e => setProcedure(e.target.value)}
          placeholder="🔍  Enter a procedure or treatment..."
          style={inputStyle}
        />

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {QUICK_CHIPS.map(chip => (
            <button
              key={chip}
              type="button"
              onClick={() => setProcedure(chip)}
              style={{
                ...chipStyle,
                ...(procedure === chip ? chipActiveStyle : {}),
              }}
            >
              {chip}
            </button>
          ))}
        </div>

        <select value={payer} onChange={e => setPayer(e.target.value)} style={inputStyle}>
          <option value="">Select insurance company...</option>
          {payers.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>

        <input
          value={memberId}
          onChange={e => setMemberId(e.target.value)}
          placeholder="Member ID"
          style={inputStyle}
        />

        <button
          type="submit"
          disabled={!procedure || !payer || !memberId || loading}
          style={submitButtonStyle(loading || !procedure || !payer || !memberId)}
        >
          {loading ? 'Starting check...' : 'Check Coverage'}
        </button>
      </form>
    </div>
  )
}

const inputStyle = {
  padding: '12px 16px',
  border: '1px solid var(--color-border)',
  borderRadius: 'var(--radius-lg)',
  fontSize: 14,
  outline: 'none',
  background: 'var(--color-background)',
  color: 'var(--color-text-primary)',
}
const chipStyle = {
  padding: '4px 14px',
  borderRadius: 12,
  border: '1px solid var(--color-border)',
  background: '#fff',
  color: 'var(--color-text-secondary)',
  fontSize: 13,
  cursor: 'pointer',
}
const chipActiveStyle = {
  background: 'var(--color-primary-light)',
  color: 'var(--color-primary)',
  borderColor: 'var(--color-primary)',
}
const submitButtonStyle = disabled => ({
  padding: '12px 24px',
  background: disabled ? 'var(--color-border)' : 'var(--color-primary)',
  color: disabled ? 'var(--color-text-hint)' : '#fff',
  border: 'none',
  borderRadius: 'var(--radius-lg)',
  fontSize: 14,
  fontWeight: 500,
  cursor: disabled ? 'not-allowed' : 'pointer',
})
```

- [ ] **Step 3: Verify in browser**

With API running (`uvicorn api.main:app --reload --port 8000`) and frontend (`npm run dev`):
- Open http://localhost:5173
- See search bar + chips + payer dropdown
- Chips should populate the search field when clicked

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/Home.jsx frontend/src/api.js
git commit -m "feat: search-first home screen with payer selector and quick chips"
```

---

### Task 13: Live Call Progress + Results Screen

**Files:**
- Modify: `frontend/src/pages/CheckDetail.jsx`
- Create: `frontend/src/components/ResultCard.jsx`
- Create: `frontend/src/components/CallProgress.jsx`

- [ ] **Step 1: Create CallProgress component**

Create `frontend/src/components/CallProgress.jsx`:
```jsx
import { useEffect, useState } from 'react'
import { LiveKitRoom, useRoomContext, useParticipants, RoomAudioRenderer } from '@livekit/components-react'

function TranscriptView() {
  const [lines, setLines] = useState([])
  const room = useRoomContext()

  useEffect(() => {
    const handler = (payload, participant) => {
      const text = new TextDecoder().decode(payload)
      setLines(prev => [...prev, { speaker: participant?.identity || 'agent', text }])
    }
    room.on('dataReceived', handler)
    return () => room.off('dataReceived', handler)
  }, [room])

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
      {lines.length === 0 && (
        <p style={{ color: 'var(--color-text-hint)', fontStyle: 'italic' }}>
          Connecting to agent...
        </p>
      )}
      {lines.map((line, i) => (
        <div key={i} style={{ display: 'flex', gap: 10, alignItems: 'flex-start' }}>
          <div style={{
            width: 28, height: 28, borderRadius: '50%', flexShrink: 0,
            background: line.speaker === 'agent' ? 'var(--color-primary-light)' : 'var(--color-background)',
            border: '1px solid var(--color-border)',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: 11, color: 'var(--color-primary)', fontWeight: 600,
          }}>
            {line.speaker === 'agent' ? 'AI' : 'IVR'}
          </div>
          <div style={{
            background: line.speaker === 'agent' ? 'var(--color-background)' : '#fff',
            border: '1px solid var(--color-border)',
            borderRadius: '0 8px 8px 8px',
            padding: '8px 12px',
            fontSize: 13,
            lineHeight: 1.5,
            flex: 1,
          }}>
            {line.text}
          </div>
        </div>
      ))}
    </div>
  )
}

export default function CallProgress({ roomToken, serverUrl }) {
  return (
    <LiveKitRoom
      token={roomToken}
      serverUrl={serverUrl || import.meta.env.VITE_LIVEKIT_URL || 'ws://localhost:7880'}
      connect={true}
      audio={false}
      video={false}
    >
      <RoomAudioRenderer />
      <TranscriptView />
    </LiveKitRoom>
  )
}
```

- [ ] **Step 2: Create ResultCard component**

Create `frontend/src/components/ResultCard.jsx`:
```jsx
function StatBadge({ label, value, variant }) {
  const colors = {
    success: { bg: '#e6f4ea', text: '#137333' },
    error: { bg: '#fce8e6', text: '#c5221f' },
    warning: { bg: '#fef7e0', text: '#b06000' },
    neutral: { bg: 'var(--color-background)', text: 'var(--color-text-primary)' },
  }
  const c = colors[variant] || colors.neutral
  return (
    <div style={{
      background: c.bg, borderRadius: 8, padding: '10px 14px',
      display: 'flex', flexDirection: 'column', gap: 2,
    }}>
      <span style={{ fontSize: 10, textTransform: 'uppercase', color: 'var(--color-text-hint)', letterSpacing: '0.05em' }}>
        {label}
      </span>
      <span style={{ fontSize: 16, fontWeight: 700, color: c.text }}>{value}</span>
    </div>
  )
}

export default function ResultCard({ result, procedure, payer }) {
  if (!result) return null
  const { covered, copay, coinsurance, deductible_met, prior_auth_required, notes } = result

  const summaryText = covered
    ? `${procedure} is covered under your ${payer} plan.`
    : `${procedure} is not covered under your ${payer} plan.`

  return (
    <div style={{ background: '#fff', border: '1px solid var(--color-border)', borderRadius: 12, overflow: 'hidden' }}>
      <div style={{
        background: covered ? 'var(--color-primary)' : 'var(--color-error)',
        padding: '14px 18px',
        display: 'flex', alignItems: 'center', gap: 12,
      }}>
        <div style={{
          width: 36, height: 36, borderRadius: '50%',
          background: covered ? 'var(--color-success)' : 'var(--color-error)',
          border: '2px solid rgba(255,255,255,0.4)',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: 18,
        }}>
          {covered ? '✓' : '✗'}
        </div>
        <div>
          <div style={{ color: '#fff', fontWeight: 600, fontSize: 15 }}>{summaryText}</div>
          <div style={{ color: 'rgba(255,255,255,0.8)', fontSize: 12, marginTop: 2 }}>
            Verified by AI call
          </div>
        </div>
      </div>

      {covered && (
        <div style={{ padding: '14px 18px' }}>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 12 }}>
            <StatBadge label="Copay" value={copay != null ? `$${copay}` : 'Not provided'} variant={copay != null ? 'neutral' : 'warning'} />
            <StatBadge label="Coinsurance" value={coinsurance != null ? `${coinsurance}%` : 'Not provided'} variant="neutral" />
            <StatBadge label="Deductible Met" value={deductible_met == null ? 'Unknown' : deductible_met ? 'Yes' : 'No'} variant={deductible_met ? 'success' : 'warning'} />
            <StatBadge label="Prior Auth" value={prior_auth_required == null ? 'Unknown' : prior_auth_required ? 'Required' : 'Not needed'} variant={prior_auth_required ? 'error' : 'success'} />
          </div>
          {prior_auth_required && (
            <div style={{
              background: '#fce8e6', borderRadius: 8, padding: '10px 14px',
              fontSize: 13, color: 'var(--color-error)', display: 'flex', gap: 8,
            }}>
              <span>⚠️</span>
              <span>Prior authorization required. Ask your doctor to submit a PA before scheduling.</span>
            </div>
          )}
          {notes && (
            <p style={{ marginTop: 10, fontSize: 13, color: 'var(--color-text-secondary)' }}>{notes}</p>
          )}
        </div>
      )}
    </div>
  )
}
```

- [ ] **Step 3: Implement CheckDetail page**

Replace `frontend/src/pages/CheckDetail.jsx`:
```jsx
import { useParams, useLocation } from 'react-router-dom'
import { useState, useEffect } from 'react'
import { getCheck } from '../api'
import CallProgress from '../components/CallProgress'
import ResultCard from '../components/ResultCard'

export default function CheckDetail() {
  const { callId } = useParams()
  const { state } = useLocation()
  const [check, setCheck] = useState(null)

  useEffect(() => {
    const poll = setInterval(async () => {
      const data = await getCheck(callId)
      setCheck(data)
      if (data.status === 'success' || data.status === 'failed') {
        clearInterval(poll)
      }
    }, 2000)
    return () => clearInterval(poll)
  }, [callId])

  const isDone = check?.status === 'success' || check?.status === 'failed'

  return (
    <div style={{ maxWidth: 640, margin: '40px auto', padding: '0 24px', display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <h2 style={{ fontSize: 22, fontWeight: 400 }}>
          {check?.procedure || 'Coverage Check'}
        </h2>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: 14, marginTop: 4 }}>
          {check?.payer?.toUpperCase()} ·{' '}
          <span style={{
            color: isDone ? 'var(--color-success)' : 'var(--color-primary)',
            fontWeight: 500,
          }}>
            {check?.status === 'pending' ? '⏳ Calling...' :
             check?.status === 'success' ? '✓ Complete' :
             check?.status === 'failed' ? '✗ Failed' : '⏳ Connecting...'}
          </span>
        </p>
      </div>

      {!isDone && state?.roomToken && (
        <div style={{ background: '#fff', border: '1px solid var(--color-border)', borderRadius: 12, padding: 16 }}>
          <p style={{ fontSize: 12, color: 'var(--color-text-hint)', marginBottom: 12, textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Live Transcript
          </p>
          <CallProgress roomToken={state.roomToken} />
        </div>
      )}

      {isDone && check?.result && (
        <ResultCard
          result={check.result}
          procedure={check.procedure}
          payer={check.payer}
        />
      )}
    </div>
  )
}
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/CheckDetail.jsx frontend/src/components/
git commit -m "feat: live call progress view and results card"
```

---

### Task 14: History + Admin Review Queue Pages

**Files:**
- Modify: `frontend/src/pages/History.jsx`
- Modify: `frontend/src/pages/AdminQueue.jsx`

- [ ] **Step 1: Implement History page**

Replace `frontend/src/pages/History.jsx`:
```jsx
import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { getHistory } from '../api'

const STATUS_STYLES = {
  success: { color: '#137333', bg: '#e6f4ea', label: 'Covered' },
  partial: { color: '#b06000', bg: '#fef7e0', label: 'Partial' },
  failed: { color: '#c5221f', bg: '#fce8e6', label: 'Failed' },
  pending: { color: '#1967d2', bg: '#e8f0fe', label: 'In progress' },
}

export default function History() {
  const [checks, setChecks] = useState([])

  useEffect(() => { getHistory().then(setChecks) }, [])

  return (
    <div style={{ maxWidth: 720, margin: '40px auto', padding: '0 24px' }}>
      <h2 style={{ fontSize: 22, fontWeight: 400, marginBottom: 20 }}>Recent Checks</h2>
      {checks.length === 0 && (
        <p style={{ color: 'var(--color-text-hint)' }}>No checks yet. <Link to="/" style={{ color: 'var(--color-primary)' }}>Start one →</Link></p>
      )}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {checks.map(check => {
          const s = STATUS_STYLES[check.status] || STATUS_STYLES.pending
          return (
            <Link
              key={check.id}
              to={`/checks/${check.id}`}
              style={{ textDecoration: 'none' }}
            >
              <div style={{
                background: '#fff', border: '1px solid var(--color-border)',
                borderRadius: 10, padding: '14px 18px',
                display: 'flex', alignItems: 'center', gap: 16,
              }}>
                <div style={{ flex: 1 }}>
                  <div style={{ fontWeight: 500, fontSize: 14, color: 'var(--color-text-primary)' }}>
                    {check.procedure}
                  </div>
                  <div style={{ fontSize: 12, color: 'var(--color-text-secondary)', marginTop: 2 }}>
                    {check.payer?.toUpperCase()} · {check.created_at ? new Date(check.created_at).toLocaleDateString() : ''}
                  </div>
                </div>
                <div style={{ background: s.bg, color: s.color, borderRadius: 12, padding: '3px 12px', fontSize: 12, fontWeight: 500 }}>
                  {s.label}
                </div>
                {check.result?.copay != null && (
                  <div style={{ fontSize: 13, color: 'var(--color-text-secondary)' }}>
                    ${check.result.copay} copay
                  </div>
                )}
              </div>
            </Link>
          )
        })}
      </div>
    </div>
  )
}
```

- [ ] **Step 2: Implement AdminQueue page**

Replace `frontend/src/pages/AdminQueue.jsx`:
```jsx
import { useState, useEffect } from 'react'
import { getReviewQueue, submitReview } from '../api'

export default function AdminQueue() {
  const [queue, setQueue] = useState([])
  const [editing, setEditing] = useState({})

  useEffect(() => { getReviewQueue().then(setQueue) }, [])

  async function handleApprove(call) {
    const correctResult = editing[call.id] || call.result || {}
    await submitReview({ callId: call.id, correctResult, notes: '' })
    setQueue(q => q.filter(c => c.id !== call.id))
  }

  return (
    <div style={{ maxWidth: 800, margin: '40px auto', padding: '0 24px' }}>
      <h2 style={{ fontSize: 22, fontWeight: 400, marginBottom: 4 }}>Review Queue</h2>
      <p style={{ color: 'var(--color-text-secondary)', fontSize: 14, marginBottom: 24 }}>
        Calls that scored below 80% confidence. Correct and approve to improve the agent.
      </p>
      {queue.length === 0 && (
        <p style={{ color: 'var(--color-text-hint)' }}>No calls need review right now. 🎉</p>
      )}
      {queue.map(call => (
        <div key={call.id} style={{
          background: '#fff', border: '1px solid var(--color-border)',
          borderRadius: 12, padding: 18, marginBottom: 12,
        }}>
          <div style={{ fontWeight: 500, marginBottom: 4 }}>{call.procedure} · {call.payer?.toUpperCase()}</div>
          <div style={{ fontSize: 12, color: 'var(--color-text-secondary)', marginBottom: 12 }}>
            Score: {(call.score * 100).toFixed(0)}% · {call.created_at}
          </div>
          <details style={{ marginBottom: 12 }}>
            <summary style={{ fontSize: 12, cursor: 'pointer', color: 'var(--color-text-secondary)' }}>View transcript</summary>
            <pre style={{ fontSize: 11, background: 'var(--color-background)', padding: 10, borderRadius: 6, marginTop: 8, whiteSpace: 'pre-wrap', maxHeight: 200, overflow: 'auto' }}>
              {call.transcript}
            </pre>
          </details>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 12 }}>
            {['covered', 'copay', 'coinsurance', 'prior_auth_required'].map(field => (
              <div key={field}>
                <label style={{ fontSize: 11, color: 'var(--color-text-hint)', display: 'block', marginBottom: 2 }}>
                  {field.replace(/_/g, ' ')}
                </label>
                <input
                  defaultValue={call.result?.[field] ?? ''}
                  onChange={e => setEditing(prev => ({
                    ...prev,
                    [call.id]: { ...(prev[call.id] || call.result || {}), [field]: e.target.value }
                  }))}
                  style={{ border: '1px solid var(--color-border)', borderRadius: 4, padding: '4px 8px', fontSize: 13, width: '100%' }}
                />
              </div>
            ))}
          </div>
          <button
            onClick={() => handleApprove(call)}
            style={{ background: 'var(--color-primary)', color: '#fff', border: 'none', borderRadius: 20, padding: '6px 18px', fontSize: 13, cursor: 'pointer' }}
          >
            Approve + Add to Training
          </button>
        </div>
      ))}
    </div>
  )
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/pages/History.jsx frontend/src/pages/AdminQueue.jsx
git commit -m "feat: history page and admin review queue with training approval"
```

---

## Phase 7: Cloud Run Deployment

### Task 15: Dockerfiles + Cloud Run Config

**Files:**
- Create: `agent/Dockerfile`
- Create: `api/Dockerfile`
- Create: `frontend/Dockerfile`
- Create: `infra/cloud-run/deploy.sh`

- [ ] **Step 1: Create agent Dockerfile**

Create `agent/Dockerfile`:
```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONPATH=/app

# Expose health check port (LiveKit agent HTTP health)
EXPOSE 8081

CMD ["python", "-m", "agent.main", "start"]
```

- [ ] **Step 2: Create API Dockerfile**

Create `api/Dockerfile`:
```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 3: Create frontend Dockerfile**

Create `frontend/Dockerfile`:
```dockerfile
FROM node:20-slim AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
ARG VITE_API_URL
ARG VITE_LIVEKIT_URL
RUN npm run build

FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]
```

Create `frontend/nginx.conf`:
```nginx
server {
    listen 8080;
    root /usr/share/nginx/html;
    index index.html;
    location / { try_files $uri $uri/ /index.html; }
}
```

- [ ] **Step 4: Create deploy script**

Create `infra/cloud-run/deploy.sh`:
```bash
#!/bin/bash
set -e

PROJECT_ID="${FIRESTORE_PROJECT_ID}"
REGION="us-central1"
API_URL="https://covercheck-api-<hash>-uc.a.run.app"  # Update after first deploy
LIVEKIT_URL="${LIVEKIT_URL}"

echo "Deploying API..."
gcloud run deploy covercheck-api \
  --source ./api \
  --region $REGION \
  --allow-unauthenticated \
  --set-env-vars "FIRESTORE_PROJECT_ID=$PROJECT_ID,LIVEKIT_URL=$LIVEKIT_URL,LIVEKIT_API_KEY=$LIVEKIT_API_KEY,LIVEKIT_API_SECRET=$LIVEKIT_API_SECRET" \
  --min-instances 1

echo "Deploying Agent..."
gcloud run deploy covercheck-agent \
  --source ./agent \
  --region $REGION \
  --allow-unauthenticated \
  --set-env-vars "LIVEKIT_URL=$LIVEKIT_URL,LIVEKIT_API_KEY=$LIVEKIT_API_KEY,LIVEKIT_API_SECRET=$LIVEKIT_API_SECRET,GOOGLE_API_KEY=$GOOGLE_API_KEY" \
  --min-instances 1 \
  --timeout 3600 \
  --concurrency 10

echo "Deploying Frontend..."
gcloud run deploy covercheck-frontend \
  --source ./frontend \
  --region $REGION \
  --allow-unauthenticated \
  --build-env-vars "VITE_API_URL=$API_URL,VITE_LIVEKIT_URL=$LIVEKIT_URL"

echo "Done!"
```

- [ ] **Step 5: Build and test locally with Docker**

```bash
# Test API
cd api && docker build -t covercheck-api . && docker run -p 8000:8000 --env-file ../.env covercheck-api
curl http://localhost:8000/health
```

Expected: `{"status":"ok"}`

- [ ] **Step 6: Deploy to Cloud Run**

```bash
chmod +x infra/cloud-run/deploy.sh
./infra/cloud-run/deploy.sh
```

- [ ] **Step 7: Commit**

```bash
git add agent/Dockerfile api/Dockerfile frontend/Dockerfile frontend/nginx.conf infra/
git commit -m "feat: Dockerfiles and Cloud Run deploy script"
```

---

## End-to-End Test: Phase 1 Full Flow

Run this after all tasks are complete to verify the full system works:

- [ ] **Start all local services**

```bash
# Terminal 1: LiveKit
docker-compose up livekit

# Terminal 2: Firestore emulator
gcloud emulators firestore start --host-port=localhost:8080
export FIRESTORE_EMULATOR_HOST=localhost:8080

# Terminal 3: API
cd api && source .venv/bin/activate && uvicorn api.main:app --reload --port 8000

# Terminal 4: Agent worker
cd agent && source .venv/bin/activate && python -m agent.main start

# Terminal 5: Frontend
cd frontend && npm run dev
```

- [ ] **Run a test check**

1. Open http://localhost:5173
2. Type "MRI Scan", select Aetna, enter member ID "TEST123"
3. Click "Check Coverage"
4. You should see the live transcript view
5. Start the mock IVR in a separate terminal:
   ```bash
   cd agent && python -m agent.mock_ivr.server <room-name> aetna
   ```
6. Watch the agent navigate the mock IVR
7. After the call, the results card should appear with coverage details
8. Check http://localhost:5173/history — the completed check should appear
9. Check http://localhost:5173/admin — if score < 80%, it appears in review queue

- [ ] **Run full test suite**

```bash
cd agent && pytest tests/ -v
cd ../api && pytest tests/ -v
```

Expected: All tests pass

- [ ] **Final commit**

```bash
git add .
git commit -m "feat: Phase 1 complete — AI insurance coverage agent with training loop"
```
