"""
Kokoro TTS LiveKit plugin — wraps the local KPipeline as a livekit.agents TTS provider.
Runs inference in a thread-pool executor so the event loop stays unblocked.

The KPipeline (and underlying model weights) are loaded once at module import time
so the first call on any worker process is warm and fast.
"""

import asyncio
import logging
import numpy as np
from livekit.agents import tts, utils
from livekit.agents.tts.tts import APIConnectOptions, AudioEmitter

logger = logging.getLogger(__name__)

_DEFAULT_CONN = APIConnectOptions(max_retry=0, timeout=60.0)

# Loaded once per worker process — avoids ~10s cold-start on the first call
logger.info("Loading Kokoro KPipeline (one-time per worker)…")
from kokoro import KPipeline as _KPipeline
_PIPELINE = _KPipeline(lang_code="a")

# Warm up with a short silent run so the first real synthesis is fast
try:
    for _, _, _ in _PIPELINE("Hi.", voice="af_heart", speed=1.0):
        pass
    logger.info("Kokoro KPipeline ready.")
except Exception as _e:
    logger.warning("Kokoro warm-up failed (non-fatal): %s", _e)


class KokoroTTS(tts.TTS):
    def __init__(self, voice: str = "af_heart", speed: float = 1.0):
        super().__init__(
            capabilities=tts.TTSCapabilities(streaming=False),
            sample_rate=24000,
            num_channels=1,
        )
        self._voice = voice
        self._speed = speed
        self._pipeline = _PIPELINE  # shared singleton

    def synthesize(
        self,
        text: str,
        *,
        conn_options: APIConnectOptions = _DEFAULT_CONN,
    ) -> "KokoroChunkedStream":
        return KokoroChunkedStream(
            tts=self,
            input_text=text,
            conn_options=conn_options,
        )


class KokoroChunkedStream(tts.ChunkedStream):
    async def _run(self, output_emitter: AudioEmitter) -> None:
        request_id = utils.shortuuid()
        output_emitter.initialize(
            request_id=request_id,
            sample_rate=24000,
            num_channels=1,
            mime_type="audio/pcm",
        )

        def _run_kokoro():
            chunks = []
            for _, _, audio in self._tts._pipeline(
                self._input_text,
                voice=self._tts._voice,
                speed=self._tts._speed,
            ):
                chunks.append(audio)
            return chunks

        loop = asyncio.get_event_loop()
        audio_chunks = await loop.run_in_executor(None, _run_kokoro)

        for audio in audio_chunks:
            # Kokoro returns a PyTorch Tensor; convert to numpy first
            audio_np = audio.numpy() if hasattr(audio, "numpy") else np.asarray(audio)
            pcm = (np.clip(audio_np, -1.0, 1.0) * 32767).astype(np.int16)
            output_emitter.push(pcm.tobytes())

        output_emitter.end_input()
