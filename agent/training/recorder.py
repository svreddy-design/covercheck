import sys
from pathlib import Path
from datetime import datetime, timezone

# Import db from api/ package
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from api.db import save_call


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
            "wav_path": getattr(self, "wav_path", None),
        }
        await save_call(call)
