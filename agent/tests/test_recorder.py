import pytest
import os
os.environ.setdefault("FIRESTORE_EMULATOR_HOST", "localhost:8081")
os.environ.setdefault("FIRESTORE_PROJECT_ID", "covercheck-dev")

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
        score=0.9,
    )
